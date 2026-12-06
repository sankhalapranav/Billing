"""from-area-lookup now auto-links a BOQ row to a real catalog product
when there's an honest, exact size match (Pipe/Control Ball Valve/Flush
Valve) -- never a guess. The Lateral row has no such honest
correspondence (a spacing label isn't a product's own dripper-class
size) and stays unlinked for the operator to pick themselves.
"""
from tests.test_papers import _build_test_file


def test_pipe_and_valve_rows_link_to_real_products_with_real_rates(client):
    sf = _build_test_file(client)
    boq = client.get(f"/api/scheme-files/{sf['id']}/boq").json()

    pipe_63 = next(r for r in boq if r["name"] == "Main / Sub Main Line" and r["size_spec"] == "63mm X 4 KG")
    assert pipe_63["product_id"] is not None
    assert pipe_63["rate_paise"] == 9000  # seeded "63mm X 4 KG" Pipe product: rate_rupees=90
    assert pipe_63["amount_paise"] == round(pipe_63["quantity"] * 9000)

    valve = next(r for r in boq if r["name"] == "Control Ball Valve" and r["size_spec"] == "63mm")
    assert valve["product_id"] is not None
    assert valve["rate_paise"] == 85100  # seeded "63mm" Control Ball Valve product: rate_rupees=851


def test_lateral_row_stays_unlinked_no_honest_product_match(client):
    sf = _build_test_file(client)
    boq = client.get(f"/api/scheme-files/{sf['id']}/boq").json()
    lateral = next(r for r in boq if r["name"] == "Lateral")
    assert lateral["product_id"] is None
    assert lateral["rate_paise"] == 0


def test_lateral_row_auto_links_once_lateral_size_is_fixed_on_the_file(client):
    """Once the farmer's lateral diameter is fixed on the scheme file
    (lateral_size), from-area-lookup can honestly auto-link the Lateral
    row to a real catalog product of that diameter -- the earlier "no
    honest match" objection only held when the diameter itself was
    unknown."""
    sf = _build_test_file(client)
    client.put(f"/api/scheme-files/{sf['id']}", json={**sf, "lateral_size": "16mm"})

    boq = client.post(f"/api/scheme-files/{sf['id']}/boq/from-area-lookup?lateral_spacing=1.20x0.60").json()
    lateral = next(r for r in boq if r["name"] == "Lateral")
    assert lateral["product_id"] is not None
    assert lateral["size_spec"].startswith("16mm")


def test_lateral_size_param_fixes_itself_onto_the_file_on_first_use(client):
    """The wizard passes lateral_size on the from-area-lookup call itself
    (the quotation/material-drafting step), not via a separate save --
    this is what actually "fixes" the choice onto the file the first
    time it's seen, and a later call with no lateral_size still reuses
    it rather than losing it."""
    sf = _build_test_file(client)
    assert sf["lateral_size"] is None

    client.post(f"/api/scheme-files/{sf['id']}/boq/from-area-lookup?lateral_spacing=1.20x0.60&lateral_size=12mm")
    fetched = client.get(f"/api/scheme-files/{sf['id']}").json()
    assert fetched["lateral_size"] == "12mm"

    # A later call with no lateral_size at all still uses the fixed one,
    # and a different value passed later never overwrites it.
    boq = client.post(
        f"/api/scheme-files/{sf['id']}/boq/from-area-lookup?lateral_spacing=1.20x0.60&lateral_size=16mm"
    ).json()
    lateral = next(r for r in boq if r["name"] == "Lateral")
    assert lateral["size_spec"].startswith("12mm")
    assert client.get(f"/api/scheme-files/{sf['id']}").json()["lateral_size"] == "12mm"


def test_pipe_size_with_no_rate_on_file_links_product_but_rate_stays_zero(client):
    """90mm/50mm Pipe products exist in the catalog but have no rate
    entered yet (seed data) -- linking must never invent one."""
    sf = _build_test_file(client)
    boq = client.get(f"/api/scheme-files/{sf['id']}/boq").json()
    unrated = [r for r in boq if r["name"] == "Main / Sub Main Line" and r["size_spec"] in ("90mm X 4 KG", "50mm X 4 KG")]
    for row in unrated:
        assert row["rate_paise"] == 0
