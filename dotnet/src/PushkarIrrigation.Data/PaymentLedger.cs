using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Data;

/// <summary>
/// Closes the dead Invoice.PaidPaise field (see PORT_STATUS.md's Core
/// Application Flow audit): Record is the only place a Payment row is
/// ever created, and the only place Invoice.PaidPaise/BalancePaise/
/// Status are ever updated after Invoice creation. Also nudges the
/// linked SchemeFile case (if any) into CaseStages.Payment the first
/// time a payment lands against it -- guarded so it never moves a case
/// backwards if it has already progressed further (e.g. a second
/// instalment paid after the case already reached Tax Invoice). Shared
/// between a future InvoicesController endpoint and Invoices.razor
/// (MAUI, direct DB), same "one copy of the logic" convention as
/// ReturnsLedger/CaseStatusLedger/CustomerFixedLedger.
/// </summary>
public static class PaymentLedger
{
    public sealed class PaymentValidationError(string message) : Exception(message);

    public static async Task<Payment> Record(AppDbContext db, int invoiceId, long amountPaise, string method, string recordedBy, string? date = null, string? note = null)
    {
        if (amountPaise <= 0) throw new PaymentValidationError("Payment amount must be greater than zero");

        var invoice = await db.Invoices.FindAsync(invoiceId);
        if (invoice is null) throw new PaymentValidationError("Invoice not found");
        if (amountPaise > invoice.BalancePaise) throw new PaymentValidationError("Payment exceeds the pending balance");

        var payment = new Payment
        {
            InvoiceId = invoiceId,
            Date = date ?? DateOnly.FromDateTime(DateTime.UtcNow).ToString("yyyy-MM-dd"),
            AmountPaise = amountPaise,
            Method = method,
            Note = note,
            RecordedBy = recordedBy,
        };
        db.Payments.Add(payment);

        invoice.PaidPaise += amountPaise;
        invoice.BalancePaise -= amountPaise;
        invoice.Status = invoice.BalancePaise <= 0 ? "paid" : "partial";

        await db.SaveChangesAsync();

        if (invoice.SchemeFileId is int schemeFileId)
        {
            var schemeFile = await db.SchemeFiles.FindAsync(schemeFileId);
            if (schemeFile is not null && CaseStages.IndexOf(schemeFile.Status) < CaseStages.IndexOf(CaseStages.Payment))
                await CaseStatusLedger.TransitionTo(db, schemeFileId, CaseStages.Payment, recordedBy, $"Payment of {amountPaise / 100m:N2} recorded against {invoice.InvoiceNumber}");
        }

        return payment;
    }

    public static Task<List<Payment>> ListForInvoice(AppDbContext db, int invoiceId) =>
        db.Payments.Where(p => p.InvoiceId == invoiceId).OrderBy(p => p.Id).ToListAsync();
}
