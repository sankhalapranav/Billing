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


def test_pipe_size_with_no_rate_on_file_links_product_but_rate_stays_zero(client):
    """90mm/50mm Pipe products exist in the catalog but have no rate
    entered yet (seed data) -- linking must never invent one."""
    sf = _build_test_file(client)
    boq = client.get(f"/api/scheme-files/{sf['id']}/boq").json()
    unrated = [r for r in boq if r["name"] == "Main / Sub Main Line" and r["size_spec"] in ("90mm X 4 KG", "50mm X 4 KG")]
    for row in unrated:
        assert row["rate_paise"] == 0
