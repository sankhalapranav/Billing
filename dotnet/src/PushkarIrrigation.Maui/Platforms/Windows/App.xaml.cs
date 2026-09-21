using Microsoft.UI.Xaml;

// To learn more about WinUI, the WinUI project structure,
// and more about our project templates, see: http://aka.ms/winui-project-info.

namespace PushkarIrrigation.Maui.WinUI;

/// <summary>
/// Provides application-specific behavior to supplement the default Application class.
/// </summary>
public partial class App : MauiWinUIApplication
{
	/// <summary>
	/// Initializes the singleton application object.  This is the first line of authored code
	/// executed, and as such is the logical equivalent of main() or WinMain().
	/// </summary>
	public App()
	{
		this.InitializeComponent();

		// MauiProgram.CreateMauiApp()'s own try/catch only covers the
		// narrow DB-init/migrate/seed window; three real bugs were
		// already found and fixed through that log file (a missing
		// QuestPDF native asset, a stale local database, a missing
		// Windows App SDK runtime -- see PORT_STATUS.md). This widens
		// the same diagnostic to the entire app lifecycle, confirmed
		// necessary on a real Windows run where the app exited cleanly
		// (code 0, no crash recorded anywhere) without ever showing its
		// window -- meaning whatever's failing happens somewhere none
		// of these three sources previously covered (most likely
		// BlazorWebView's own async initialization, which runs off the
		// UI thread and can fail silently as an unobserved Task
		// exception rather than a classic unhandled exception).
		AppDomain.CurrentDomain.UnhandledException += (_, e) =>
			LogCrash("AppDomain.UnhandledException", e.ExceptionObject as Exception);
		this.UnhandledException += (_, e) =>
			LogCrash("Application.UnhandledException", e.Exception);
		System.Threading.Tasks.TaskScheduler.UnobservedTaskException += (_, e) =>
			LogCrash("TaskScheduler.UnobservedTaskException", e.Exception);
	}

	private static void LogCrash(string source, Exception? ex)
	{
		var logPath = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "pushkar_maui_startup_crash.log");
		System.IO.File.AppendAllText(logPath, $"{DateTime.Now:O} [{source}]\n{ex}\n\n");
	}

	protected override MauiApp CreateMauiApp() => MauiProgram.CreateMauiApp();
}

