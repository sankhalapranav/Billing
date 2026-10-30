using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;
using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of the schemes-listing, dashboard, and subsidy-rate
/// slice of app/routers/schemes.py -- enough for a client to populate a
/// scheme picker, show its dashboard, and manage subsidy rate
/// revisions. SchemeSettings' own GET/PUT live in
/// SchemeSettingsController.</summary>
[ApiController]
[Route("api/schemes")]
public class SchemesController(AppDbContext db) : ControllerBase
{
    // The customer's own 15-stage case workflow (CaseStages.cs) -- a
    // dashboard grouping, not an enforced state machine (see
    // SchemeFile.cs's own doc comment).
    private static readonly IReadOnlyList<string> StatusStages = CaseStages.Ordered;

    [HttpGet]
    public async Task<List<SchemeOut>> List() =>
        await db.Schemes.Where(s => s.IsActive).OrderBy(s => s.NameEn)
            .Select(s => new SchemeOut(s.Id, s.Code, s.NameEn, s.NameMr, s.IsBuilt, s.IsActive))
            .ToListAsync();

    [HttpGet("{schemeId:int}/dashboard")]
    public async Task<ActionResult<SchemeDashboardOut>> Dashboard(int schemeId)
    {
        var scheme = await db.Schemes.FindAsync(schemeId);
        if (scheme is null) return NotFound("Scheme not found");

        var files = await db.SchemeFiles.Where(f => f.SchemeId == schemeId).ToListAsync();

        var stageCounts = StatusStages.ToDictionary(s => s, _ => 0);
        foreach (var f in files)
            if (stageCounts.ContainsKey(f.Status)) stageCounts[f.Status]++;

        var totalArea = files.Sum(f => f.IrrigationAreaHa ?? 0);

        var landParcelIds = files.Where(f => f.LandParcelId is not null).Select(f => f.LandParcelId!.Value).Distinct().ToList();
        var parcels = await db.LandParcels.Where(p => landParcelIds.Contains(p.Id)).ToDictionaryAsync(p => p.Id, p => p);
        var villageIds = parcels.Values.Where(p => p.VillageId is not null).Select(p => p.VillageId!.Value).Distinct().ToList();
        var villageNames = await db.Villages.Where(v => villageIds.Contains(v.Id)).ToDictionaryAsync(v => v.Id, v => v.NameEn);

        var byVillage = new Dictionary<string, SchemeDashboardVillageRow>();
        foreach (var f in files)
        {
            var villageName = "-";
            if (f.LandParcelId is not null && parcels.TryGetValue(f.LandParcelId.Value, out var parcel) && parcel.VillageId is not null)
                villageName = villageNames.GetValueOrDefault(parcel.VillageId.Value, "-");

            var existing = byVillage.GetValueOrDefault(villageName, new SchemeDashboardVillageRow(villageName, 0, 0));
            byVillage[villageName] = existing with { Count = existing.Count + 1, AreaHa = existing.AreaHa + (f.IrrigationAreaHa ?? 0) };
        }

        var heldOnRegister = await HeldOnRegisterAsync();

        return new SchemeDashboardOut(files.Count, Math.Round(totalArea, 2), stageCounts, byVillage.Values.ToList(), heldOnRegister);
    }

    /// <summary>
    /// One row per manufacturer with any purchase activity this
    /// financial year, its current closing stock balance across all
    /// nine fixed BIS categories -- straight from PurchaseLedger, the
    /// same arithmetic the Purchase Register/Stock Book pages already
    /// use, just cross-linked onto the Scheme Dashboard the way the
    /// reference recording's own "Held on the Register" table does.
    /// </summary>
    private async Task<List<HeldOnRegisterRow>> HeldOnRegisterAsync()
    {
        var fy = FinancialYear.Current();
        var companies = await db.ManufacturingCompanies.OrderBy(c => c.Name).ToListAsync();
        var rows = new List<HeldOnRegisterRow>();

        foreach (var company in companies)
        {
            var hasActivity = await db.Purchases.AnyAsync(p => p.FinancialYear == fy && p.ManufacturingCompanyId == company.Id);
            if (!hasActivity) continue;

            var closing = PurchaseLedger.PurchaseRegister(db, company.Id, fy).ClosingBalances;
            rows.Add(new HeldOnRegisterRow(
                Make: company.Name,
                PvcPipe: closing.GetValueOrDefault("pvc_pipe", 0.0),
                Lateral: closing.GetValueOrDefault("lateral", 0.0),
                EmitterOnline: closing.GetValueOrDefault("emitter_online", 0.0),
                EmitterInline: closing.GetValueOrDefault("emitter_inline", 0.0),
                Filter: closing.GetValueOrDefault("filter", 0.0),
                Dripper: closing.GetValueOrDefault("dripper", 0.0),
                SprinklerPipePolyethylene: closing.GetValueOrDefault("sprinkler_pipe_1", 0.0),
                SprinklerPipeQcpp: closing.GetValueOrDefault("sprinkler_pipe_2", 0.0),
                RotatingNozzle: closing.GetValueOrDefault("rotating_nozzle", 0.0)
            ));
        }
        return rows;
    }

