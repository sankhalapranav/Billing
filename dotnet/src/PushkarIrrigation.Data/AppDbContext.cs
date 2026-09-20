using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// Port of the Python backend's SQLAlchemy `Base` + per-model tables
/// (app/db.py, app/models/*). Only the tables needed so far (Settings,
/// QuotationSettings, ManufacturingCompany, Farmer, Quotation/
/// QuotationItem, ProductCategory/Product) are mapped -- see the .NET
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
    public DbSet<ProductCategory> ProductCategories => Set<ProductCategory>();
    public DbSet<Product> Products => Set<Product>();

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

        modelBuilder.Entity<ProductCategory>()
            .HasMany(c => c.Products)
            .WithOne()
            .HasForeignKey(p => p.CategoryId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<QuotationItem>()
            .HasOne<Product>()
            .WithMany()
            .HasForeignKey(i => i.ProductId)
            .OnDelete(DeleteBehavior.Restrict);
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
