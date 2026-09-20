using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// Regression test for a real bug hit on a real Windows machine: an
/// existing dealer's pushkar_dotnet.db, created by an earlier version
/// of this port before EF Core migrations existed (via
/// Database.EnsureCreated(), which only creates a schema for a
/// brand-new file and is a silent no-op on an existing one), failed
/// with "no such table: ProductCategories" the moment Products/
/// Purchases/Invoices were added to the model. Reproduced for real by
/// building the pre-Products commit, running it to produce a genuine
/// legacy database file, then running current code against that same
/// file -- this test recreates that exact legacy schema by hand (the
/// six tables InitialCreate itself was deliberately generated to
/// match) rather than trusting a description of it.
/// </summary>
public class LegacyDatabaseBootstrapTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_legacy_test_{Guid.NewGuid():N}.db");

    public void Dispose()
    {
        SqliteConnection.ClearAllPools();
        if (File.Exists(_dbPath)) File.Delete(_dbPath);
    }

    private AppDbContext OpenContext()
    {
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite($"Data Source={_dbPath}")
            .Options;
        return new AppDbContext(options);
    }

    /// <summary>The exact six-table schema a pre-migrations database has --
    /// copied from the generated InitialCreate migration's own Up(), not
    /// paraphrased, so a drift between this test and that migration would
    /// show up as a real test failure.</summary>
    private void CreateLegacySchema()
    {
        using var connection = new SqliteConnection($"Data Source={_dbPath}");
        connection.Open();
        using var command = connection.CreateCommand();
        command.CommandText = """
            CREATE TABLE "Farmers" (
                "Id" INTEGER NOT NULL CONSTRAINT "PK_Farmers" PRIMARY KEY AUTOINCREMENT,
                "Name" TEXT NOT NULL,
                "Mobile" TEXT NULL,
                "AltMobile" TEXT NULL,
                "AadhaarNumber" TEXT NULL,
                "FarmerIdentityNumber" TEXT NULL,
                "Category" TEXT NOT NULL,
                "Address" TEXT NULL,
                "DistrictId" INTEGER NULL,
                "TalukaId" INTEGER NULL,
                "VillageId" INTEGER NULL,
                "CreatedAt" TEXT NOT NULL,
                "UpdatedAt" TEXT NOT NULL
            );
            CREATE TABLE "ManufacturingCompanies" (
                "Id" INTEGER NOT NULL CONSTRAINT "PK_ManufacturingCompanies" PRIMARY KEY AUTOINCREMENT,
                "Name" TEXT NOT NULL,
                "TechnicalRepresentativeName" TEXT NULL,
                "LayoutPreparedBy" TEXT NULL,
                "Mobile" TEXT NULL,
                "CmlPipe" TEXT NULL,
                "CmlSubMainLine" TEXT NULL,
                "CmlLateral" TEXT NULL,
                "CmlFilter" TEXT NULL,
                "CmlSandFilter" TEXT NULL,
                "Gstin" TEXT NULL,
                "Address" TEXT NULL,
                "CreatedAt" TEXT NOT NULL,
                "UpdatedAt" TEXT NOT NULL
            );
            CREATE TABLE "Quotations" (
                "Id" INTEGER NOT NULL CONSTRAINT "PK_Quotations" PRIMARY KEY AUTOINCREMENT,
                "SchemeFileId" INTEGER NULL,
                "SchemeId" INTEGER NULL,
                "FarmerId" INTEGER NOT NULL,
                "QuotationNumber" TEXT NOT NULL,
                "Date" TEXT NOT NULL,
                "CropId" INTEGER NULL,
                "SpacingLabel" TEXT NULL,
                "IrrigationSetType" TEXT NULL,
                "AreaHa" REAL NULL,
                "CgstPct" REAL NOT NULL,
                "SgstPct" REAL NOT NULL,
                "SubsidyPct" REAL NOT NULL,
                "FileExpensePaise" INTEGER NOT NULL,
                "AmountDepositedPaise" INTEGER NOT NULL,
                "SubtotalPaise" INTEGER NOT NULL,
                "CgstPaise" INTEGER NOT NULL,
                "SgstPaise" INTEGER NOT NULL,
                "GrandTotalPaise" INTEGER NOT NULL,
                "SubsidyPaise" INTEGER NOT NULL,
                "FarmerPayablePaise" INTEGER NOT NULL,
                "Status" TEXT NOT NULL,
                "ExpiresAt" TEXT NULL,
                "CreatedAt" TEXT NOT NULL,
                "UpdatedAt" TEXT NOT NULL
            );
            CREATE UNIQUE INDEX "IX_Quotations_QuotationNumber" ON "Quotations" ("QuotationNumber");
            CREATE TABLE "QuotationSettings" (
                "Id" INTEGER NOT NULL CONSTRAINT "PK_QuotationSettings" PRIMARY KEY AUTOINCREMENT,
                "TermsText" TEXT NULL,
                "DefaultCropId" INTEGER NULL,
                "DefaultSpacingLabel" TEXT NULL,
                "DefaultIrrigationSetType" TEXT NULL,
                "DefaultCgstPct" REAL NOT NULL,
                "DefaultSgstPct" REAL NOT NULL,
                "DefaultFileExpensePaise" INTEGER NOT NULL,
                "CreatedAt" TEXT NOT NULL,
                "UpdatedAt" TEXT NOT NULL
            );
            CREATE TABLE "Settings" (
                "Id" INTEGER NOT NULL CONSTRAINT "PK_Settings" PRIMARY KEY AUTOINCREMENT,
                "ShopName" TEXT NOT NULL,
                "Mobile" TEXT NULL,
                "Address" TEXT NULL,
                "Gstin" TEXT NULL,
                "LogoPath" TEXT NULL,
                "DefaultCgstPct" REAL NOT NULL,
                "DefaultSgstPct" REAL NOT NULL,
                "FyStartMonth" INTEGER NOT NULL,
                "InvoicePrefix" TEXT NOT NULL,
                "UiLanguage" TEXT NOT NULL,
                "CreatedAt" TEXT NOT NULL,
                "UpdatedAt" TEXT NOT NULL
            );
            CREATE TABLE "QuotationItems" (
                "Id" INTEGER NOT NULL CONSTRAINT "PK_QuotationItems" PRIMARY KEY AUTOINCREMENT,
                "QuotationId" INTEGER NOT NULL,
                "ProductId" INTEGER NULL,
                "Description" TEXT NOT NULL,
                "Quantity" REAL NOT NULL,
                "Unit" TEXT NOT NULL,
                "RatePaise" INTEGER NOT NULL,
                "AmountPaise" INTEGER NOT NULL,
                "SortOrder" INTEGER NOT NULL,
                "CreatedAt" TEXT NOT NULL,
                "UpdatedAt" TEXT NOT NULL,
                CONSTRAINT "FK_QuotationItems_Quotations_QuotationId" FOREIGN KEY ("QuotationId") REFERENCES "Quotations" ("Id") ON DELETE CASCADE
            );
            CREATE INDEX "IX_QuotationItems_QuotationId" ON "QuotationItems" ("QuotationId");

            INSERT INTO "Farmers" ("Name", "Category", "CreatedAt", "UpdatedAt")
            VALUES ('Pre-existing Farmer', 'General', datetime('now'), datetime('now'));
            """;
        command.ExecuteNonQuery();
    }

    [Fact]
    public void UpgradingALegacyPreMigrationsDatabaseAddsMissingTablesAndKeepsExistingData()
    {
        CreateLegacySchema();

        using (var db = OpenContext())
        {
            LegacyDatabaseBootstrap.ApplyIfNeeded(db);
            db.Database.Migrate();
        }

        using (var db = OpenContext())
        {
            // The original bug: this table didn't exist at all on a
            // legacy database until the bootstrap + Migrate() combo above.
            Assert.Equal(0, db.ProductCategories.Count());
            Assert.Equal(0, db.Purchases.Count());
            Assert.Equal(0, db.Invoices.Count());

            // Pre-existing data survives the upgrade untouched.
            var farmer = Assert.Single(db.Farmers);
            Assert.Equal("Pre-existing Farmer", farmer.Name);
        }
    }

    [Fact]
    public void ApplyIfNeededIsANoOpOnABrandNewDatabase()
    {
        // No legacy schema created -- an empty file, same as a dealer's
        // very first run. LegacyDatabaseBootstrap must not interfere;
        // Migrate() alone should create everything from scratch.
        using (var db = OpenContext())
        {
            LegacyDatabaseBootstrap.ApplyIfNeeded(db);
            db.Database.Migrate();
        }

        using (var db = OpenContext())
        {
            Assert.Equal(0, db.Farmers.Count());
            Assert.Equal(0, db.ProductCategories.Count());
        }
    }

    [Fact]
    public void ApplyIfNeededIsIdempotentOnAnAlreadyMigratedDatabase()
    {
        CreateLegacySchema();
        using (var db = OpenContext())
        {
            LegacyDatabaseBootstrap.ApplyIfNeeded(db);
            db.Database.Migrate();
        }

        // Running it again (e.g. a second app start) must not re-stamp
        // or fail -- __EFMigrationsHistory already exists by now.
        using (var db = OpenContext())
        {
            LegacyDatabaseBootstrap.ApplyIfNeeded(db);
            db.Database.Migrate();
            var farmer = Assert.Single(db.Farmers);
            Assert.Equal("Pre-existing Farmer", farmer.Name);
        }
    }
}
