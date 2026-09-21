using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// The "Delivery Challan: Generate with farmer details, items delivered,
/// CML No. and Batch No." step of the 15-stage farmer-case workflow (see
/// PORT_STATUS.md's Wave 89 section). Create is the only place a
/// DeliveryChallan is ever made -- it snapshots the SchemeFile's current
/// BoqItem rows into DeliveryChallanItem rows (so the challan stays
/// accurate to what was actually handed over, even if the BOQ is edited
/// afterward) and nudges the case into CaseStages.DeliveryChallan, same
/// non-regressing guard PaymentLedger already established for
/// CaseStages.Payment. Shared between a future API controller and
/// SchemeFiles.razor (MAUI, direct DB), same "one copy of the logic"
/// convention as CaseStatusLedger/CustomerFixedLedger/PaymentLedger.
/// </summary>
public static class DeliveryChallanLedger
{
    public sealed class DeliveryChallanValidationError(string message) : Exception(message);

    /// <summary>Same "{prefix}/{fy}/{seq:0000}" numbering convention as
    /// quotations/invoices, prefixed "DC" instead of the shop's own
    /// invoice prefix so a Delivery Challan number is never confused with
    /// a Quotation or Tax Invoice number.</summary>
    private static async Task<string> NextChallanNumberAsync(AppDbContext db)
    {
        var fy = Domain.Billing.FinancialYear.Current();
        var stub = $"DC/{fy}/";
        var count = await db.DeliveryChallans.CountAsync(c => c.ChallanNumber.StartsWith(stub));
        return $"{stub}{count + 1:D4}";
    }

    public static async Task<DeliveryChallan> Create(AppDbContext db, int schemeFileId, string recordedBy, string? vehicleNo = null, string? note = null)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
        if (schemeFile is null) throw new DeliveryChallanValidationError("Scheme file not found");

        var boqItems = await db.BoqItems.Where(b => b.SchemeFileId == schemeFileId).OrderBy(b => b.SortOrder).ToListAsync();

        var challan = new DeliveryChallan
        {
            SchemeFileId = schemeFileId,
            ChallanNumber = await NextChallanNumberAsync(db),
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            VehicleNo = vehicleNo,
            Note = note,
            RecordedBy = recordedBy,
        };

        var sortOrder = 0;
        foreach (var item in boqItems)
        {
            challan.Items.Add(new DeliveryChallanItem
            {
                Name = item.Name,
                BatchNo = item.BatchNo,
                CmlNo = item.CmlNo,
                SizeSpec = item.SizeSpec,
                Quantity = item.Quantity,
                Unit = item.Unit,
                SortOrder = sortOrder++,
            });
        }

        db.DeliveryChallans.Add(challan);
        await db.SaveChangesAsync();

        if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.DeliveryChallan))
            await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.DeliveryChallan, recordedBy, $"Delivery challan {challan.ChallanNumber} generated");

        return challan;
    }

    public static Task<List<DeliveryChallan>> ListForSchemeFile(AppDbContext db, int schemeFileId) =>
        db.DeliveryChallans.Include(c => c.Items).Where(c => c.SchemeFileId == schemeFileId).OrderByDescending(c => c.Id).ToListAsync();

    public static Task<List<DeliveryChallan>> ListForOrder(AppDbContext db, int orderId) =>
        db.DeliveryChallans.Include(c => c.Items).Where(c => c.OrderId == orderId).OrderByDescending(c => c.Id).ToListAsync();

    public static Task<DeliveryChallan?> Get(AppDbContext db, int id) =>
        db.DeliveryChallans.Include(c => c.Items).FirstOrDefaultAsync(c => c.Id == id);

    public sealed record DeliveryLineIn(int OrderItemId, double Quantity, string? BatchNo);

    /// <summary>The Order-driven counterpart of Create above -- "One
    /// order can have multiple Delivery Challans... Ordered Qty,
    /// Delivered Qty, Remaining Qty" (spec section 25). Each line is
    /// capped at its own OrderItem's own remaining-deliverable quantity
    /// (enforced here, not just trusted from the caller, same
    /// convention ReturnsLedger's own remaining-returnable check
    /// already established), increments OrderItem.DeliveredQuantity,
    /// and -- unlike the plain BOQ-snapshot Create above -- actually
    /// posts a StockMovement per product-linked line via
    /// StockLedger.PostDeliveryChallanStockOut, since this is genuinely
    /// the first (and, in this wave, only) point an Order-sourced sale
    /// ever moves stock. Marks the Order "delivered" once every line's
    /// remaining quantity reaches zero.</summary>
    public static async Task<DeliveryChallan> CreateFromOrder(AppDbContext db, int orderId, List<DeliveryLineIn> lines, string recordedBy, string? vehicleNo = null, string? note = null)
    {
        var order = await db.Orders.Include(o => o.Items).FirstOrDefaultAsync(o => o.Id == orderId);
        if (order is null) throw new DeliveryChallanValidationError("Order not found");

        var itemsById = order.Items.ToDictionary(i => i.Id);
        foreach (var line in lines)
        {
            if (!itemsById.TryGetValue(line.OrderItemId, out var orderItem))
                throw new DeliveryChallanValidationError($"Order item {line.OrderItemId} does not belong to this order");
            var remaining = orderItem.Quantity - orderItem.DeliveredQuantity;
            if (line.Quantity <= 0) throw new DeliveryChallanValidationError("Delivered quantity must be greater than zero");
            if (line.Quantity > remaining) throw new DeliveryChallanValidationError($"Cannot deliver {line.Quantity} of '{orderItem.Description}' -- only {remaining} remaining");
        }

        var challan = new DeliveryChallan
        {
            SchemeFileId = order.SchemeFileId,
            OrderId = order.Id,
            ChallanNumber = await NextChallanNumberAsync(db),
            Date = DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            VehicleNo = vehicleNo,
            Note = note,
            RecordedBy = recordedBy,
        };

        var sortOrder = 0;
        foreach (var line in lines)
        {
            var orderItem = itemsById[line.OrderItemId];
            challan.Items.Add(new DeliveryChallanItem
            {
                OrderItemId = orderItem.Id,
                ProductId = orderItem.ProductId,
                Name = orderItem.Description,
                BatchNo = line.BatchNo,
                SizeSpec = orderItem.SizeSpec,
                Quantity = line.Quantity,
                Unit = orderItem.Unit,
                SortOrder = sortOrder++,
            });
            orderItem.DeliveredQuantity += line.Quantity;
        }

        db.DeliveryChallans.Add(challan);
        await db.SaveChangesAsync();
        StockLedger.PostDeliveryChallanStockOut(db, challan);
        await db.SaveChangesAsync();

        if (order.Items.All(i => i.DeliveredQuantity >= i.Quantity))
            order.Status = "delivered";
        await db.SaveChangesAsync();

        if (order.SchemeFileId is int schemeFileId)
        {
            var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
            if (schemeFile is not null)
            {
                if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.DeliveryChallan))
                    await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.DeliveryChallan, recordedBy, $"Delivery challan {challan.ChallanNumber} generated");
                if (CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.StockOut))
                    await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.StockOut, recordedBy, $"Stock posted out via {challan.ChallanNumber}");
            }
        }

        return challan;
    }
}
