using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace PushkarIrrigation.Data;

/// <summary>
/// Lets `dotnet ef migrations add` build just this project at design
/// time, without needing PushkarIrrigation.Api as the startup project
/// (and therefore without needing Api's own dependencies -- QuestPDF,
/// controllers, etc. -- to compile cleanly first). The connection
/// string here is never used at runtime; Program.cs supplies the real
/// one via dependency injection.
/// </summary>
public class AppDbContextFactory : IDesignTimeDbContextFactory<AppDbContext>
{
    public AppDbContext CreateDbContext(string[] args)
    {
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite("Data Source=design_time_only.db")
            .Options;
        return new AppDbContext(options);
    }
}
