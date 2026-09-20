using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Data;
using Xunit;

namespace PushkarIrrigation.Tests.Data;

/// <summary>
/// The one place SeedData.Seed's location import (District/Taluka/
/// Village, ~45,000 rows from the embedded LGD CSVs) actually runs in
/// this test suite -- TestApiFactory deliberately skips it everywhere
/// else (see SeedData.Seed's own doc comment), so without this test
/// nothing would ever exercise that code path at all. Exact row counts
/// below are counted independently from the same CSV files
/// (`wc -l ... - 1` for the header), not copied from the seeding code
/// itself, so a bug that silently drops or duplicates rows would
/// actually fail this test.
/// </summary>
public class SeedDataLocationsTests : IDisposable
{
    private readonly string _dbPath = Path.Combine(Path.GetTempPath(), $"pushkar_locations_test_{Guid.NewGuid():N}.db");

    public void Dispose()
    {
        SqliteConnection.ClearAllPools();
        if (File.Exists(_dbPath)) File.Delete(_dbPath);
    }

    private AppDbContext OpenContext()
    {
        var options = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite($"Data Source={_dbPath}")
            .Options;
        return new AppDbContext(options);
    }

    [Fact]
    public void Seed_ImportsExactRowCountsFromTheRealLgdCsvFiles()
    {
        using var db = OpenContext();
        db.Database.Migrate();

        SeedData.Seed(db);

        Assert.Equal(36, db.Districts.Count());
        Assert.Equal(355, db.Talukas.Count());
        Assert.Equal(44595, db.Villages.Count());
        Assert.Equal(6, db.Crops.Count());
    }

    [Fact]
    public void Seed_ResolvesTalukaAndVillageForeignKeysToTheirRealParents()
    {
        using var db = OpenContext();
        db.Database.Migrate();

        SeedData.Seed(db);

        var pune = db.Districts.Single(d => d.NameEn == "Pune");
        var haveli = db.Talukas.Single(t => t.DistrictId == pune.Id && t.NameEn == "Haveli");
        var villageInHaveli = db.Villages.Where(v => v.TalukaId == haveli.Id).ToList();

        Assert.NotEmpty(villageInHaveli);
        Assert.All(villageInHaveli, v => Assert.Equal(haveli.Id, v.TalukaId));
    }

    [Fact]
    public void Seed_ParsesTheQuotedCommaInAVillageNameCorrectly()
    {
        // backend/app/data/mh_villages.csv has a handful of village
        // names with a literal comma inside a quoted CSV field (e.g.
        // "घाटशावली," at lgd_code 559634) -- a naive Split(',') would
        // corrupt this row's column count instead of just its text, so
        // this specifically pins that the quote-aware parser handles it.
        using var db = OpenContext();
        db.Database.Migrate();

        SeedData.Seed(db);

        var village = db.Villages.Single(v => v.LgdCode == "559634");
        Assert.Equal("Gogalwadi", village.NameEn);
        Assert.Equal("घाटशावली,", village.NameMr);
    }

    [Fact]
    public void Seed_IsIdempotent_SecondRunDoesNotDuplicateRows()
    {
        using var db = OpenContext();
        db.Database.Migrate();

        SeedData.Seed(db);
        SeedData.Seed(db);

        Assert.Equal(36, db.Districts.Count());
        Assert.Equal(355, db.Talukas.Count());
        Assert.Equal(44595, db.Villages.Count());
    }
}
