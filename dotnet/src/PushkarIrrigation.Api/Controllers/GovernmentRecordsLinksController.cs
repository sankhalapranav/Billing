using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using PushkarIrrigation.Api.Dtos;
using PushkarIrrigation.Data;
using PushkarIrrigation.Domain.Entities;

namespace PushkarIrrigation.Api.Controllers;

/// <summary>
/// Genuinely new vs. the Python original -- see GovernmentRecordsLink.cs's
/// own doc comment. A small global (not per-scheme) editable list, same
/// shape as ProductsController's own reorder pair below.
/// </summary>
[ApiController]
[Route("api/government-records-links")]
public class GovernmentRecordsLinksController(AppDbContext db) : ControllerBase
{
    private static GovernmentRecordsLinkOut ToDto(GovernmentRecordsLink l) => new(l.Id, l.Label, l.Url, l.SortOrder);

    [HttpGet]
    public async Task<List<GovernmentRecordsLinkOut>> List() =>
        await db.GovernmentRecordsLinks.OrderBy(l => l.SortOrder).Select(l => ToDto(l)).ToListAsync();

    [HttpPost]
    public async Task<GovernmentRecordsLinkOut> Create(GovernmentRecordsLinkIn payload)
    {
        var maxSortOrder = await db.GovernmentRecordsLinks.Select(l => (int?)l.SortOrder).MaxAsync() ?? -1;
        var link = new GovernmentRecordsLink { Label = payload.Label, Url = payload.Url, SortOrder = maxSortOrder + 1 };
        db.GovernmentRecordsLinks.Add(link);
        await db.SaveChangesAsync();
        return ToDto(link);
    }

    [HttpPut("{id:int}")]
    public async Task<ActionResult<GovernmentRecordsLinkOut>> Update(int id, GovernmentRecordsLinkIn payload)
    {
        var link = await db.GovernmentRecordsLinks.FindAsync(id);
        if (link is null) return NotFound("Government records link not found");
        link.Label = payload.Label;
        link.Url = payload.Url;
        await db.SaveChangesAsync();
        return ToDto(link);
    }

    [HttpDelete("{id:int}")]
    public async Task<IActionResult> Delete(int id)
    {
        var link = await db.GovernmentRecordsLinks.FindAsync(id);
        if (link is null) return NotFound("Government records link not found");
        db.GovernmentRecordsLinks.Remove(link);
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

        var neighbor = moveUp
            ? await db.GovernmentRecordsLinks.Where(l => l.SortOrder < link.SortOrder).OrderByDescending(l => l.SortOrder).FirstOrDefaultAsync()
            : await db.GovernmentRecordsLinks.Where(l => l.SortOrder > link.SortOrder).OrderBy(l => l.SortOrder).FirstOrDefaultAsync();
        if (neighbor is null) return Ok(); // already at that end -- a no-op, not an error

        (link.SortOrder, neighbor.SortOrder) = (neighbor.SortOrder, link.SortOrder);
        await db.SaveChangesAsync();
        return Ok();
    }
}
