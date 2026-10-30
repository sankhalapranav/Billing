// MainLayout.razor's own light/dark toggle (ThemeService) calls this via
// IJSRuntime -- setting data-theme on <html> is what app.css's own
// :root[data-theme="dark"] overrides key off, same pattern as any
// ordinary website dark-mode toggle, just driven from a DB-persisted
// Settings.UiDarkMode flag instead of localStorage.
window.pkTheme = {
    set: function (isDark) {
        document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light');
    }
};
