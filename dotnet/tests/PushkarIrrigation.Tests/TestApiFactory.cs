using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Tests;

/// <summary>
/// Same idea as the Python backend's tests/conftest.py `client` fixture:
/// a real HTTP pipeline (not mocked controllers) against a fresh,
/// throwaway SQLite file per test run, seeded the same way the real app
/// seeds on startup.
///
/// Overrides the DbContext registration directly in ConfigureWebHost,
/// rather than via an environment variable, so that concurrent xUnit
/// test classes (each gets its own factory instance) never race on a
/// single process-wide env var -- a real pitfall with
/// WebApplicationFactory this deliberately avoids.
/// </summary>
public class TestApiFactory : WebApplicationFactory<Program>
{
    public readonly string DbPath = Path.Combine(Path.GetTempPath(), $"pushkar_test_{Guid.NewGuid():N}.db");

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.ConfigureServices(services =>
        {
            services.RemoveAll<DbContextOptions<AppDbContext>>();
            services.AddDbContext<AppDbContext>(options => options.UseSqlite($"Data Source={DbPath}"));
        });

        // Per-factory in-memory configuration, not a process-wide env
        // var -- same reasoning as this class's own DbContext override
        // above (concurrent xUnit test classes must never race on
        // shared mutable state). Nothing under test touches District/
        // Taluka/Village yet, and seeding ~45,000 location rows into
        // every one of this factory's several fresh per-test-class
        // databases would cost a real minute-plus for no benefit -- see
        // SeedData.Seed's own doc comment.
        builder.ConfigureAppConfiguration((_, config) =>
        {
            config.AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["PUSHKAR_SKIP_LOCATION_SEED"] = "true",
            });
        });
    }

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);

        // Microsoft.Data.Sqlite (via SQLitePCLRaw) pools native sqlite3
        // file handles for reuse across connections, independently of
        // the DbContext/host lifetime -- disposing the host above does
        // not release them. On Linux, deleting a file that's still open
        // elsewhere succeeds anyway (POSIX unlink semantics), which is
        // why this worked in this project's own Linux dev sandbox; on
        // Windows, deleting a file with an open handle throws
        // IOException, which is the actual bug a real Windows run of
        // this test suite caught. Clearing the pool releases the handle
        // before the delete, on every OS.
        SqliteConnection.ClearAllPools();

        if (!File.Exists(DbPath)) return;
        // Belt-and-suspenders: a virus scanner or search indexer can
        // also transiently hold a brand-new temp file open on Windows,
        // so retry briefly rather than fail the test run over a
        // millisecond-scale race that has nothing to do with the code
        // under test.
        for (var attempt = 1; attempt <= 5; attempt++)
        {
            try
            {
                File.Delete(DbPath);
                return;
            }
            catch (IOException) when (attempt < 5)
            {
                Thread.Sleep(50);
            }
        }
    }
}
