namespace PushkarIrrigation.Api;

/// <summary>
/// Where uploaded files (presanction letters, 7/12 extracts, and any
/// other farmer document) are stored -- same env-var-override
/// convention as Program.cs's own PUSHKAR_DOTNET_DB_PATH, so this
/// port's uploads never land in the real Python app's own uploads/
/// folder when the two run side by side. Port of Python's own
/// UPLOAD_DIR (a plain folder each router file resolves relative to
/// itself, all pointing at the same backend/uploads directory).
/// </summary>
public static class UploadPaths
{
    public static string Directory { get; } =
        Environment.GetEnvironmentVariable("PUSHKAR_DOTNET_UPLOAD_DIR")
        ?? Path.Combine(AppContext.BaseDirectory, "uploads");

    public static string EnsureDirectory()
    {
        System.IO.Directory.CreateDirectory(Directory);
        return Directory;
    }
}
