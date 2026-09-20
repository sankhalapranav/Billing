using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace PushkarIrrigation.Data;

/// <summary>
/// One-time bridge for databases created before this port had EF Core
/// migrations at all (everything up to and including the Purchase/
/// Invoice work used `Database.EnsureCreated()`, which -- unlike
/// SQLAlchemy's own `Base.metadata.create_all()` on the Python side --
/// treats a database file that already has ANY tables as fully set up
/// and never adds tables for entities introduced later). That mismatch
/// is a real bug hit on a real Windows run: "no such table:
/// ProductCategories" against an already-seeded `pushkar_dotnet.db`
/// from an earlier version of this port.
///
/// Switching straight to `Database.Migrate()` does not fix this by
/// itself: Migrate() sees no `__EFMigrationsHistory` table on such a
/// database and tries to apply the `InitialCreate` migration from
/// scratch too, which fails with "table Farmers already exists" --
/// confirmed by actually reproducing it (built the pre-Products commit,
/// ran it to produce a real legacy database file, then ran current
/// code against that same file).
///
/// The fix: `InitialCreate` was deliberately generated to recreate
/// exactly that legacy six-table schema (Settings, QuotationSettings,
/// ManufacturingCompanies, Farmers, Quotations, QuotationItems -- with
/// QuotationItems.ProductId still a plain column, no FK, matching what
/// a legacy database already has) and nothing more; a second migration,
/// `AddCatalogPurchasesAndInvoices`, holds everything added since. On
/// a database that already has those six legacy tables but no
/// migrations history, this stamps `InitialCreate` as already applied
/// (its tables already exist, so there is nothing to run) without
/// touching the row data, so that `Migrate()` then only applies the
/// second migration for real -- creating exactly the tables the
/// original bug was missing, and rebuilding QuotationItems in place to
/// add its Products FK (SQLite's own migration provider does this via
/// its usual create-copy-drop-rename dance, not a hand-rolled step
/// here). A genuinely brand-new database (no tables at all yet) has no
/// "Settings" table either, so this is a no-op there and Migrate()
/// applies both migrations from scratch as normal.
/// </summary>
public static class LegacyDatabaseBootstrap
{
    private const string InitialCreateMigrationId = "20260920093319_InitialCreate";

    public static void ApplyIfNeeded(AppDbContext db)
    {
        var connection = (SqliteConnection)db.Database.GetDbConnection();
        var openedHere = connection.State != System.Data.ConnectionState.Open;
        if (openedHere) connection.Open();
        try
        {
            if (TableExists(connection, "__EFMigrationsHistory")) return; // already on the migrations track
            if (!TableExists(connection, "Settings")) return; // brand-new database; Migrate() creates everything

            using (var createHistory = connection.CreateCommand())
            {
                createHistory.CommandText = """
                    CREATE TABLE "__EFMigrationsHistory" (
                        "MigrationId" TEXT NOT NULL CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY,
                        "ProductVersion" TEXT NOT NULL
                    )
                    """;
                createHistory.ExecuteNonQuery();
            }

            using var stampInitial = connection.CreateCommand();
            stampInitial.CommandText = """
                INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
                VALUES ($migrationId, $productVersion)
                """;
            stampInitial.Parameters.AddWithValue("$migrationId", InitialCreateMigrationId);
            stampInitial.Parameters.AddWithValue("$productVersion", "10.0.0");
            stampInitial.ExecuteNonQuery();
        }
        finally
        {
            if (openedHere) connection.Close();
        }
    }

    private static bool TableExists(SqliteConnection connection, string tableName)
    {
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = $name";
        command.Parameters.AddWithValue("$name", tableName);
        return Convert.ToInt64(command.ExecuteScalar()) > 0;
    }
}
