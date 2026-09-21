using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The customer's own full-architecture spec's Order stage (see Order.cs's
/// own doc comment): "Convert Quotation to Order... No duplicate data
/// entry" (section 10) and "Once customer is fixed, the agreed rates must
/// be locked" (section 9). ConvertToOrder is the only place an Order is
/// ever created -- it locks each line's rate/discount at that instant,
/// never re-reads Product afterward. ConvertToInvoice is the Order-
/// sourced sibling of QuotationsController.ConvertToInvoice: same PR/
/// Sanction gate (TaxInvoiceGate) and auto-Annexure generation, but
/// deliberately never calls StockLedger.PostInvoiceStockOut -- an
/// Order-sourced sale's stock already moved at DeliveryChallanLedger.
/// CreateFromOrder time (Stock Out -> Delivery Challan -> Tax Invoice,
/// per the spec's own pipeline order), so invoicing it a second time
/// would double-post. A direct Quotation.ConvertToInvoice (no Order in
/// between) is untouched by any of this and still posts stock at
/// invoice time exactly as before -- that remains the fast/simple path
/// for a sale that never goes through a formal Order.
/// </summary>
public static class OrderLedger
{
    public sealed class OrderValidationError(string message) : Exception(message);

    private static async Task<string> NextOrderNumberAsync(AppDbContext db, string prefix, string fy)
    {
        var stub = $"{prefix}/ORD/{fy}/";
        var count = await db.Orders.CountAsync(o => o.OrderNumber.StartsWith(stub));
        return $"{stub}{count + 1:D4}";
    }

    public static async Task<Order> ConvertToOrder(AppDbContext db, int quotationId, string userName)
    {
        var quotation = await db.Quotations.Include(q => q.Items).FirstOrDefaultAsync(q => q.Id == quotationId);
        if (quotation is null) throw new OrderValidationError("Quotation not found");
        if (quotation.Status is "ordered" or "billed")
            throw new OrderValidationError($"Quotation is already {quotation.Status}");

        var settings = await db.Settings.FirstOrDefaultAsync();
        var fy = FinancialYear.Current();
        var order = new Order
        {
            QuotationId = quotation.Id,
            FarmerId = quotation.FarmerId,
            ProjectId = quotation.ProjectId,
            SchemeFileId = quotation.SchemeFileId,
            OrderNumber = await NextOrderNumberAsync(db, settings?.InvoicePrefix ?? "PSH", fy),
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            SubtotalPaise = quotation.SubtotalPaise,
            CgstPaise = quotation.CgstPaise,
            SgstPaise = quotation.SgstPaise,
            GrandTotalPaise = quotation.GrandTotalPaise,
            SubsidyPaise = quotation.SubsidyPaise,
            FarmerPayablePaise = quotation.FarmerPayablePaise,
            Status = "open",
        };
        foreach (var item in quotation.Items)
        {
            order.Items.Add(new OrderItem
            {
                ProductId = item.ProductId,
                Description = item.Description,
                SizeSpec = item.SizeSpec,
                Quantity = item.Quantity,
                Unit = item.Unit,
                RatePaise = item.RatePaise,
                DiscountPct = item.DiscountPct,
                AmountPaise = item.AmountPaise,
            });
        }

        db.Orders.Add(order);
        quotation.Status = "ordered";
        // Same lock point as CustomerFixedLedger.MarkCustomerFixed --
        // committing to an Order is "the customer is fixed" for a plain
        // cash quotation that never gets a SchemeFile at all.
        QuotationVersionLedger.Lock(quotation);
        await db.SaveChangesAsync();

        if (order.SchemeFileId is int schemeFileId)
        {
            var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
            if (schemeFile is not null && CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.CustomerFixed))
                await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.CustomerFixed, userName, $"Order {order.OrderNumber} placed");
        }

        return order;
    }

    /// <summary>Creates the Invoice and advances the case to
    /// CaseStages.TaxInvoice. Deliberately does NOT render/save the
    /// Annexure 5/6/7 PDFs itself -- where those get written to disk
    /// differs by host (API's UploadPaths vs. MAUI's own local uploads
    /// folder), same reason PapersContextBuilder's own doc comment gives
    /// for not centralizing that part either. The caller (OrdersController,
    /// or a future MAUI Orders page) generates and saves them the same
    /// way QuotationsController.ConvertToInvoice already does, then calls
    /// TaxInvoiceGate.AdvanceToAnnexuresStage once they're saved.</summary>
    public static async Task<Invoice> ConvertToInvoice(AppDbContext db, int orderId, string userName)
    {
        var order = await db.Orders.Include(o => o.Items).FirstOrDefaultAsync(o => o.Id == orderId);
        if (order is null) throw new OrderValidationError("Order not found");
        if (order.Status == "invoiced") throw new OrderValidationError("Order is already invoiced");

        if (order.SchemeFileId is int gatedSchemeFileId)
        {
            var schemeFile = await db.SchemeFiles.FindAsync(gatedSchemeFileId);
            if (schemeFile is not null && string.IsNullOrWhiteSpace(schemeFile.PresanctionDate))
                throw new OrderValidationError("Cannot generate a Tax Invoice before PR/Sanction is recorded for this case");
        }

        var settings = await db.Settings.FirstOrDefaultAsync();
        var fy = FinancialYear.Current();
        var stub = $"{settings?.InvoicePrefix ?? "PSH"}/{fy}/";
        var count = await db.Invoices.CountAsync(i => i.InvoiceNumber.StartsWith(stub));

        var invoice = new Invoice
        {
            QuotationId = order.QuotationId,
            OrderId = order.Id,
            SchemeFileId = order.SchemeFileId,
            FarmerId = order.FarmerId,
            InvoiceNumber = $"{stub}{count + 1:D4}",
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            SubtotalPaise = order.SubtotalPaise,
            CgstPaise = order.CgstPaise,
            SgstPaise = order.SgstPaise,
            TotalPaise = order.GrandTotalPaise,
            PaidPaise = 0,
            BalancePaise = order.GrandTotalPaise,
            Status = "unpaid",
        };
        foreach (var item in order.Items)
        {
            invoice.Items.Add(new InvoiceItem
            {
                ProductId = item.ProductId,
                Description = item.Description,
                Quantity = item.Quantity,
                Unit = item.Unit,
                RatePaise = item.RatePaise,
                AmountPaise = item.AmountPaise,
            });
        }

        db.Invoices.Add(invoice);
        order.Status = "invoiced";
        // Deliberately no StockLedger.PostInvoiceStockOut here -- see
        // this class's own doc comment for why.
        await db.SaveChangesAsync();

        if (order.SchemeFileId is int schemeFileId)
            await TaxInvoiceGate.AdvanceToTaxInvoiceStage(db, schemeFileId, userName);

        return invoice;
    }

    public static Task<List<Order>> ListForFarmer(AppDbContext db, int farmerId) =>
        db.Orders.Include(o => o.Items).Where(o => o.FarmerId == farmerId).OrderByDescending(o => o.Id).ToListAsync();

    public static Task<Order?> Get(AppDbContext db, int id) =>
        db.Orders.Include(o => o.Items).FirstOrDefaultAsync(o => o.Id == id);

    /// <summary>Wave Q's audit-trail hardening: Order.Status has
    /// documented "cancelled" as a valid value since Wave K, but nothing
    /// ever set it -- this is that real implementation, with a
    /// mandatory reason recorded to AuditLog, replacing what would
    /// otherwise be the only way to abandon an order (a hard delete this
    /// port never actually exposed for Order, but easily could have).
    /// Never reverses stock already moved by a Delivery Challan -- that
    /// is a Sales Return's job (a separate, already-real feature), not
    /// this one; cancelling only stops the order from progressing
    /// further and is refused once it's already been invoiced.</summary>
    public static async Task<Order> Cancel(AppDbContext db, int orderId, string reason, string userName)
    {
        if (string.IsNullOrWhiteSpace(reason))
            throw new OrderValidationError("A reason is required to cancel an order");

        var order = await db.Orders.FindAsync(orderId);
        if (order is null) throw new OrderValidationError("Order not found");
        if (order.Status == "invoiced") throw new OrderValidationError("Can't cancel an order that's already been invoiced");
        if (order.Status == "cancelled") throw new OrderValidationError("This order is already cancelled");

        AuditLogger.RecordAction(db, userName, "Order", order.Id, order.OrderNumber, "cancel", order.Status, "cancelled", reason);
        order.Status = "cancelled";
        await db.SaveChangesAsync();

        return order;
    }
}
