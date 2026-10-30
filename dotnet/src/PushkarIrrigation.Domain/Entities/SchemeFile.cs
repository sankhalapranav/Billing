using PushkarIrrigation.Domain.Workflow;

namespace PushkarIrrigation.Domain.Entities;

/// <summary>Port of Python's Scheme (app/models/schemes.py).</summary>
public class Scheme : EntityBase
{
    public string Code { get; set; } = "";
    public string NameEn { get; set; } = "";
    public string NameMr { get; set; } = "";
    public string? DescriptionEn { get; set; }
    public string? DescriptionMr { get; set; }
    public string? AuthorityNote { get; set; }
    public string? ReferenceUrl { get; set; }
    public bool IsBuilt { get; set; }
    public bool IsActive { get; set; } = true;
}

/// <summary>Port of Python's SchemeSubsidyRate (app/models/schemes.py).</summary>
public class SchemeSubsidyRate : EntityBase
{
    public int SchemeId { get; set; }
    public string RevisionLabel { get; set; } = "";
    public double ScStPct { get; set; } = 90.0;
    public double SmallFarmerPct { get; set; } = 80.0;
    public double OtherPct { get; set; } = 75.0;
    public double SmallFarmerThresholdHa { get; set; } = 2.0;
    public bool IsActive { get; set; } = true;
    public string? EffectiveFrom { get; set; }
}

/// <summary>Port of Python's SchemeSettings (app/models/schemes.py).</summary>
public class SchemeSettings : EntityBase
{
    public int SchemeId { get; set; }
    public string? HsnNo { get; set; }
    public string FinancialYear { get; set; } = "";
    public string? JurisdictionTown { get; set; }
    public double CgstPct { get; set; } = 2.5;
    public double SgstPct { get; set; } = 2.5;
}

/// <summary>
/// Port of Python's LandParcel (app/models/farmers.py). District/Taluka/
/// VillageId are plain nullable ints, same convention Farmer.cs already
/// uses -- see that file's own doc comment.
/// </summary>
public class LandParcel : EntityBase
{
    public int FarmerId { get; set; }
    public int? DistrictId { get; set; }
    public int? TalukaId { get; set; }
    public int? VillageId { get; set; }

    // The customer's own spec (section 4) distinguishes a land's Shivar
    // from its Village -- a farmer's residence village and a land's
    // Shivar are conceptually different even when the name matches
    // (e.g. Village: Shahapur, Shivar: Shahapur). Plain string, same
    // "not yet a location-master FK" convention VillageId itself used
    // before the LGD import existed -- there's no Shivar master to link
    // against.
    public string? Shivar { get; set; }

    public string? SurveyGatNo { get; set; }
    public string? Subdivision { get; set; }
    public double? Area712Ha { get; set; }
    public double? AreaMapHa { get; set; }
    public bool JointHolding { get; set; }
    public string? SevenTwelvePdfPath { get; set; }

    public List<LandParcelCorner> Corners { get; set; } = new();
}

/// <summary>
/// Port of Python's LandParcelCorner (app/models/farmers.py) -- the
/// field boundary is an ordered list of named lat/lng vertices, not a
/// JSON blob or WKT string. The Leaflet map UI that lets a user place
/// these by tapping/drawing on a map is a separate, still-deferred
/// feature (see PORT_STATUS.md) -- this is just the data shape.
/// </summary>
public class LandParcelCorner : EntityBase
{
    public int LandParcelId { get; set; }
    public string Corner { get; set; } = "";
    public double Latitude { get; set; }
    public double Longitude { get; set; }
    public int Sequence { get; set; }
}

/// <summary>
/// Genuinely new -- the customer's own full-architecture spec's Project
/// layer, sitting between a farmer's LandParcel and its Scheme/
/// Application (SchemeFile): "Farmer -> Land/Shivar -> Project ->
/// Scheme/Application". One land can carry several Projects opened at
/// different times (e.g. a drip project one year, an equipment project
/// the next), and one Project can in turn carry more than one
/// Scheme/Application (SchemeFile.ProjectId) -- the cardinality a flat
/// Farmer-> SchemeFile link could never express. Quotation.ProjectId
/// lets a quotation attach to a project before any SchemeFile/
/// application exists yet (a project can be opened, quoted, and even
/// invoiced as a plain cash sale with no subsidy application at all).
/// </summary>
public class Project : EntityBase
{
    public int FarmerId { get; set; }
    public int LandParcelId { get; set; }
    public string Name { get; set; } = "";
    public int? CropId { get; set; }
    public string FinancialYear { get; set; } = "";
    public string Status { get; set; } = "active"; // active / closed / cancelled
    public string? Note { get; set; }
}

/// <summary>
/// Port of Python's SchemeFile (app/models/scheme_files.py) -- the
/// widest table in the app, tying a farmer's application to a scheme,
/// crop, land parcel, and (once billed) a manufacturing company. Status
/// is the customer's own 15-stage case workflow (see
/// PushkarIrrigation.Domain.Workflow.CaseStages), genuinely new and not
/// a Python port -- replaces the old 5-bucket dashboard-only list
/// (STATUS_STAGES in Python's schemes.py). Still a plain string with no
/// enforced transition guard (CaseStatusLedger.TransitionTo validates
/// the target is a known stage and records history, but doesn't forbid
/// skipping or moving backward), same "carried over as-is, not
/// tightened" philosophy the old comment here already had.
///
/// BOQ/Design (the drip layout engine hanging off a SchemeFile) are
/// deliberately NOT ported here -- explicitly out of scope for this
/// pass, same "needs its own vertical slice" reasoning as everywhere
/// else deferred work is flagged in PORT_STATUS.md.
///
/// PresanctionRecordedByUserId has no FK/User entity yet -- this .NET
/// port hasn't ported multi-user auth (Users/roles), so it's a plain
/// nullable int for now, same convention as Farmer's location FKs
/// before the location master existed.
/// </summary>
public class SchemeFile : EntityBase
{
    public int FarmerId { get; set; }
    public int? LandParcelId { get; set; }

