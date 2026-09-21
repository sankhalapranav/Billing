using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using PushkarIrrigation.Data;
using PushkarIrrigation.Maui.Services;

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

		// Same QuestPDF license declaration PushkarIrrigation.Api's own
		// Program.cs makes -- required since QuestPDF 2023.12, and this
		// project renders the same TaxInvoiceDocument (now in
		// PushkarIrrigation.Domain.Pdf, shared with the API) on the
		// Invoices page.
		QuestPDF.Settings.License = QuestPDF.Infrastructure.LicenseType.Community;
		PushkarIrrigation.Domain.Pdf.PdfFonts.RegisterMarathiFont();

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
		//
		// FileSystem.AppDataDirectory is deliberately NOT used on Windows:
		// it resolves through WinRT's ApplicationData.Current, which is
		// documented to throw "Process has no package identity" for an
		// unpackaged app (this project sets WindowsPackageType=None,
		// same as the scaffold's own default). This is this port's own
		// best hypothesis for a real startup crash on a real Windows run
		// (exit code 3, no console output) -- not yet confirmed as the
		// actual cause, which is exactly what the try/catch below (and
		// its log file) exists to settle either way. Environment.
		// SpecialFolder is a plain Win32 API with no package-identity
		// requirement regardless, so it's used for Windows either way.
		var dbPath = OperatingSystem.IsWindows()
			? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "PushkarIrrigation", "pushkar_maui.db")
			: Path.Combine(FileSystem.AppDataDirectory, "pushkar_maui.db");
		Directory.CreateDirectory(Path.GetDirectoryName(dbPath)!);
		builder.Services.AddDbContextFactory<AppDbContext>(options => options.UseSqlite($"Data Source={dbPath}"));
		builder.Services.AddSingleton<CurrentUserService>();
		builder.Services.AddSingleton<UiLanguageService>();

#if DEBUG
		builder.Services.AddBlazorWebViewDeveloperTools();
		builder.Logging.AddDebug();
#endif

		var app = builder.Build();

		// Same startup sequence as PushkarIrrigation.Api's Program.cs:
		// bring an existing device's database up to date (or create a
		// fresh one) and seed generic, dealer-agnostic defaults, every
		// launch. Wrapped in a try/catch that writes the real exception
		// to a plain temp-folder log file before rethrowing: a WinUI app
		// launched via `dotnet build -t:Run` gives no visible console
		// output on a startup crash (confirmed -- a real run crashed with
		// only an opaque process exit code, nothing printed), so without
		// this, a real bug here is undiagnosable from the outside.
		try
		{
			using var scope = app.Services.CreateScope();
			var factory = scope.ServiceProvider.GetRequiredService<IDbContextFactory<AppDbContext>>();
			using var db = factory.CreateDbContext();
			LegacyDatabaseBootstrap.ApplyIfNeeded(db);
			db.Database.Migrate();
			SeedData.Seed(db);
		}
		catch (Exception ex)
		{
			var logPath = Path.Combine(Path.GetTempPath(), "pushkar_maui_startup_crash.log");
			File.WriteAllText(logPath, $"{DateTime.Now:O}\nDB path: {dbPath}\n\n{ex}\n");
			throw;
		}

		return app;
	}
}
