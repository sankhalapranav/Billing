using Microsoft.AspNetCore.Mvc;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>The "Subsidy: Track subsidy receipt. POCRA: 80% in one
/// payment; MahaDBT: 25% + 55%." step of the 15-stage farmer-case
/// workflow (see PORT_STATUS.md's Wave 89 section). Generate/list/
/// record-receipt logic lives in SubsidyInstallmentLedger
/// (PushkarIrrigation.Data), shared with SchemeFiles.razor's own MAUI,
/// direct-DB version.</summary>
[ApiController]
[Route("api")]
public class SubsidyInstallmentsController(AppDbContext db) : ControllerBase
{
    private static SubsidyInstallmentOut ToDto(SubsidyInstallment i) => new(
        i.Id, i.SchemeFileId, i.InstallmentNumber, i.Label, i.Percentage, i.AmountPaise, i.ReceivedDate, i.Status, i.Note
    );

    [HttpGet("scheme-files/{schemeFileId:int}/subsidy-installments")]
    public async Task<List<SubsidyInstallmentOut>> List(int schemeFileId)
    {
        var installments = await SubsidyInstallmentLedger.ListForSchemeFile(db, schemeFileId);
        return installments.Select(ToDto).ToList();
    }

    [HttpPost("scheme-files/{schemeFileId:int}/subsidy-installments/generate")]
    public async Task<ActionResult<List<SubsidyInstallmentOut>>> Generate(int schemeFileId)
    {
        try
        {
            var installments = await SubsidyInstallmentLedger.GenerateSchedule(db, schemeFileId);
            return installments.Select(ToDto).ToList();
        }
        catch (SubsidyInstallmentLedger.SubsidyInstallmentValidationError e)
        {
            return NotFound(e.Message);
        }
    }

    [HttpPost("subsidy-installments/{id:int}/receipt")]
    public async Task<ActionResult<SubsidyInstallmentOut>> RecordReceipt(int id, SubsidyReceiptIn payload, string? userName = "api")
    {
        try
        {
            var installment = await SubsidyInstallmentLedger.RecordReceipt(db, id, payload.AmountPaise, payload.ReceivedDate, userName ?? "api", payload.Note);
            return ToDto(installment);
        }
        catch (SubsidyInstallmentLedger.SubsidyInstallmentValidationError e)
        {
            return e.Message == "Subsidy instalment not found" ? NotFound(e.Message) : BadRequest(e.Message);
        }
    }
}
