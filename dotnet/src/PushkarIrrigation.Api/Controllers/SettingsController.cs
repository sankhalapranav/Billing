using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of the Python backend's app/routers/settings.py -- same
/// singleton GET/PUT pattern, minus fy_start_month as an editable field
/// (see SettingsDtos.cs's own comment: never made settable, on purpose,
/// in the Python app either in practice -- fixed here rather than
/// carried over as a dead field).</summary>
[ApiController]
[Route("api/settings")]
public class SettingsController(AppDbContext db) : ControllerBase
{
    private async Task<Settings> GetOrInitAsync()
    {
        var settings = await db.Settings.FirstOrDefaultAsync();
        if (settings is null)
        {
            settings = new Settings();
            db.Settings.Add(settings);
            await db.SaveChangesAsync();
        }
        return settings;
    }

    private static SettingsOut ToDto(Settings s) => new(
        s.Id, s.ShopName, s.Mobile, s.Address, s.Gstin, s.LogoPath,
        s.DefaultCgstPct, s.DefaultSgstPct, s.FyStartMonth, s.InvoicePrefix, s.UiLanguage, s.State, s.UiDarkMode,
        s.BankName, s.BankAccountNo, s.BankIfscCode
    );

    [HttpGet]
    public async Task<SettingsOut> Get() => ToDto(await GetOrInitAsync());

    [HttpPut]
    public async Task<SettingsOut> Update(SettingsIn payload)
    {
        var settings = await GetOrInitAsync();
        if (payload.ShopName is not null) settings.ShopName = payload.ShopName;
        if (payload.Mobile is not null) settings.Mobile = payload.Mobile;
        if (payload.Address is not null) settings.Address = payload.Address;
        if (payload.Gstin is not null) settings.Gstin = payload.Gstin;
        if (payload.DefaultCgstPct is not null) settings.DefaultCgstPct = payload.DefaultCgstPct.Value;
        if (payload.DefaultSgstPct is not null) settings.DefaultSgstPct = payload.DefaultSgstPct.Value;
        if (payload.InvoicePrefix is not null) settings.InvoicePrefix = payload.InvoicePrefix;
        if (payload.UiLanguage is not null) settings.UiLanguage = payload.UiLanguage;
        if (payload.State is not null) settings.State = payload.State;
        if (payload.UiDarkMode is not null) settings.UiDarkMode = payload.UiDarkMode.Value;
        if (payload.BankName is not null) settings.BankName = payload.BankName;
        if (payload.BankAccountNo is not null) settings.BankAccountNo = payload.BankAccountNo;
        if (payload.BankIfscCode is not null) settings.BankIfscCode = payload.BankIfscCode;
        await db.SaveChangesAsync();
        return ToDto(settings);
    }

    /// <summary>Shop-logo upload -- same multipart pattern as
    /// FarmersController.UploadDocument, reusing UploadPaths so the file
    /// lands next to every other uploaded document rather than a new
    /// directory. Not part of Update/SettingsIn above since a file isn't
    /// a JSON field; the saved LogoPath is picked up by SettingsOut and,
    /// from there, the Quotation/TaxInvoice/DeliveryChallan PDF headers.</summary>
    [HttpPost("logo")]
    public async Task<SettingsLogoOut> UploadLogo(IFormFile file)
    {
        var settings = await GetOrInitAsync();

        var dest = Path.Combine(UploadPaths.EnsureDirectory(), $"shop_logo_{settings.Id}{Path.GetExtension(file.FileName)}");
        await using (var stream = System.IO.File.Create(dest))
            await file.CopyToAsync(stream);

        settings.LogoPath = dest;
        await db.SaveChangesAsync();
        return new SettingsLogoOut(dest);
    }
}
