using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Maui.I18n;

namespace PushkarIrrigation.Maui.Services;

/// <summary>
/// Shared current-language state for the sidebar/top bar, same
/// singleton-plus-Changed-event shape as CurrentUserService -- before
/// this, TopBar.razor's own language toggle persisted
/// Settings.UiLanguage but had no way to tell NavMenu.razor (a sibling
/// component that survives across page navigations inside
/// MainLayout, not re-created per page) that the language changed, so
/// nothing outside TopBar itself could ever react to it.
/// </summary>
public class UiLanguageService(IDbContextFactory<AppDbContext> dbFactory)
{
    public string Language { get; private set; } = "mr";

    public event Action? Changed;

    // Fires Changed even on this first load: NavMenu mounts and
    // subscribes synchronously (its own OnInitialized has nothing to
    // await), before this DB read completes -- without the event here,
    // it would keep rendering the field-initializer default ("mr")
    // instead of the actually-persisted language until some later,
    // unrelated re-render happened to catch it up.
    public async Task InitializeAsync()
    {
        await using var db = await dbFactory.CreateDbContextAsync();
        var settings = await db.Settings.FirstOrDefaultAsync();
        if (settings is not null) Language = settings.UiLanguage;
        Changed?.Invoke();
    }

    public async Task SetLanguageAsync(string language)
    {
        Language = language;
        await using var db = await dbFactory.CreateDbContextAsync();
        var settings = await db.Settings.FirstOrDefaultAsync();
        if (settings is not null)
        {
            settings.UiLanguage = language;
            await db.SaveChangesAsync();
        }
        Changed?.Invoke();
    }

    public string T(string key, string en) => Translations.T(key, en, Language);
}
