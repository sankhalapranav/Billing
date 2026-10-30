using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Maui.Services;

/// <summary>
/// Shared light/dark state for the app -- same singleton-plus-Changed-event
/// shape as UiLanguageService, persisted to the same Settings singleton
/// row (Settings.UiDarkMode) rather than browser localStorage, since a
/// MAUI BlazorWebView's local storage is tied to the WebView2/WKWebView
/// profile, not something this app otherwise relies on for anything.
/// Holds no JS interop itself (IJSRuntime is captured per-component, not
/// safe to stash in a long-lived singleton) -- MainLayout.razor applies
/// the actual data-theme attribute via its own @inject IJSRuntime,
/// reacting to this service's Changed event.
/// </summary>
public class ThemeService(IDbContextFactory<AppDbContext> dbFactory)
{
    public bool IsDark { get; private set; }

    public event Action? Changed;

    public async Task InitializeAsync()
    {
        await using var db = await dbFactory.CreateDbContextAsync();
        var settings = await db.Settings.FirstOrDefaultAsync();
        IsDark = settings?.UiDarkMode ?? false;
        Changed?.Invoke();
    }

    public async Task ToggleAsync()
    {
        IsDark = !IsDark;
        await using var db = await dbFactory.CreateDbContextAsync();
        var settings = await db.Settings.FirstOrDefaultAsync();
        if (settings is not null)
        {
            settings.UiDarkMode = IsDark;
            await db.SaveChangesAsync();
        }
        Changed?.Invoke();
    }
}
