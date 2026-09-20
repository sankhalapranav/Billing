using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of the schemes-listing slice of app/routers/schemes.py
/// -- just enough for a client to populate a scheme picker.</summary>
[ApiController]
[Route("api/schemes")]
public class SchemesController(AppDbContext db) : ControllerBase
{
    [HttpGet]
    public async Task<List<SchemeOut>> List() =>
        await db.Schemes.Where(s => s.IsActive).OrderBy(s => s.NameEn)
            .Select(s => new SchemeOut(s.Id, s.Code, s.NameEn, s.NameMr, s.IsBuilt, s.IsActive))
            .ToListAsync();
}

/// <summary>
/// Port of app/routers/scheme_files.py -- create/list/get and the
/// presanction endpoint, the first vertical slice needed to unblock
/// Sales Register/Stock Book/the Farmer Filing wizard's own downstream
/// reads. BOQ/Design (the drip layout engine hanging off a SchemeFile)
/// are explicitly out of scope here -- see SchemeFile.cs's own doc
/// comment. The Python presanction endpoint's file upload
/// (multipart form + FarmerDocument row) isn't carried over either --
/// this only sets the presanction fields themselves, same status
/// transition, no document storage yet.
/// </summary>
[ApiController]
[Route("api/scheme-files")]
public class SchemeFilesController(AppDbContext db) : ControllerBase
{
    // Presanction is valid for exactly this many days from
    // PresanctionDate -- direct port of Python's
    // schemas.py::PRESANCTION_VALIDITY_DAYS.
    private const int PresanctionValidityDays = 30;

    private static SchemeFileOut ToDto(SchemeFile f)
    {
        string? validUntil = null;
        int? daysRemaining = null;
        if (DateOnly.TryParse(f.PresanctionDate, out var presanctionDate))
        {
            var until = presanctionDate.AddDays(PresanctionValidityDays);
            validUntil = until.ToString("yyyy-MM-dd");
            daysRemaining = until.DayNumber - DateOnly.FromDateTime(DateTime.UtcNow).DayNumber;
        }

        return new SchemeFileOut(
            f.Id, f.FarmerId, f.LandParcelId, f.SchemeId, f.FileNumber, f.FinancialYear, f.Status,
            f.CropId, f.IrrigationAreaHa, f.RowSpacingM, f.PlantSpacingM, f.IrrigationSetType,
            f.IrrigationSource, f.PowerSource, f.SoilType, f.PumpCapacityHp, f.ManufacturingCompanyId,
            f.ApplicationDate, f.PresanctionNumber, f.PresanctionDate, validUntil, daysRemaining,
            f.BillNumber, f.BillDate, f.CompletionDate
        );
    }

    [HttpGet]
    public async Task<List<SchemeFileOut>> List(int? schemeId, string? status, string? search)
    {
        var query = db.SchemeFiles.AsQueryable();
        if (schemeId is not null) query = query.Where(f => f.SchemeId == schemeId);
        if (!string.IsNullOrEmpty(status)) query = query.Where(f => f.Status == status);
        if (!string.IsNullOrEmpty(search))
        {
            query = query.Where(f =>
                f.FileNumber.Contains(search) ||
                db.Farmers.Any(farmer => farmer.Id == f.FarmerId &&
                    (farmer.Name.Contains(search) || (farmer.Mobile != null && farmer.Mobile.Contains(search)))));
        }
        var files = await query.OrderByDescending(f => f.Id).ToListAsync();
        return files.Select(ToDto).ToList();
    }

    [HttpGet("{id:int}")]
    public async Task<ActionResult<SchemeFileOut>> Get(int id)
    {
        var file = await db.SchemeFiles.FindAsync(id);
        return file is null ? NotFound("Scheme file not found") : ToDto(file);
    }

    [HttpPost]
    public async Task<ActionResult<SchemeFileOut>> Create(SchemeFileIn payload)
    {
        var farmer = await db.Farmers.FindAsync(payload.FarmerId);
        var scheme = await db.Schemes.FindAsync(payload.SchemeId);
        if (farmer is null || scheme is null) return NotFound("Farmer or scheme not found");

        // File numbering uses the plain calendar year, same as Python's
        // next_scheme_file_number -- a different, deliberate convention
        // from FinancialYear's April-cutoff label used for the
        // FinancialYear column itself just below (see FinancialYear.cs's
        // own doc comment on why this port corrects the Python
        // numbering-specific FY-label bug rather than carrying it
        // forward -- that correction applies to the FinancialYear
        // column, not to this calendar-year-keyed file number scheme,
        // which isn't the same bug).
        var year = DateTime.Now.Year;
        var prefix = $"{scheme.Code}/{year}/";
        var count = await db.SchemeFiles.CountAsync(f => f.FileNumber.StartsWith(prefix));
        var fileNumber = $"{prefix}{count + 1:D3}";

        var activeRate = await db.SchemeSubsidyRates
            .Where(r => r.SchemeId == scheme.Id && r.IsActive)
            .OrderByDescending(r => r.EffectiveFrom)
            .FirstOrDefaultAsync();

        var schemeFile = new SchemeFile
        {
            FarmerId = payload.FarmerId,
            SchemeId = payload.SchemeId,
            LandParcelId = payload.LandParcelId,
            CropId = payload.CropId,
            IrrigationAreaHa = payload.IrrigationAreaHa,
            RowSpacingM = payload.RowSpacingM,
            PlantSpacingM = payload.PlantSpacingM,
            IrrigationSetType = payload.IrrigationSetType,
            IrrigationSource = payload.IrrigationSource,
            PowerSource = payload.PowerSource,
            SoilType = payload.SoilType,
            PumpCapacityHp = payload.PumpCapacityHp,
            ManufacturingCompanyId = payload.ManufacturingCompanyId,
            ApplicationDate = payload.ApplicationDate,
            FileNumber = fileNumber,
            FinancialYear = FinancialYear.Current(),
            SubsidyRateId = activeRate?.Id,
            LastSavedAt = DateTime.UtcNow.ToString("O"),
        };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();
        return ToDto(schemeFile);
    }

    [HttpPost("{id:int}/presanction")]
    public async Task<ActionResult<SchemeFileOut>> RecordPresanction(int id, PresanctionIn payload)
    {
        var file = await db.SchemeFiles.FindAsync(id);
        if (file is null) return NotFound("Scheme file not found");

        file.PresanctionNumber = payload.PresanctionNumber;
        file.PresanctionDate = payload.PresanctionDate;
        file.Status = "presanction_received";
        file.LastSavedAt = DateTime.UtcNow.ToString("O");
        // No PresanctionRecordedByUserId stamp yet -- no User/auth
        // entity in this port (see SchemeFile.cs's own doc comment).
        await db.SaveChangesAsync();
        return ToDto(file);
    }
}