    // Nullable, not required -- a SchemeFile predating this wave (or one
    // created without ever routing through the Project entity) still
    // works exactly as before; only new UI flows are expected to set it
    // going forward. See Project.cs's own doc comment.
    public int? ProjectId { get; set; }

    public int SchemeId { get; set; }
    public string FileNumber { get; set; } = "";
    public string FinancialYear { get; set; } = "";
    public string Status { get; set; } = CaseStages.QuotationPrepared;

    // Genuinely new -- Wave Q replaces the old hard-delete (Delete
    // button on SchemeFiles.razor, no confirmation, no reason, no audit
    // trail -- it cascade-deleted the entire CaseStatusHistory timeline,
    // every recorded SubsidyInstallment and DeliveryChallan for the
    // case) with this instead: an orthogonal flag next to Status, not a
    // 16th CaseStages value, so CaseStages.IndexOf/Ordered/LabelsEn (and
    // every call site that assumes Status is always one of the 15 known
    // workflow stages) is untouched -- a case can be cancelled from any
    // stage without redefining the stage vocabulary, and every child
    // record (timeline, subsidy, deliveries, documents) stays exactly
    // as it was for the record.
    public bool IsCancelled { get; set; } = false;
    public string? CancelledReason { get; set; }
    public string? CancelledAt { get; set; }
    public string? CancelledBy { get; set; }
    public int? CropId { get; set; }
    public double? IrrigationAreaHa { get; set; }
    public double? RowSpacingM { get; set; }
    public double? PlantSpacingM { get; set; }

    // Genuinely new -- the plot's own rectangle dimensions (north-south
    // length, east-west width), needed to draw a real-to-scale layout
    // sketch (FieldLayoutDocument.cs's "संकल्प आराखडा") the way the
    // reference AgriFlow app auto-generates one from row/plant spacing.
    // Nullable/optional like every other design field on this entity --
    // a SchemeFile that never sets these just can't produce that one
    // document yet, nothing else is affected. Deliberately NOT a full
    // field-boundary polygon (LandParcel.Corners already carries real
    // GPS corners for the land itself, a separate and older concept) --
    // this is only the simple rectangle the printed sketch needs, same
    // "rectangle, not a geometry engine" scope DesignEngine.cs's own doc
    // comment already explains for the area/spacing arithmetic this
    // reuses.
    public double? PlotLengthM { get; set; }
    public double? PlotWidthM { get; set; }
    public string? IrrigationSetType { get; set; }
    public string? IrrigationSource { get; set; }
    public string? PowerSource { get; set; }
    public string? SoilType { get; set; }
    public double? PumpCapacityHp { get; set; }
    public int? ManufacturingCompanyId { get; set; }
    public string? ApplicationDate { get; set; }
    public string? PresanctionNumber { get; set; }
    public string? PresanctionDate { get; set; }
    public int? PresanctionRecordedByUserId { get; set; }
    public string? BillNumber { get; set; }
    public string? BillDate { get; set; }
    public string? CompletionDate { get; set; }
    public string? Witness1Name { get; set; }
    public string? Witness1Village { get; set; }
    public string? Witness2Name { get; set; }
    public string? Witness2Village { get; set; }
    public int? SubsidyRateId { get; set; }
    public string? LastSavedAt { get; set; }

    // "Portal: Upload all required documents and track verification" and
    // "Agriculture Officer Verification" (CaseStages.PortalUpload /
    // OfficerVerification) -- genuinely new, no Python precedent. Plain
    // fields rather than their own entity: unlike Delivery
    // Challans/Payments/Subsidy Instalments, a case realistically has
    // exactly one portal submission and one verification outcome, not a
    // repeatable list. See PortalVerificationLedger.cs's own doc comment.
    public string? PortalApplicationNumber { get; set; }
    public string? PortalUploadDate { get; set; }
    public string? OfficerName { get; set; }
    public string? OfficerVerificationDate { get; set; }
    public string? VerificationStatus { get; set; } // pending / verified / rejected
    public string? VerificationRemarks { get; set; }

    public List<JointHolder> JointHolders { get; set; } = new();
}

/// <summary>Port of Python's JointHolder (app/models/scheme_files.py).</summary>
public class JointHolder : EntityBase
{
    public int SchemeFileId { get; set; }
    public string Name { get; set; } = "";
    public string? ShareNote { get; set; }
}

/// <summary>One append-only row per status change on a SchemeFile's own
/// case workflow (PushkarIrrigation.Domain.Workflow.CaseStages) --
/// genuinely new, no Python precedent. Written only by
/// CaseStatusLedger.TransitionTo, never edited/deleted, so a farmer's
/// case timeline is the real history of what happened, not a
/// reconstruction. Same "flat row, not event-sourcing" convention
/// AuditLog.cs already established.</summary>
public class CaseStatusHistory : EntityBase
{
    public int SchemeFileId { get; set; }
    public string Status { get; set; } = "";
    public string? Note { get; set; }
    public string UserName { get; set; } = "";
    public DateTime AtUtc { get; set; } = DateTime.UtcNow;
}
