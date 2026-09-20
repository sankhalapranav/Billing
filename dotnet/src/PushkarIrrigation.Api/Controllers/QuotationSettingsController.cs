using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using QuotationSettingsEntity = PushkarIrrigation.Domain.Entities.QuotationSettings;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/quotation_settings.py.</summary>
[ApiController]
[Route("api/quotation-settings")]
public class QuotationSettingsController(AppDbContext db) : ControllerBase
{
    private async Task<QuotationSettingsEntity> GetOrInitAsync()
    {
        var settings = await db.QuotationSettings.FirstOrDefaultAsync();
        if (settings is null)
        {
            settings = new QuotationSettingsEntity();
            db.QuotationSettings.Add(settings);
            await db.SaveChangesAsync();
        }
        return settings;
    }

    private static QuotationSettingsOut ToDto(QuotationSettingsEntity s) => new(
        s.Id, s.TermsText, s.DefaultCropId, s.DefaultSpacingLabel, s.DefaultIrrigationSetType,
        s.DefaultCgstPct, s.DefaultSgstPct, s.DefaultFileExpensePaise
    );

    [HttpGet]
    public async Task<QuotationSettingsOut> Get() => ToDto(await GetOrInitAsync());

    [HttpPut]
    public async Task<QuotationSettingsOut> Update(QuotationSettingsIn payload)
    {
        var settings = await GetOrInitAsync();
        if (payload.TermsText is not null) settings.TermsText = payload.TermsText;
        if (payload.DefaultCropId is not null) settings.DefaultCropId = payload.DefaultCropId;
        if (payload.DefaultSpacingLabel is not null) settings.DefaultSpacingLabel = payload.DefaultSpacingLabel;
        if (payload.DefaultIrrigationSetType is not null) settings.DefaultIrrigationSetType = payload.DefaultIrrigationSetType;
        if (payload.DefaultCgstPct is not null) settings.DefaultCgstPct = payload.DefaultCgstPct.Value;
        if (payload.DefaultSgstPct is not null) settings.DefaultSgstPct = payload.DefaultSgstPct.Value;
        if (payload.DefaultFileExpensePaise is not null) settings.DefaultFileExpensePaise = payload.DefaultFileExpensePaise.Value;
        await db.SaveChangesAsync();
        return ToDto(settings);
    }
}
