using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;

// QuestPDF requires an explicit license declaration since v2023.12 --
// Community is the correct, free tier for a small business like this
// one (see QuestPDF's own eligibility terms), same reasoning as the
// Python app shipping to one dealer at a time rather than as a
// multi-tenant SaaS product.
QuestPDF.Settings.License = QuestPDF.Infrastructure.LicenseType.Community;

var builder = WebApplication.CreateBuilder(args);

// Add services to the container.

builder.Services.AddControllers();
// Learn more about configuring OpenAPI at https://aka.ms/aspnet/openapi
builder.Services.AddOpenApi();

// Same env-var-driven DB path pattern as the Python backend's
// app/db.py (PUSHKAR_DB_PATH) -- a different default filename
// (pushkar_dotnet.db, not pushkar.db) so running this side by side
// with the Python app during the port never touches its real database.
var dbPath = Environment.GetEnvironmentVariable("PUSHKAR_DOTNET_DB_PATH")
    ?? Path.Combine(AppContext.BaseDirectory, "pushkar_dotnet.db");
builder.Services.AddDbContext<AppDbContext>(options => options.UseSqlite($"Data Source={dbPath}"));

var app = builder.Build();

// Same pattern as the Python backend's own main.py: create any missing
// tables and seed generic, dealer-agnostic defaults on every startup.
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
    db.Database.EnsureCreated();
    SeedData.Seed(db);
}

// Configure the HTTP request pipeline.
if (app.Environment.IsDevelopment())
{
    app.MapOpenApi();
}

app.UseAuthorization();

app.MapControllers();

app.MapGet("/api/health", () => Results.Ok(new { status = "ok" }));

// This is an API-only project so far -- no UI has been built yet (see
// dotnet/PORT_STATUS.md). Without this, hitting the bare root URL in a
// browser 404s with no explanation, which looks like the app failed to
// start when it didn't. A short, honest landing message beats a bare 404.
app.MapGet("/", () => Results.Ok(new
{
    status = "ok",
    message = "Pushkar Irrigation API is running. There is no UI here yet -- see /api/health or the /api/* endpoints.",
}));

app.Run();

// Exposed so PushkarIrrigation.Tests can spin up an in-memory-configured
// copy of this same app via WebApplicationFactory<Program> -- the exact
// pattern the Python backend's own tests/conftest.py uses with
// FastAPI's TestClient (a real HTTP pipeline, not mocked handlers).
public partial class Program { }
