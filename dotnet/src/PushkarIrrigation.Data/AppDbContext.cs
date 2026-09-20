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
    public DbSet<Supplier> Suppliers => Set<Supplier>();
    public DbSet<Purchase> Purchases => Set<Purchase>();
    public DbSet<PurchaseComponentItem> PurchaseComponentItems => Set<PurchaseComponentItem>();
    public DbSet<ComponentOpeningBalance> ComponentOpeningBalances => Set<ComponentOpeningBalance>();
    public DbSet<GstrFiling> GstrFilings => Set<GstrFiling>();
    public DbSet<Invoice> Invoices => Set<Invoice>();
    public DbSet<InvoiceItem> InvoiceItems => Set<InvoiceItem>();
    public DbSet<District> Districts => Set<District>();
    public DbSet<Taluka> Talukas => Set<Taluka>();
    public DbSet<Village> Villages => Set<Village>();
    public DbSet<Crop> Crops => Set<Crop>();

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

        modelBuilder.Entity<Purchase>()
            .HasOne<Supplier>()
            .WithMany()
            .HasForeignKey(p => p.SupplierId)
            .OnDelete(DeleteBehavior.Restrict);

        // Unconditional for now, same as ManufacturingCompanyController's own
        // delete -- the Python backend's referential delete guard on
        // ManufacturingCompany (refuses delete while Purchase/opening-balance/
        // GSTR rows exist) isn't ported yet either. See PORT_STATUS.md.
        modelBuilder.Entity<Purchase>()
            .HasOne<ManufacturingCompany>()
            .WithMany()
            .HasForeignKey(p => p.ManufacturingCompanyId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Purchase>()
            .HasMany(p => p.ComponentItems)
            .WithOne()
            .HasForeignKey(i => i.PurchaseId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<ComponentOpeningBalance>()
            .HasOne<ManufacturingCompany>()
            .WithMany()
            .HasForeignKey(b => b.ManufacturingCompanyId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<ComponentOpeningBalance>()
            .HasIndex(b => new { b.ManufacturingCompanyId, b.FinancialYear, b.CategoryCode })
            .IsUnique();

        modelBuilder.Entity<GstrFiling>()
            .HasOne<ManufacturingCompany>()
            .WithMany()
            .HasForeignKey(g => g.ManufacturingCompanyId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<GstrFiling>()
            .HasIndex(g => new { g.ManufacturingCompanyId, g.FinancialYear, g.Month })
            .IsUnique();

        modelBuilder.Entity<Invoice>()
            .HasMany(i => i.Items)
            .WithOne()
            .HasForeignKey(i => i.InvoiceId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<Invoice>()
            .HasIndex(i => i.InvoiceNumber)
            .IsUnique();

        modelBuilder.Entity<InvoiceItem>()
            .HasOne<Product>()
            .WithMany()
            .HasForeignKey(i => i.ProductId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Taluka>()
            .HasOne<District>()
            .WithMany(d => d.Talukas)
            .HasForeignKey(t => t.DistrictId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Village>()
            .HasOne<Taluka>()
            .WithMany(t => t.Villages)
            .HasForeignKey(v => v.TalukaId)
            .OnDelete(DeleteBehavior.Restrict);

        // Farmer.DistrictId/TalukaId/VillageId are deliberately left as
        // plain, unconfigured columns here -- no HasOne/WithMany, so EF
        // never infers a real FK constraint from them (see Farmer.cs's
        // own doc comment for why they're not real relationships yet).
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
