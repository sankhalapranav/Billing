using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>Port of app/routers/crops.py's manufacturing-company
/// endpoints. The delete guard (refuse if referenced by a Purchase,
/// opening balance, GSTR filing, or scheme file) is deferred until
/// those tables are ported -- tracked in PORT_STATUS.md, not silently
/// dropped.</summary>
[ApiController]
[Route("api/manufacturing-companies")]
public class ManufacturingCompaniesController(AppDbContext db) : ControllerBase
{
    private static ManufacturingCompanyOut ToDto(ManufacturingCompany c) => new(
        c.Id, c.Name, c.TechnicalRepresentativeName, c.LayoutPreparedBy, c.Mobile,
        c.CmlPipe, c.CmlSubMainLine, c.CmlLateral, c.CmlFilter, c.CmlSandFilter, c.Gstin, c.Address
    );

    [HttpGet]
    public async Task<List<ManufacturingCompanyOut>> List() =>
        await db.ManufacturingCompanies.OrderBy(c => c.Name).Select(c => ToDto(c)).ToListAsync();

    [HttpPost]
    public async Task<ManufacturingCompanyOut> Create(ManufacturingCompanyIn payload)
    {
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
        await db.SaveChangesAsync();
        return ToDto(company);
    }

    [HttpDelete("{id:int}")]
    public async Task<IActionResult> Delete(int id)
    {
        var company = await db.ManufacturingCompanies.FindAsync(id);
        if (company is null) return NotFound("Manufacturing company not found");
        db.ManufacturingCompanies.Remove(company);
        await db.SaveChangesAsync();
        return Ok();
    }
}