    private static SubsidyRateOut ToDto(SchemeSubsidyRate r) => new(
        r.Id, r.SchemeId, r.RevisionLabel, r.ScStPct, r.SmallFarmerPct, r.OtherPct,
        r.SmallFarmerThresholdHa, r.IsActive, r.EffectiveFrom ?? ""
    );

    [HttpGet("{schemeId:int}/subsidy-rates")]
    public async Task<List<SubsidyRateOut>> ListSubsidyRates(int schemeId) =>
        await db.SchemeSubsidyRates
            .Where(r => r.SchemeId == schemeId)
            .OrderByDescending(r => r.EffectiveFrom)
            .Select(r => ToDto(r))
            .ToListAsync();

    // Port of app/routers/schemes.py::add_subsidy_rate -- rates are
    // added, never edited, so an old file keeps the figures the
    // department was given under. Retires every existing rate for this
    // scheme before adding the new one as the sole active rate.
    [HttpPost("{schemeId:int}/subsidy-rates")]
    public async Task<ActionResult<SubsidyRateOut>> AddSubsidyRate(int schemeId, SubsidyRateIn payload)
    {
        if (!await db.Schemes.AnyAsync(s => s.Id == schemeId)) return NotFound("Scheme not found");

        await db.SchemeSubsidyRates
            .Where(r => r.SchemeId == schemeId)
            .ExecuteUpdateAsync(s => s.SetProperty(r => r.IsActive, false));

        var rate = new SchemeSubsidyRate
        {
            SchemeId = schemeId,
            RevisionLabel = payload.RevisionLabel,
            ScStPct = payload.ScStPct,
            SmallFarmerPct = payload.SmallFarmerPct,
            OtherPct = payload.OtherPct,
            SmallFarmerThresholdHa = payload.SmallFarmerThresholdHa,
            IsActive = true,
            EffectiveFrom = payload.EffectiveFrom,
        };
        db.SchemeSubsidyRates.Add(rate);
        await db.SaveChangesAsync();
        return ToDto(rate);
    }
}

