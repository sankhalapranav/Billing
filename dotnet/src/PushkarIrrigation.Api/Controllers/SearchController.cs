using Microsoft.AspNetCore.Mvc;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>The customer's own full-architecture spec's global search
/// (farmer/mobile/application/gat/shivar/quotation/order/delivery-
/// challan/invoice/batch/CML/serial). Logic lives in GlobalSearchLedger
/// (PushkarIrrigation.Data), shared with Search.razor's own MAUI,
/// direct-DB version.</summary>
[ApiController]
[Route("api")]
public class SearchController(AppDbContext db) : ControllerBase
{
    [HttpGet("search")]
    public async Task<SearchResultsOut> Search(string? q)
    {
        var r = await GlobalSearchLedger.Search(db, q ?? "");

        return new SearchResultsOut(
            r.Farmers.Select(f => new FarmerOut(f.Id, f.Name, f.Mobile, f.AltMobile, f.AadhaarNumber, f.FarmerIdentityNumber, f.Category, f.Address, f.DistrictId, f.TalukaId, f.VillageId)).ToList(),
            r.Lands.Select(l => new LandSummaryOut(l.Id, l.Shivar, l.SurveyGatNo)).ToList(),
            r.SchemeFiles.Select(f => new SchemeFileSummaryOut(f.Id, f.FileNumber, f.SchemeId, f.Status, f.FinancialYear)).ToList(),
            r.Quotations.Select(x => new QuotationSummaryOut(x.Id, x.QuotationNumber, x.Status, x.GrandTotalPaise, x.VersionNumber, x.IsLocked)).ToList(),
            r.Orders.Select(o => new OrderSummaryOut(o.Id, o.OrderNumber, o.Status, o.GrandTotalPaise)).ToList(),
            r.DeliveryChallans.Select(c => new DeliveryChallanSummaryOut(c.Id, c.ChallanNumber, c.Date)).ToList(),
            r.Invoices.Select(i => new InvoiceSummaryOut(i.Id, i.InvoiceNumber, i.Status, i.TotalPaise, i.PaidPaise, i.BalancePaise)).ToList(),
            r.Batches,
            r.CmlCompanies.Select(c => new ManufacturingCompanyOut(
                c.Id, c.Name, c.TechnicalRepresentativeName, c.LayoutPreparedBy, c.Mobile,
                c.CmlPipe, c.CmlSubMainLine, c.CmlLateral, c.CmlFilter, c.CmlSandFilter, c.Gstin, c.Address,
                c.IsDripCompany, c.IsActive
            )).ToList(),
            r.Serials.Select(s => new ProductSerialOut(s.Id, s.ProductId, s.SerialNumber, s.EngineNumber, s.ChassisNumber, s.Status)).ToList()
        );
    }
}
