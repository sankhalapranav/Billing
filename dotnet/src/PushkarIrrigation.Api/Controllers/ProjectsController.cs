using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Billing;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Genuinely new -- the customer's own full-architecture spec's Project
/// layer (see Project.cs's own doc comment): Farmer -> Land/Shivar ->
/// Project -> Scheme/Application. One land can carry several projects
/// over time; List(landParcelId) is how a Quotation/SchemeFile screen
/// offers "pick an existing project for this land, or start a new
/// one," same "genuinely new small endpoint this port's own screens
/// need, not a Python port" reasoning LandParcelsController.List
/// already used for its own farmerId filter.
/// </summary>
[ApiController]
[Route("api/projects")]
public class ProjectsController(AppDbContext db) : ControllerBase
{
    private static ProjectOut ToDto(Project p) => new(p.Id, p.FarmerId, p.LandParcelId, p.Name, p.CropId, p.FinancialYear, p.Status, p.Note);

    [HttpGet]
    public async Task<List<ProjectOut>> List(int? farmerId, int? landParcelId)
    {
        var query = db.Projects.AsQueryable();
        if (farmerId is not null) query = query.Where(p => p.FarmerId == farmerId);
        if (landParcelId is not null) query = query.Where(p => p.LandParcelId == landParcelId);
        var projects = await query.OrderByDescending(p => p.Id).ToListAsync();
        return projects.Select(ToDto).ToList();
    }

    [HttpGet("{id:int}")]
    public async Task<ActionResult<ProjectOut>> Get(int id)
    {
        var project = await db.Projects.FindAsync(id);
        return project is null ? NotFound("Project not found") : ToDto(project);
    }

    [HttpPost]
    public async Task<ActionResult<ProjectOut>> Create(ProjectIn payload)
    {
        if (!await db.Farmers.AnyAsync(f => f.Id == payload.FarmerId)) return NotFound("Farmer not found");
        var parcel = await db.LandParcels.FindAsync(payload.LandParcelId);
        if (parcel is null) return NotFound("Land parcel not found");
        if (parcel.FarmerId != payload.FarmerId) return BadRequest("Land parcel does not belong to this farmer");

        var project = new Project
        {
            FarmerId = payload.FarmerId,
            LandParcelId = payload.LandParcelId,
            Name = payload.Name,
            CropId = payload.CropId,
            FinancialYear = payload.FinancialYear ?? FinancialYear.Current(),
            Note = payload.Note,
        };
        db.Projects.Add(project);
        await db.SaveChangesAsync();
        return ToDto(project);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<ProjectOut>> Update(int id, ProjectIn payload)
    {
        var project = await db.Projects.FindAsync(id);
        if (project is null) return NotFound("Project not found");

        project.Name = payload.Name;
        project.CropId = payload.CropId;
        project.Note = payload.Note;
        await db.SaveChangesAsync();
        return ToDto(project);
    }

    [HttpPost("{id:int}/close")]
    public async Task<ActionResult<ProjectOut>> Close(int id)
    {
        var project = await db.Projects.FindAsync(id);
        if (project is null) return NotFound("Project not found");
        project.Status = "closed";
        await db.SaveChangesAsync();
        return ToDto(project);
    }
}
