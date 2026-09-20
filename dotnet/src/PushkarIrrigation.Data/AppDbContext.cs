using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Port of the Python backend's SQLAlchemy `Base` + per-model tables
/// (app/db.py, app/models/*). Only the tables needed by this first
/// vertical slice (Settings, QuotationSettings, ManufacturingCompany,
/// Farmer, Quotation/QuotationItem) are mapped so far -- see the .NET
/// port's own PORT_STATUS.md for what's ported vs. still pending.
/// </summary>
public class AppDbContext : DbContext
{
    public AppDbContext(DbContextOptions<AppDbContext> options) : base(options) { }

    public DbSet<Settings> Settings => Set<Settings>();
    public DbSet<QuotationSettings> QuotationSettings => Set<QuotationSettings>();
    public DbSet<ManufacturingCompany> ManufacturingCompanies => Set<ManufacturingCompany>();
    public DbSet<Farmer> Farmers => Set<Farmer>();
    public DbSet<Quotation> Quotations => Set<Quotation>();
    public DbSet<QuotationItem> QuotationItems => Set<QuotationItem>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<Quotation>()
            .HasMany(q => q.Items)
            .WithOne()
            .HasForeignKey(i => i.QuotationId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<Quotation>()
            .HasIndex(q => q.QuotationNumber)
            .IsUnique();
    }

    /// <summary>
    /// Sets UpdatedAt on every modified row before saving -- the direct
    /// equivalent of SQLAlchemy's per-column `onupdate=datetime.utcnow`
    /// on TimestampedBase, which EF Core has no built-in analogue for.
    /// </summary>
    public override int SaveChanges()
    {
        TouchUpdatedAt();
        return base.SaveChanges();
    }

    public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
    {
        TouchUpdatedAt();
        return base.SaveChangesAsync(cancellationToken);
    }

    private void TouchUpdatedAt()
    {
        foreach (var entry in ChangeTracker.Entries<EntityBase>())
        {
            if (entry.State == EntityState.Modified)
                entry.Entity.UpdatedAt = DateTime.UtcNow;
        }
    }
}
