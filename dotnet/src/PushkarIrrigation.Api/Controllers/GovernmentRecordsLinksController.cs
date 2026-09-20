using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Port of app/routers/land_parcels.py's govt_router (GET, filtered to
/// is_active, ordered by sort_order -- same route name,
/// api/govt-record-links). Python never gained POST/PUT/DELETE/reorder
/// for this table (SeedData is its only writer there), but a desktop
/// app with no separate admin panel needs some way to fix a link if a
/// government portal moves, so this port adds edit endpoints rather
/// than leaving it permanently seed-only.
/// </summary>
[ApiController]
[Route("api/govt-record-links")]
public class GovernmentRecordsLinksController(AppDbContext db) : ControllerBase
{
    private static GovernmentRecordsLinkOut ToDto(GovernmentRecordsLink l) => new(l.Id, l.LabelEn, l.LabelMr, l.Url, l.SortOrder);

    [HttpGet]
    public async Task<List<GovernmentRecordsLinkOut>> List() =>
        await db.GovernmentRecordsLinks.Where(l => l.IsActive).OrderBy(l => l.SortOrder).Select(l => ToDto(l)).ToListAsync();

    [HttpPost]
    public async Task<GovernmentRecordsLinkOut> Create(GovernmentRecordsLinkIn payload)
    {
        var maxSortOrder = await db.GovernmentRecordsLinks.Select(l => (int?)l.SortOrder).MaxAsync() ?? 0;
        var link = new GovernmentRecordsLink
        {
            LabelEn = payload.LabelEn, LabelMr = payload.LabelMr, Url = payload.Url,
            SortOrder = maxSortOrder + 1, IsActive = true,
        };
        db.GovernmentRecordsLinks.Add(link);
        await db.SaveChangesAsync();
        return ToDto(link);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<GovernmentRecordsLinkOut>> Update(int id, GovernmentRecordsLinkIn payload)
    {
        var link = await db.GovernmentRecordsLinks.FindAsync(id);
        if (link is null) return NotFound("Government records link not found");
        link.LabelEn = payload.LabelEn;
        link.LabelMr = payload.LabelMr;
        link.Url = payload.Url;
        await db.SaveChangesAsync();
        return ToDto(link);
    }

    // Soft delete -- matches Python's own is_active flag on this table
    // rather than a hard DELETE (which Python never exposes here at all).
    [HttpDelete("{id:int}")]
    public async Task<IActionResult> Delete(int id)
    {
        var link = await db.GovernmentRecordsLinks.FindAsync(id);
        if (link is null) return NotFound("Government records link not found");
        link.IsActive = false;
        await db.SaveChangesAsync();
        return Ok();
    }

    [HttpPost("{id:int}/move-up")]
    public async Task<IActionResult> MoveUp(int id) => await Swap(id, moveUp: true);

    [HttpPost("{id:int}/move-down")]
    public async Task<IActionResult> MoveDown(int id) => await Swap(id, moveUp: false);

    private async Task<IActionResult> Swap(int id, bool moveUp)
    {
        var link = await db.GovernmentRecordsLinks.FindAsync(id);
        if (link is null) return NotFound("Government records link not found");

        var siblings = db.GovernmentRecordsLinks.Where(l => l.IsActive);
        var neighbor = moveUp
            ? await siblings.Where(l => l.SortOrder < link.SortOrder).OrderByDescending(l => l.SortOrder).FirstOrDefaultAsync()
            : await siblings.Where(l => l.SortOrder > link.SortOrder).OrderBy(l => l.SortOrder).FirstOrDefaultAsync();
        if (neighbor is null) return Ok(); // already at that end -- a no-op, not an error

        (link.SortOrder, neighbor.SortOrder) = (neighbor.SortOrder, link.SortOrder);
        await db.SaveChangesAsync();
        return Ok();
    }
}
