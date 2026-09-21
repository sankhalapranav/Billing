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
