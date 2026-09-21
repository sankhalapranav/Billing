using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Pdf;

// QuestPDF requires an explicit license declaration since v2023.12 --
// Community is the correct, free tier for a small business like this
// one (see QuestPDF's own eligibility terms), same reasoning as the
// Python app shipping to one dealer at a time rather than as a
// multi-tenant SaaS product.
QuestPDF.Settings.License = QuestPDF.Infrastructure.LicenseType.Community;
PdfFonts.RegisterMarathiFont();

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

// Migrate() rather than EnsureCreated(): EnsureCreated() treats any
// database file that already has ANY tables as fully up to date and
// silently does nothing further, unlike SQLAlchemy's own
// `Base.metadata.create_all()` (used by the Python backend), which
// creates whichever specific tables are still missing regardless of
// what else already exists. That mismatch caused a real bug on a real
// Windows run: "no such table: ProductCategories" after pulling in
// Products/Purchases/Invoices against an already-seeded
// pushkar_dotnet.db from an earlier version of this port. Migrate()
// applies exactly the migrations a given database is missing -- the
// correct, idiomatic EF Core equivalent of what the Python backend's
// own hand-rolled `run_light_migrations()` (app/db.py) does for
// SQLAlchemy, which has no first-party migration tool of its own.
//
// LegacyDatabaseBootstrap runs first because a bare switch to
// Migrate() is not enough by itself: an existing database created by
// the old EnsureCreated() code has no migrations history, so Migrate()
// would try to apply InitialCreate from scratch too and fail with
// "table Farmers already exists" -- a different failure, but still a
// failure, confirmed by actually reproducing it. See that class's own
// doc comment for the full story.
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
    LegacyDatabaseBootstrap.ApplyIfNeeded(db);
    db.Database.Migrate();
    // PushkarIrrigation.Tests' own TestApiFactory injects
    // PUSHKAR_SKIP_LOCATION_SEED=true via in-memory configuration (not
    // a process-wide env var -- see that class's own doc comment on
    // why it avoids those); every real run leaves this unset, so
    // seedLocations defaults to true. See SeedData.Seed's own doc
    // comment for why tests skip it.
    var skipLocationSeed = builder.Configuration.GetValue<bool>("PUSHKAR_SKIP_LOCATION_SEED");
    SeedData.Seed(db, seedLocations: !skipLocationSeed);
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
