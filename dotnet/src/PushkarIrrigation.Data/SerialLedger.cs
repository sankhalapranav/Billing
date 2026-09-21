using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's Purchase -&gt; Batch/
/// Serial -&gt; Delivery -&gt; Farmer -&gt; Invoice -&gt; Warranty
/// traceability chain (section 40), for equipment products where
/// Product.SerialNumberRequired is true -- previously a decorative
/// checkbox nothing ever read (see PORT_STATUS.md's Wave 101/M
/// section). RecordSerialsForPurchase creates one ProductSerial row per
/// physical unit at purchase time; AssignToInvoiceItem consumes those
/// rows at sale time, stamping the farmer/date/warranty-expiry onto the
/// same row so Trace can walk the whole chain from a bare serial number
/// with no separate warranty table to join through.
/// </summary>
public static class SerialLedger
{
    public sealed class SerialValidationError(string message) : Exception(message);

    public sealed record SerialIn(string SerialNumber, string? EngineNumber = null, string? ChassisNumber = null);

    /// <summary>Checked before the owning Purchase is ever saved, so a
    /// bad serial list (wrong count, blank, already recorded) never
    /// leaves a partially-created Purchase behind. A product with
    /// SerialNumberRequired must get exactly one serial per unit on the
    /// line; a product without it may still record serials (e.g. for
    /// optional traceability) but isn't forced to.</summary>
    public static async Task ValidateSerialsForPurchase(AppDbContext db, Product product, double quantity, List<SerialIn> serials)
    {
        if (product.SerialNumberRequired && serials.Count != (int)quantity)
            throw new SerialValidationError(
                $"{product.SizeSpec} requires one serial number per unit -- expected {(int)quantity}, got {serials.Count}");

        foreach (var s in serials)
        {
            if (string.IsNullOrWhiteSpace(s.SerialNumber))
                throw new SerialValidationError("Serial number cannot be blank");
            if (await db.ProductSerials.AnyAsync(p => p.SerialNumber == s.SerialNumber))
                throw new SerialValidationError($"Serial number '{s.SerialNumber}' is already recorded");
        }
    }

    /// <summary>Called right after a PurchaseItem is saved (real Id in
    /// hand) -- assumes ValidateSerialsForPurchase already passed for
    /// this same list, so this only ever fails on a genuine race with
    /// another save in between (acceptable for this single-shop desktop
    /// app, same tolerance every other ledger in this port accepts).</summary>
    public static async Task RecordSerialsForPurchase(AppDbContext db, PurchaseItem item, List<SerialIn> serials)
    {
        foreach (var s in serials)
        {
            if (await db.ProductSerials.AnyAsync(p => p.SerialNumber == s.SerialNumber))
                throw new SerialValidationError($"Serial number '{s.SerialNumber}' is already recorded");

            db.ProductSerials.Add(new ProductSerial
            {
                ProductId = item.ProductId,
                PurchaseItemId = item.Id,
                SerialNumber = s.SerialNumber.Trim(),
                EngineNumber = s.EngineNumber,
                ChassisNumber = s.ChassisNumber,
                Status = "in_stock",
            });
        }
        await db.SaveChangesAsync();
    }

    public static Task<List<ProductSerial>> AvailableSerials(AppDbContext db, int productId) =>
        db.ProductSerials.Where(s => s.ProductId == productId && s.Status == "in_stock").OrderBy(s => s.SerialNumber).ToListAsync();

    /// <summary>Consumes exactly Quantity in-stock serials belonging to
    /// this InvoiceItem's own product, marking each sold and stamping
    /// FarmerId/SoldOn/WarrantyExpiresOn (Product.WarrantyMonths applied
    /// from the invoice's own date) onto it.</summary>
    public static async Task AssignToInvoiceItem(AppDbContext db, int invoiceItemId, List<string> serialNumbers)
    {
        var invoiceItem = await db.InvoiceItems.FindAsync(invoiceItemId);
        if (invoiceItem is null) throw new SerialValidationError("Invoice item not found");
        var invoice = await db.Invoices.FindAsync(invoiceItem.InvoiceId);
        if (invoice is null) throw new SerialValidationError("Invoice not found");

        if (serialNumbers.Count != (int)invoiceItem.Quantity)
            throw new SerialValidationError($"Expected {(int)invoiceItem.Quantity} serial number(s), got {serialNumbers.Count}");

        var product = invoiceItem.ProductId is int pid ? await db.Products.FindAsync(pid) : null;
        var warrantyExpiresOn = product?.WarrantyMonths is int months
            ? DateOnly.Parse(invoice.Date).AddMonths(months).ToString("yyyy-MM-dd")
            : null;

        foreach (var serialNumber in serialNumbers.Select(s => s.Trim()))
        {
            var serial = await db.ProductSerials.FirstOrDefaultAsync(s => s.SerialNumber == serialNumber);
            if (serial is null) throw new SerialValidationError($"Serial number '{serialNumber}' not found");
            if (serial.ProductId != invoiceItem.ProductId)
                throw new SerialValidationError($"Serial number '{serialNumber}' does not belong to this product");
            if (serial.Status != "in_stock")
                throw new SerialValidationError($"Serial number '{serialNumber}' is not in stock");

            serial.Status = "sold";
            serial.InvoiceItemId = invoiceItem.Id;
            serial.FarmerId = invoice.FarmerId;
            serial.SoldOn = invoice.Date;
            serial.WarrantyExpiresOn = warrantyExpiresOn;
        }
        await db.SaveChangesAsync();
    }

    public sealed record TraceRow(
        string SerialNumber, string? EngineNumber, string? ChassisNumber, string Status,
        int ProductId, string ProductSizeSpec,
        int PurchaseId, string PurchaseBillNo, string PurchaseBillDate,
        int? InvoiceId, string? InvoiceNumber, string? InvoiceDate,
        int? FarmerId, string? FarmerName, string? SoldOn, string? WarrantyExpiresOn
    );

    /// <summary>The whole Purchase -&gt; Serial -&gt; Invoice -&gt;
    /// Farmer -&gt; Warranty chain for one serial number, in a single
    /// call -- what a Farmer 360 profile or a warranty-claim lookup
    /// actually needs.</summary>
    public static async Task<TraceRow> Trace(AppDbContext db, string serialNumber)
    {
        var serial = await db.ProductSerials.FirstOrDefaultAsync(s => s.SerialNumber == serialNumber);
        if (serial is null) throw new SerialValidationError("Serial number not found");

        var product = await db.Products.FindAsync(serial.ProductId);
        var purchaseItem = await db.PurchaseItems.FindAsync(serial.PurchaseItemId);
        var purchase = purchaseItem is null ? null : await db.Purchases.FindAsync(purchaseItem.PurchaseId);
        var invoiceItem = serial.InvoiceItemId is int iid ? await db.InvoiceItems.FindAsync(iid) : null;
        var invoice = invoiceItem is null ? null : await db.Invoices.FindAsync(invoiceItem.InvoiceId);
        var farmer = serial.FarmerId is int fid ? await db.Farmers.FindAsync(fid) : null;

        return new TraceRow(
            serial.SerialNumber, serial.EngineNumber, serial.ChassisNumber, serial.Status,
            serial.ProductId, product?.SizeSpec ?? "",
            purchase?.Id ?? 0, purchase?.BillNo ?? "", purchase?.BillDate ?? "",
            invoice?.Id, invoice?.InvoiceNumber, invoice?.Date,
            serial.FarmerId, farmer?.Name, serial.SoldOn, serial.WarrantyExpiresOn
        );
    }
}
