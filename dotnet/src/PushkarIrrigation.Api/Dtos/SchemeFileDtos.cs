namespace PushkarIrrigation.Api.Dtos;

public record SchemeOut(int Id, string Code, string NameEn, string NameMr, bool IsBuilt, bool IsActive);

/// <summary>
/// Port of Python's SchemeFileIn (backend/app/schemas.py) -- only
/// FarmerId and SchemeId are required, matching the Python router's own
/// minimum viable create. Status/FileNumber/FinancialYear are server-
/// assigned, not accepted from the client, same as there.
/// </summary>
public record SchemeFileIn(
    int FarmerId,
    int SchemeId,
    int? LandParcelId = null,
    int? ProjectId = null,
    int? CropId = null,
    double? IrrigationAreaHa = null,
    double? RowSpacingM = null,
    double? PlantSpacingM = null,
    string? IrrigationSetType = null,
    string? IrrigationSource = null,
    string? PowerSource = null,
    string? SoilType = null,
    double? PumpCapacityHp = null,
    int? ManufacturingCompanyId = null,
    string? ApplicationDate = null,
    double? PlotLengthM = null,
    double? PlotWidthM = null
);

public record SchemeFileOut(
    int Id,
    int FarmerId,
    int? LandParcelId,
    int? ProjectId,
    int SchemeId,
    string FileNumber,
    string FinancialYear,
    string Status,
    int? CropId,
    double? IrrigationAreaHa,
    double? RowSpacingM,
    double? PlantSpacingM,
    string? IrrigationSetType,
    string? IrrigationSource,
    string? PowerSource,
    string? SoilType,
    double? PumpCapacityHp,
    int? ManufacturingCompanyId,
    string? ApplicationDate,
    string? PresanctionNumber,
    string? PresanctionDate,
    // Transient, computed on every read -- never persisted, same as
    // Python's SchemeFileOut._compute_presanction_window() model
    // validator. Both null until a presanction is actually recorded.
    string? PresanctionValidUntil,
    int? PresanctionDaysRemaining,
    string? BillNumber,
    string? BillDate,
    string? CompletionDate,
    string? PortalApplicationNumber,
    string? PortalUploadDate,
    string? OfficerName,
    string? OfficerVerificationDate,
    string? VerificationStatus,
    string? VerificationRemarks,
    bool IsCancelled,
    string? CancelledReason,
    string? CancelledAt,
    string? CancelledBy,
    double? PlotLengthM,
    double? PlotWidthM
);

public record CancelReasonIn(string Reason);

public record CaseStatusIn(string Status, string? Note);

public record CaseStatusHistoryOut(int Id, string Status, string? Note, string UserName, DateTime AtUtc);

public record DocumentChecklistOut(List<string> Missing, bool IsComplete);

public record PortalUploadIn(string ApplicationNumber, string UploadDate);

public record OfficerVerificationIn(string OfficerName, string VerificationDate, string Status, string? Remarks);

public record CaseSummaryOut(long TotalPaidPaise, long TotalSubsidyReceivedPaise, bool DocumentsComplete, bool SubsidyFullyReceived, bool AllInvoicesPaid, List<string> Blockers);