/// <summary>
/// Port of app/routers/scheme_files.py -- create/list/get and the
/// presanction endpoint, the first vertical slice needed to unblock
/// Sales Register/Stock Book/the Farmer Filing wizard's own downstream
/// reads. BOQ/Design (the drip layout engine hanging off a SchemeFile)
/// are explicitly out of scope here -- see SchemeFile.cs's own doc
/// comment. The presanction endpoint's optional file upload now stores
/// a real FarmerDocument row (doc_type "presanction_letter"), matching
/// Python's own multipart contract exactly.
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
            f.Id, f.FarmerId, f.LandParcelId, f.ProjectId, f.SchemeId, f.FileNumber, f.FinancialYear, f.Status,
            f.CropId, f.IrrigationAreaHa, f.RowSpacingM, f.PlantSpacingM, f.IrrigationSetType,
            f.IrrigationSource, f.PowerSource, f.SoilType, f.PumpCapacityHp, f.ManufacturingCompanyId,
            f.ApplicationDate, f.PresanctionNumber, f.PresanctionDate, validUntil, daysRemaining,
            f.BillNumber, f.BillDate, f.CompletionDate,
            f.PortalApplicationNumber, f.PortalUploadDate, f.OfficerName, f.OfficerVerificationDate,
            f.VerificationStatus, f.VerificationRemarks,
            f.IsCancelled, f.CancelledReason, f.CancelledAt, f.CancelledBy,
            f.PlotLengthM, f.PlotWidthM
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
            ProjectId = payload.ProjectId,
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
            PlotLengthM = payload.PlotLengthM,
            PlotWidthM = payload.PlotWidthM,
            FileNumber = fileNumber,
            FinancialYear = FinancialYear.Current(),
            SubsidyRateId = activeRate?.Id,
            LastSavedAt = DateTime.UtcNow.ToString("O"),
        };
        db.SchemeFiles.Add(schemeFile);
        await db.SaveChangesAsync();
        return ToDto(schemeFile);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<SchemeFileOut>> Update(int id, SchemeFileIn payload)
    {
        var file = await db.SchemeFiles.FindAsync(id);
        if (file is null) return NotFound("Scheme file not found");

        file.FarmerId = payload.FarmerId;
        file.SchemeId = payload.SchemeId;
        file.LandParcelId = payload.LandParcelId;
        file.ProjectId = payload.ProjectId;
        file.CropId = payload.CropId;
        file.IrrigationAreaHa = payload.IrrigationAreaHa;
        file.RowSpacingM = payload.RowSpacingM;
        file.PlantSpacingM = payload.PlantSpacingM;
        file.IrrigationSetType = payload.IrrigationSetType;
        file.IrrigationSource = payload.IrrigationSource;
        file.PowerSource = payload.PowerSource;
        file.SoilType = payload.SoilType;
        file.PumpCapacityHp = payload.PumpCapacityHp;
        file.ManufacturingCompanyId = payload.ManufacturingCompanyId;
        file.PlotLengthM = payload.PlotLengthM;
        file.PlotWidthM = payload.PlotWidthM;
        file.ApplicationDate = payload.ApplicationDate;
        file.LastSavedAt = DateTime.UtcNow.ToString("O");
        await db.SaveChangesAsync();
        return ToDto(file);
    }

    /// <summary>Wave Q's audit-trail hardening -- replaces what used to
    /// be an unguarded hard DELETE (no confirmation, no reason, no
    /// audit trail, and it cascade-destroyed the entire CaseStatusHistory
    /// timeline plus every SubsidyInstallment/DeliveryChallan for the
    /// case) with a real Cancel action. See CaseCancellationLedger's own
    /// doc comment: nothing is ever removed, a mandatory reason is
    /// recorded to AuditLog, and the case can be reopened via Reverse
    /// below.</summary>
    [HttpPost("{id:int}/cancel")]
    public async Task<ActionResult<SchemeFileOut>> Cancel(int id, CancelReasonIn payload, string userName = "api")
    {
        try
        {
            var file = await CaseCancellationLedger.Cancel(db, id, payload.Reason, userName);
            return ToDto(file);
        }
        catch (CaseCancellationLedger.CaseCancellationError e)
        {
            return e.Message == "Scheme file not found" ? NotFound(e.Message) : Conflict(e.Message);
        }
    }

    [HttpPost("{id:int}/reverse-cancellation")]
    public async Task<ActionResult<SchemeFileOut>> ReverseCancellation(int id, CancelReasonIn payload, string userName = "api")
    {
        try
        {
            var file = await CaseCancellationLedger.Reverse(db, id, payload.Reason, userName);
            return ToDto(file);
        }
        catch (CaseCancellationLedger.CaseCancellationError e)
        {
            return e.Message == "Scheme file not found" ? NotFound(e.Message) : Conflict(e.Message);
        }
    }

    [HttpPost("{id:int}/presanction")]
    public async Task<ActionResult<SchemeFileOut>> RecordPresanction(
        int id, [FromForm] string presanctionNumber, [FromForm] string presanctionDate, IFormFile? file, string? userName = "api")
    {
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        if (schemeFile is null) return NotFound("Scheme file not found");

        schemeFile.PresanctionNumber = presanctionNumber;
        schemeFile.PresanctionDate = presanctionDate;
        // PresanctionRecordedByUserId still isn't stamped here -- this
        // controller (like every other one besides AuthController) has
        // no [Authorize]/current-user guard yet, a deliberate, still-
        // current scope decision, not a missing User entity (that part
        // shipped in an earlier wave). See AuthController.cs's own doc
        // comment.

        if (file is not null)
        {
            var dest = Path.Combine(UploadPaths.EnsureDirectory(), $"scheme_file_{id}_presanction_letter_{file.FileName}");
            await using (var stream = System.IO.File.Create(dest))
                await file.CopyToAsync(stream);
            db.FarmerDocuments.Add(new FarmerDocument
            {
                FarmerId = schemeFile.FarmerId,
                SchemeFileId = id,
                DocType = "presanction_letter",
                FilePath = dest,
                Status = "uploaded",
            });
        }

        await db.SaveChangesAsync();
        await CaseStatusLedger.TransitionTo(db, id, CaseStages.PrSanction, userName ?? "api", "Presanction recorded");
        return ToDto(schemeFile);
    }

    /// <summary>Advances (or otherwise changes) a case's own workflow
    /// stage -- see CaseStatusLedger.cs's own doc comment for why this
    /// is the only place Status is ever set, recorded as a
    /// CaseStatusHistory row every time.</summary>
    [HttpPost("{id:int}/status")]
    public async Task<ActionResult<SchemeFileOut>> SetStatus(int id, CaseStatusIn payload, string? userName = "api")
    {
        try
        {
            await CaseStatusLedger.TransitionTo(db, id, payload.Status, userName ?? "api", payload.Note);
        }
        catch (CaseStatusLedger.CaseStatusValidationError e)
        {
            return e.Message == "Scheme file not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        return ToDto(schemeFile!);
    }

    /// <summary>The full timeline for one case, oldest first -- what a
    /// farmer profile's "current status + complete workflow timeline"
    /// reads directly.</summary>
    [HttpGet("{id:int}/timeline")]
    public async Task<ActionResult<List<CaseStatusHistoryOut>>> Timeline(int id)
    {
        if (!await db.SchemeFiles.AnyAsync(f => f.Id == id)) return NotFound("Scheme file not found");
        var history = await CaseStatusLedger.GetTimeline(db, id);
        return history.Select(h => new CaseStatusHistoryOut(h.Id, h.Status, h.Note, h.UserName, h.AtUtc)).ToList();
    }

    /// <summary>The "Documents: Upload Aadhaar, Farmer ID, 7/12, Bank
    /// Passbook and 2 Cheques" checklist -- see
    /// DocumentChecklistLedger.cs's own doc comment for the required set
    /// and the farmer-level-vs-case-scoped matching rule.</summary>
    [HttpGet("{id:int}/documents-checklist")]
    public async Task<ActionResult<DocumentChecklistOut>> DocumentsChecklist(int id)
    {
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        if (schemeFile is null) return NotFound("Scheme file not found");

        var missing = await DocumentChecklistLedger.MissingRequiredDocuments(db, schemeFile.FarmerId, id);
        return new DocumentChecklistOut(missing, missing.Count == 0);
    }

    [HttpPost("{id:int}/documents-checklist/complete")]
    public async Task<ActionResult<SchemeFileOut>> CompleteDocumentsChecklist(int id, string? userName = "api")
    {
        try
        {
            await DocumentChecklistLedger.MarkComplete(db, id, userName ?? "api");
        }
        catch (DocumentChecklistLedger.DocumentChecklistValidationError e)
        {
            return e.Message == "Scheme file not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        return ToDto(schemeFile!);
    }

    /// <summary>The "Portal Upload" step -- see
    /// PortalVerificationLedger.cs's own doc comment.</summary>
    [HttpPost("{id:int}/portal-upload")]
    public async Task<ActionResult<SchemeFileOut>> RecordPortalUpload(int id, PortalUploadIn payload, string? userName = "api")
    {
        try
        {
            await PortalVerificationLedger.RecordPortalUpload(db, id, payload.ApplicationNumber, payload.UploadDate, userName ?? "api");
        }
        catch (PortalVerificationLedger.PortalVerificationValidationError e)
        {
            return NotFound(e.Message);
        }
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        return ToDto(schemeFile!);
    }

    /// <summary>The "Agriculture Officer Verification" step -- see
    /// PortalVerificationLedger.cs's own doc comment.</summary>
    [HttpPost("{id:int}/officer-verification")]
    public async Task<ActionResult<SchemeFileOut>> RecordOfficerVerification(int id, OfficerVerificationIn payload, string? userName = "api")
    {
        try
        {
            await PortalVerificationLedger.RecordOfficerVerification(db, id, payload.OfficerName, payload.VerificationDate, payload.Status, userName ?? "api", payload.Remarks);
        }
        catch (PortalVerificationLedger.PortalVerificationValidationError e)
        {
            return e.Message == "Scheme file not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        return ToDto(schemeFile!);
    }

    /// <summary>The "Closure" step -- see CaseClosureLedger.cs's own
    /// doc comment for exactly what "subsidy/payment received and all
    /// documents complete" checks.</summary>
    [HttpGet("{id:int}/closure-summary")]
    public async Task<ActionResult<CaseSummaryOut>> ClosureSummary(int id)
    {
        try
        {
            var summary = await CaseClosureLedger.GetSummary(db, id);
            return new CaseSummaryOut(summary.TotalPaidPaise, summary.TotalSubsidyReceivedPaise, summary.DocumentsComplete, summary.SubsidyFullyReceived, summary.AllInvoicesPaid, summary.Blockers);
        }
        catch (CaseClosureLedger.CaseClosureValidationError e)
        {
            return NotFound(e.Message);
        }
    }

    [HttpPost("{id:int}/close")]
    public async Task<ActionResult<SchemeFileOut>> Close(int id, string? userName = "api")
    {
        try
        {
            await CaseClosureLedger.Close(db, id, userName ?? "api");
        }
        catch (CaseClosureLedger.CaseClosureValidationError e)
        {
            return e.Message == "Scheme file not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
        var schemeFile = await db.SchemeFiles.FindAsync(id);
        return ToDto(schemeFile!);
    }
}
