using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Maui;

public static class MauiProgram
{
	public static MauiApp CreateMauiApp()
	{
		var builder = MauiApp.CreateBuilder();
		builder
			.UseMauiApp<App>()
			.ConfigureFonts(fonts =>
			{
				fonts.AddFont("OpenSans-Regular.ttf", "OpenSansRegular");
			});

		builder.Services.AddMauiBlazorWebView();

		// Each device carries its own copy of the app and its own
		// database -- no server, no HTTP, per the "fully standalone
		// offline iOS app" decision (see PORT_STATUS.md). Registered as
		// a factory, not a single scoped/singleton context: a Blazor
		// Hybrid app has no per-request scope the way a web app does
		// (the whole app is effectively one long-lived "request"), so a
		// single shared DbContext would accumulate tracked entities for
		// the app's entire lifetime. Pages create a short-lived context
		// per operation instead -- the same pattern Microsoft's own
		// Blazor docs recommend for exactly this reason.
		var dbPath = Path.Combine(FileSystem.AppDataDirectory, "pushkar_maui.db");
		builder.Services.AddDbContextFactory<AppDbContext>(options => options.UseSqlite($"Data Source={dbPath}"));

#if DEBUG
		builder.Services.AddBlazorWebViewDeveloperTools();
		builder.Logging.AddDebug();
#endif

		var app = builder.Build();

		// Same startup sequence as PushkarIrrigation.Api's Program.cs:
		// bring an existing device's database up to date (or create a
		// fresh one) and seed generic, dealer-agnostic defaults, every
		// launch.
		using (var scope = app.Services.CreateScope())
		{
			var factory = scope.ServiceProvider.GetRequiredService<IDbContextFactory<AppDbContext>>();
			using var db = factory.CreateDbContext();
			LegacyDatabaseBootstrap.ApplyIfNeeded(db);
			db.Database.Migrate();
			SeedData.Seed(db);
		}

		return app;
	}
}
