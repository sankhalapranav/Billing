using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/farmers.py's create/list/get/update plus
/// the document-upload pair (POST/GET .../documents) -- a real file on
/// disk plus a FarmerDocument row, same as Python's own UploadFile +
/// shutil.copyfileobj. doc_type/scheme_file_id are query parameters
/// here, matching Python's own contract exactly (only `file` itself is
/// part of the multipart body).</summary>
[ApiController]
[Route("api/farmers")]
public class FarmersController(AppDbContext db) : ControllerBase
{
    private static FarmerOut ToDto(Farmer f) => new(
        f.Id, f.Name, f.Mobile, f.AltMobile, f.AadhaarNumber, f.FarmerIdentityNumber,
        f.Category, f.Address, f.DistrictId, f.TalukaId, f.VillageId
    );

    [HttpGet]
    public async Task<List<FarmerOut>> List(string? search)
    {
        var query = db.Farmers.AsQueryable();
        if (!string.IsNullOrWhiteSpace(search))
            query = query.Where(f => f.Name.Contains(search) || (f.Mobile != null && f.Mobile.Contains(search)));
        return await query.OrderBy(f => f.Name).Select(f => ToDto(f)).ToListAsync();
    }

    [HttpGet("{id:int}")]
    public async Task<ActionResult<FarmerOut>> Get(int id)
    {
        var farmer = await db.Farmers.FindAsync(id);
        return farmer is null ? NotFound("Farmer not found") : ToDto(farmer);
    }

    /// <summary>The "Farmer 360 profile" (spec section -- see
    /// FarmerProfileLedger's own doc comment). One aggregated read of
    /// everything this farmer has across the whole app.</summary>
    [HttpGet("{id:int}/profile")]
    public async Task<ActionResult<FarmerProfileOut>> Profile(int id)
    {
        var profile = await FarmerProfileLedger.GetProfile(db, id);
        if (profile is null) return NotFound("Farmer not found");

        return new FarmerProfileOut(
            ToDto(profile.Farmer),
            profile.Lands.Select(l => new LandSummaryOut(l.Id, l.Shivar, l.SurveyGatNo)).ToList(),
            profile.Projects.Select(p => new ProjectSummaryOut(p.Id, p.Name, p.Status, p.FinancialYear)).ToList(),
            profile.SchemeFiles.Select(f => new SchemeFileSummaryOut(f.Id, f.FileNumber, f.SchemeId, f.Status, f.FinancialYear)).ToList(),
            profile.Quotations.Select(q => new QuotationSummaryOut(q.Id, q.QuotationNumber, q.Status, q.GrandTotalPaise, q.VersionNumber, q.IsLocked)).ToList(),
            profile.Orders.Select(o => new OrderSummaryOut(o.Id, o.OrderNumber, o.Status, o.GrandTotalPaise)).ToList(),
            profile.Deliveries.Select(c => new DeliveryChallanSummaryOut(c.Id, c.ChallanNumber, c.Date)).ToList(),
            profile.Documents.Select(d => new FarmerDocumentSummaryOut(d.Id, d.DocType, d.Status, d.SchemeFileId)).ToList(),
            profile.Invoices.Select(i => new InvoiceSummaryOut(i.Id, i.InvoiceNumber, i.Status, i.TotalPaise, i.PaidPaise, i.BalancePaise)).ToList(),
            profile.Payments.Select(p => new PaymentSummaryOut(p.Id, p.InvoiceId, p.AmountPaise, p.Method, p.Date)).ToList(),
            profile.SubsidyInstallments.Select(s => new SubsidyInstallmentSummaryOut(s.Id, s.SchemeFileId, s.InstallmentNumber, s.Label, s.Status, s.AmountPaise, s.ReceivedDate)).ToList(),
            profile.Timeline.Select(t => new FarmerTimelineEntryOut(t.SchemeFileId, t.SchemeFileNumber, t.Status, t.Note, t.UserName, t.AtUtc)).ToList()
        );
    }

    [HttpPost]
    public async Task<FarmerOut> Create(FarmerIn payload)
    {
        var farmer = new Farmer
        {
            Name = payload.Name,
            Mobile = payload.Mobile,
            AltMobile = payload.AltMobile,
            AadhaarNumber = payload.AadhaarNumber,
            FarmerIdentityNumber = payload.FarmerIdentityNumber,
            Category = payload.Category,
            Address = payload.Address,
            DistrictId = payload.DistrictId,
            TalukaId = payload.TalukaId,
            VillageId = payload.VillageId,
        };
        db.Farmers.Add(farmer);
        await db.SaveChangesAsync();
        return ToDto(farmer);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<FarmerOut>> Update(int id, FarmerIn payload, string userName = "api")
    {
        var farmer = await db.Farmers.FindAsync(id);
        if (farmer is null) return NotFound("Farmer not found");

        void Log(string field, string? oldValue, string? newValue) =>
            AuditLogger.RecordIfChanged(db, userName, "Farmer", farmer.Id, farmer.Name, field, oldValue, newValue);
        Log("Name", farmer.Name, payload.Name);
        Log("Mobile", farmer.Mobile, payload.Mobile);
        Log("Category", farmer.Category, payload.Category);
        Log("Address", farmer.Address, payload.Address);

        farmer.Name = payload.Name;
        farmer.Mobile = payload.Mobile;
        farmer.AltMobile = payload.AltMobile;
        farmer.AadhaarNumber = payload.AadhaarNumber;
        farmer.FarmerIdentityNumber = payload.FarmerIdentityNumber;
        farmer.Category = payload.Category;
        farmer.Address = payload.Address;
        farmer.DistrictId = payload.DistrictId;
        farmer.TalukaId = payload.TalukaId;
        farmer.VillageId = payload.VillageId;
        await db.SaveChangesAsync();
        return ToDto(farmer);
    }

    [HttpPost("{id:int}/documents")]
    public async Task<ActionResult<FarmerDocumentOut>> UploadDocument(
        int id, [FromQuery] string docType, IFormFile file, [FromQuery] int? schemeFileId)
    {
        var farmer = await db.Farmers.FindAsync(id);
        if (farmer is null) return NotFound("Farmer not found");

        var dest = Path.Combine(UploadPaths.EnsureDirectory(), $"farmer_{id}_{docType}_{file.FileName}");
        await using (var stream = System.IO.File.Create(dest))
            await file.CopyToAsync(stream);

        var doc = new FarmerDocument { FarmerId = id, SchemeFileId = schemeFileId, DocType = docType, FilePath = dest, Status = "uploaded" };
        db.FarmerDocuments.Add(doc);
        await db.SaveChangesAsync();
        return new FarmerDocumentOut(doc.Id, doc.DocType, doc.FilePath, doc.Status, doc.SchemeFileId);
    }

    [HttpGet("{id:int}/documents")]
    public async Task<List<FarmerDocumentOut>> ListDocuments(int id, int? schemeFileId)
    {
        var query = db.FarmerDocuments.Where(d => d.FarmerId == id);
        if (schemeFileId is not null) query = query.Where(d => d.SchemeFileId == schemeFileId);
        var docs = await query.ToListAsync();
        return docs.Select(d => new FarmerDocumentOut(d.Id, d.DocType, d.FilePath, d.Status, d.SchemeFileId)).ToList();
    }
}
