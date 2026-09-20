using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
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
    }

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        if (File.Exists(DbPath)) File.Delete(DbPath);
    }
}
