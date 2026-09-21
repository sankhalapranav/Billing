using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/crops.py's manufacturing-company
/// endpoints, including the referential delete guard -- see
/// Delete's own doc comment.</summary>
[ApiController]
[Route("api/manufacturing-companies")]
public class ManufacturingCompaniesController(AppDbContext db) : ControllerBase
{
    private static ManufacturingCompanyOut ToDto(ManufacturingCompany c) => new(
        c.Id, c.Name, c.TechnicalRepresentativeName, c.LayoutPreparedBy, c.Mobile,
        c.CmlPipe, c.CmlSubMainLine, c.CmlLateral, c.CmlFilter, c.CmlSandFilter, c.Gstin, c.Address,
        c.IsDripCompany, c.IsActive
    );

    [HttpGet]
    public async Task<List<ManufacturingCompanyOut>> List() =>
        await db.ManufacturingCompanies.OrderBy(c => c.Name).Select(c => ToDto(c)).ToListAsync();

    [HttpPost]
    public async Task<ActionResult<ManufacturingCompanyOut>> Create(ManufacturingCompanyIn payload)
    {
        try
        {
            await CompanyGovernanceLedger.EnsureDripCompanyCapNotExceeded(db, payload.IsDripCompany, payload.IsActive);
        }
        catch (CompanyGovernanceLedger.CompanyGovernanceError e)
        {
            return Conflict(e.Message);
        }

        var company = new ManufacturingCompany
        {
            Name = payload.Name,
            TechnicalRepresentativeName = payload.TechnicalRepresentativeName,
            LayoutPreparedBy = payload.LayoutPreparedBy,
            Mobile = payload.Mobile,
            CmlPipe = payload.CmlPipe,
            CmlSubMainLine = payload.CmlSubMainLine,
            CmlLateral = payload.CmlLateral,
            CmlFilter = payload.CmlFilter,
            CmlSandFilter = payload.CmlSandFilter,
            Gstin = payload.Gstin,
            Address = payload.Address,
            IsDripCompany = payload.IsDripCompany,
            IsActive = payload.IsActive,
        };
        db.ManufacturingCompanies.Add(company);
        await db.SaveChangesAsync();
        return ToDto(company);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<ManufacturingCompanyOut>> Update(int id, ManufacturingCompanyIn payload)
    {
        var company = await db.ManufacturingCompanies.FindAsync(id);
        if (company is null) return NotFound("Manufacturing company not found");

        try
        {
            await CompanyGovernanceLedger.EnsureDripCompanyCapNotExceeded(db, payload.IsDripCompany, payload.IsActive, excludeCompanyId: id);
        }
        catch (CompanyGovernanceLedger.CompanyGovernanceError e)
        {
            return Conflict(e.Message);
        }

        company.Name = payload.Name;
        company.TechnicalRepresentativeName = payload.TechnicalRepresentativeName;
        company.LayoutPreparedBy = payload.LayoutPreparedBy;
        company.Mobile = payload.Mobile;
        company.CmlPipe = payload.CmlPipe;
        company.CmlSubMainLine = payload.CmlSubMainLine;
        company.CmlLateral = payload.CmlLateral;
        company.CmlFilter = payload.CmlFilter;
        company.CmlSandFilter = payload.CmlSandFilter;
        company.Gstin = payload.Gstin;
        company.Address = payload.Address;
        company.IsDripCompany = payload.IsDripCompany;
        company.IsActive = payload.IsActive;
        await db.SaveChangesAsync();
        return ToDto(company);
    }

    /// <summary>Closes the gap this file's own class comment used to
    /// flag: refuses to delete a company still referenced by a
    /// Purchase, opening balance, GSTR filing, or scheme file --
    /// deleting it would either orphan those rows' own
    /// ManufacturingCompanyId (a plain, unconfigured-cascade FK in
    /// AppDbContext) or silently break the Purchase Register/Annexure
    /// 5A screens that group by company.</summary>
    [HttpDelete("{id:int}")]
    public async Task<IActionResult> Delete(int id)
    {
        var company = await db.ManufacturingCompanies.FindAsync(id);
        if (company is null) return NotFound("Manufacturing company not found");

        var inUse = await db.Purchases.AnyAsync(p => p.ManufacturingCompanyId == id)
            || await db.ComponentOpeningBalances.AnyAsync(b => b.ManufacturingCompanyId == id)
            || await db.GstrFilings.AnyAsync(g => g.ManufacturingCompanyId == id)
            || await db.SchemeFiles.AnyAsync(f => f.ManufacturingCompanyId == id);
        if (inUse)
            return BadRequest("Can't delete a manufacturing company that already has purchases, opening balances, GSTR filings, or scheme files against it.");

        db.ManufacturingCompanies.Remove(company);
        await db.SaveChangesAsync();
        return Ok();
    }
}
