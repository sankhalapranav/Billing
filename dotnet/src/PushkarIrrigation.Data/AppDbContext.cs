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
    public DbSet<FarmerDocument> FarmerDocuments => Set<FarmerDocument>();
    public DbSet<Quotation> Quotations => Set<Quotation>();
    public DbSet<QuotationItem> QuotationItems => Set<QuotationItem>();
    public DbSet<ProductCategory> ProductCategories => Set<ProductCategory>();
    public DbSet<Product> Products => Set<Product>();
    public DbSet<Supplier> Suppliers => Set<Supplier>();
    public DbSet<Purchase> Purchases => Set<Purchase>();
    public DbSet<PurchaseComponentItem> PurchaseComponentItems => Set<PurchaseComponentItem>();
    public DbSet<PurchaseItem> PurchaseItems => Set<PurchaseItem>();
    public DbSet<StockMovement> StockMovements => Set<StockMovement>();
    public DbSet<ComponentOpeningBalance> ComponentOpeningBalances => Set<ComponentOpeningBalance>();
    public DbSet<GstrFiling> GstrFilings => Set<GstrFiling>();
    public DbSet<Order> Orders => Set<Order>();
    public DbSet<OrderItem> OrderItems => Set<OrderItem>();
    public DbSet<Invoice> Invoices => Set<Invoice>();
    public DbSet<InvoiceItem> InvoiceItems => Set<InvoiceItem>();
    public DbSet<Payment> Payments => Set<Payment>();
    public DbSet<DeliveryChallan> DeliveryChallans => Set<DeliveryChallan>();
    public DbSet<DeliveryChallanItem> DeliveryChallanItems => Set<DeliveryChallanItem>();
    public DbSet<SubsidyInstallment> SubsidyInstallments => Set<SubsidyInstallment>();
    public DbSet<District> Districts => Set<District>();
    public DbSet<Taluka> Talukas => Set<Taluka>();
    public DbSet<Village> Villages => Set<Village>();
    public DbSet<Crop> Crops => Set<Crop>();
    public DbSet<Scheme> Schemes => Set<Scheme>();
    public DbSet<SchemeSubsidyRate> SchemeSubsidyRates => Set<SchemeSubsidyRate>();
    public DbSet<SchemeSettings> SchemeSettings => Set<SchemeSettings>();
    public DbSet<LandParcel> LandParcels => Set<LandParcel>();
    public DbSet<LandParcelCorner> LandParcelCorners => Set<LandParcelCorner>();
    public DbSet<Project> Projects => Set<Project>();
    public DbSet<SchemeFile> SchemeFiles => Set<SchemeFile>();
    public DbSet<FieldPlot> FieldPlots => Set<FieldPlot>();
    public DbSet<FieldPlotElement> FieldPlotElements => Set<FieldPlotElement>();
    public DbSet<JointHolder> JointHolders => Set<JointHolder>();
    public DbSet<CaseStatusHistory> CaseStatusHistories => Set<CaseStatusHistory>();
    public DbSet<Design> Designs => Set<Design>();
    public DbSet<BoqItem> BoqItems => Set<BoqItem>();
    public DbSet<GovernmentRecordsLink> GovernmentRecordsLinks => Set<GovernmentRecordsLink>();
    public DbSet<User> Users => Set<User>();
    public DbSet<UserSession> UserSessions => Set<UserSession>();
    public DbSet<AuditLog> AuditLogs => Set<AuditLog>();
    public DbSet<SalesReturn> SalesReturns => Set<SalesReturn>();
    public DbSet<SalesReturnItem> SalesReturnItems => Set<SalesReturnItem>();
    public DbSet<PurchaseReturn> PurchaseReturns => Set<PurchaseReturn>();
    public DbSet<PurchaseReturnItem> PurchaseReturnItems => Set<PurchaseReturnItem>();
    public DbSet<ProductSerial> ProductSerials => Set<ProductSerial>();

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

        modelBuilder.Entity<Quotation>()
            .HasOne<Quotation>()
            .WithMany()
            .HasForeignKey(q => q.RootQuotationId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Quotation>()
            .HasOne<Quotation>()
            .WithMany()
            .HasForeignKey(q => q.SupersededByQuotationId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<ProductSerial>()
            .HasIndex(s => s.SerialNumber)
            .IsUnique();

        modelBuilder.Entity<ProductSerial>()
            .HasOne<Product>()
            .WithMany()
            .HasForeignKey(s => s.ProductId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<ProductSerial>()
            .HasOne<PurchaseItem>()
            .WithMany()
            .HasForeignKey(s => s.PurchaseItemId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<ProductSerial>()
            .HasOne<InvoiceItem>()
            .WithMany()
            .HasForeignKey(s => s.InvoiceItemId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<ProductSerial>()
            .HasOne<Farmer>()
            .WithMany()
            .HasForeignKey(s => s.FarmerId)
            .OnDelete(DeleteBehavior.Restrict);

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

        // Restrict (not cascade) at the DB level is the backstop;
        // ManufacturingCompaniesController.Delete checks the same
        // four tables itself first, so a blocked delete comes back as a
        // clean 400 with an explanation rather than an unhandled SQLite
        // FK-constraint exception surfacing as a raw 500.
        modelBuilder.Entity<Purchase>()
            .HasOne<ManufacturingCompany>()
            .WithMany()
            .HasForeignKey(p => p.ManufacturingCompanyId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Product>()
            .HasOne<ManufacturingCompany>()
            .WithMany()
            .HasForeignKey(p => p.ManufacturingCompanyId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Purchase>()
            .HasMany(p => p.ComponentItems)
            .WithOne()
            .HasForeignKey(i => i.PurchaseId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<Purchase>()
            .HasMany(p => p.Items)
            .WithOne()
            .HasForeignKey(i => i.PurchaseId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<PurchaseItem>()
            .HasOne<Product>()
            .WithMany()
            .HasForeignKey(i => i.ProductId)
            .OnDelete(DeleteBehavior.Restrict);

        // StockMovement.ProductId is a plain, unconfigured column, same
        // convention as elsewhere in this file -- a movement must
        // outlive the product it was posted against for an honest
        // historical ledger, so no cascade-delete relationship is
        // configured either way.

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

        modelBuilder.Entity<Invoice>()
            .HasOne<Order>()
            .WithMany()
            .HasForeignKey(i => i.OrderId)
            .OnDelete(DeleteBehavior.Restrict);

        // Payment rows are meaningless without their parent Invoice --
        // Cascade, same convention as CaseStatusHistory/SchemeFile above.
        modelBuilder.Entity<Payment>()
            .HasOne<Invoice>()
            .WithMany()
            .HasForeignKey(p => p.InvoiceId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<DeliveryChallan>()
            .HasOne<SchemeFile>()
            .WithMany()
            .HasForeignKey(c => c.SchemeFileId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<DeliveryChallan>()
            .HasOne<Order>()
            .WithMany()
            .HasForeignKey(c => c.OrderId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<DeliveryChallan>()
            .HasIndex(c => c.ChallanNumber)
            .IsUnique();

        modelBuilder.Entity<DeliveryChallan>()
            .HasMany(c => c.Items)
            .WithOne()
            .HasForeignKey(i => i.DeliveryChallanId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<DeliveryChallanItem>()
            .HasOne<OrderItem>()
            .WithMany()
            .HasForeignKey(i => i.OrderItemId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<DeliveryChallanItem>()
            .HasOne<Product>()
            .WithMany()
            .HasForeignKey(i => i.ProductId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Order>()
            .HasOne<Quotation>()
            .WithMany()
            .HasForeignKey(o => o.QuotationId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Order>()
            .HasOne<Project>()
            .WithMany()
            .HasForeignKey(o => o.ProjectId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Order>()
            .HasOne<SchemeFile>()
            .WithMany()
            .HasForeignKey(o => o.SchemeFileId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Order>()
            .HasIndex(o => o.OrderNumber)
            .IsUnique();

        modelBuilder.Entity<Order>()
            .HasMany(o => o.Items)
            .WithOne()
            .HasForeignKey(i => i.OrderId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<OrderItem>()
            .HasOne<Product>()
            .WithMany()
            .HasForeignKey(i => i.ProductId)
            .OnDelete(DeleteBehavior.Restrict);

        // Order.FarmerId is a plain, unconfigured column -- same
        // convention as Farmer's own location FKs elsewhere.

        modelBuilder.Entity<SubsidyInstallment>()
            .HasOne<SchemeFile>()
            .WithMany()
            .HasForeignKey(i => i.SchemeFileId)
            .OnDelete(DeleteBehavior.Cascade);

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

        modelBuilder.Entity<SchemeSubsidyRate>()
            .HasOne<Scheme>()
            .WithMany()
            .HasForeignKey(r => r.SchemeId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeSettings>()
            .HasOne<Scheme>()
            .WithMany()
            .HasForeignKey(s => s.SchemeId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeSettings>()
            .HasIndex(s => s.SchemeId)
            .IsUnique();

        modelBuilder.Entity<LandParcel>()
            .HasMany(p => p.Corners)
            .WithOne()
            .HasForeignKey(c => c.LandParcelId)
            .OnDelete(DeleteBehavior.Cascade);

        // LandParcel.FarmerId/DistrictId/TalukaId/VillageId are plain,
        // unconfigured columns -- same convention as Farmer's own
        // location FKs above.

        modelBuilder.Entity<Project>()
            .HasOne<LandParcel>()
            .WithMany()
            .HasForeignKey(p => p.LandParcelId)
            .OnDelete(DeleteBehavior.Restrict);

        // Project.FarmerId is a plain, unconfigured column -- same
        // convention as Farmer's own location FKs above.

        modelBuilder.Entity<SchemeFile>()
            .HasOne<Project>()
            .WithMany()
            .HasForeignKey(f => f.ProjectId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<Quotation>()
            .HasOne<Project>()
            .WithMany()
            .HasForeignKey(q => q.ProjectId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeFile>()
            .HasOne<Scheme>()
            .WithMany()
            .HasForeignKey(f => f.SchemeId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeFile>()
            .HasOne<LandParcel>()
            .WithMany()
            .HasForeignKey(f => f.LandParcelId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<FieldPlot>()
            .HasOne<SchemeFile>()
            .WithMany()
            .HasForeignKey(p => p.SchemeFileId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<FieldPlot>()
            .HasMany(p => p.Elements)
            .WithOne()
            .HasForeignKey(e => e.FieldPlotId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<SchemeFile>()
            .HasOne<Crop>()
            .WithMany()
            .HasForeignKey(f => f.CropId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeFile>()
            .HasOne<ManufacturingCompany>()
            .WithMany()
            .HasForeignKey(f => f.ManufacturingCompanyId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeFile>()
            .HasOne<SchemeSubsidyRate>()
            .WithMany()
            .HasForeignKey(f => f.SubsidyRateId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SchemeFile>()
            .HasIndex(f => f.FileNumber)
            .IsUnique();

        modelBuilder.Entity<SchemeFile>()
            .HasMany(f => f.JointHolders)
            .WithOne()
            .HasForeignKey(h => h.SchemeFileId)
            .OnDelete(DeleteBehavior.Cascade);

        // CaseStatusHistory rows are meaningless without their parent
        // SchemeFile -- Cascade, same convention as JointHolders above.
        modelBuilder.Entity<CaseStatusHistory>()
            .HasOne<SchemeFile>()
            .WithMany()
            .HasForeignKey(h => h.SchemeFileId)
            .OnDelete(DeleteBehavior.Cascade);

        // SchemeFile.FarmerId and PresanctionRecordedByUserId are plain,
        // unconfigured columns -- Farmer for the same reason as
        // elsewhere in this file, PresanctionRecordedByUserId because
        // there's no User entity in this port yet at all (multi-user
        // auth isn't ported -- see PORT_STATUS.md).

        modelBuilder.Entity<Design>()
            .HasIndex(d => d.SchemeFileId)
            .IsUnique();

        // Design.SchemeFileId, BoqItem.SchemeFileId/DesignId/ProductId are
        // plain, unconfigured columns -- same convention as elsewhere in
        // this file for FKs into a table this port hasn't given a real
        // relationship yet.

        modelBuilder.Entity<User>()
            .HasIndex(u => u.Username)
            .IsUnique();

        modelBuilder.Entity<UserSession>()
            .HasIndex(s => s.Token)
            .IsUnique();

        // Returns are genuinely new (no Python precedent) -- Restrict on
        // the parent Invoice/Purchase FK (a bill with a return against it
        // shouldn't be deletable out from under it, same convention as
        // ManufacturingCompany above), Cascade on each return's own Items.
        modelBuilder.Entity<SalesReturn>()
            .HasOne<Invoice>()
            .WithMany()
            .HasForeignKey(r => r.InvoiceId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<SalesReturn>()
            .HasMany(r => r.Items)
            .WithOne()
            .HasForeignKey(i => i.SalesReturnId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<SalesReturnItem>()
            .HasOne<InvoiceItem>()
            .WithMany()
            .HasForeignKey(i => i.InvoiceItemId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<PurchaseReturn>()
            .HasOne<Purchase>()
            .WithMany()
            .HasForeignKey(r => r.PurchaseId)
            .OnDelete(DeleteBehavior.Restrict);

        modelBuilder.Entity<PurchaseReturn>()
            .HasMany(r => r.Items)
            .WithOne()
            .HasForeignKey(i => i.PurchaseReturnId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<PurchaseReturnItem>()
            .HasOne<PurchaseItem>()
            .WithMany()
            .HasForeignKey(i => i.PurchaseItemId)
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
