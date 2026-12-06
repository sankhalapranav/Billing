"""Manual placement of valves/filters/grommets/takeoffs on a design --
the interactive canvas's own component toolbar in DesignPanel.tsx.
DesignComponent already existed as a model but had no endpoints; this
covers the create/move/delete/list round trip and that a design's
persisted lines + components can be refetched after the fact (so
reopening a scheme file restores what was drawn, not just whatever the
last /generate call happened to return in memory).
"""
import itertools

from app.db import SessionLocal
from app.models import SchemeFile

_seq = itertools.count(1)


def _farmer(client):
    n = next(_seq)
    return client.post("/api/farmers", json={"name": f"Design Test Farmer {n}", "mobile": f"91000{n:05d}"}).json()["id"]


def _scheme_file(client, farmer_id) -> int:
    pocra = next(s for s in client.get("/api/schemes").json() if s["code"] == "POCRA")
    sf = client.post("/api/scheme-files", json={"farmer_id": farmer_id, "scheme_id": pocra["id"]}).json()
    return sf["id"]


def _design(client, scheme_file_id) -> int:
    return client.post(f"/api/scheme-files/{scheme_file_id}/design", json={}).json()["id"]


def test_add_move_and_delete_component(client):
    farmer_id = _farmer(client)
    scheme_file_id = _scheme_file(client, farmer_id)
    design_id = _design(client, scheme_file_id)

    created = client.post(
        f"/api/designs/{design_id}/components",
        json={"component_type": "valve", "x_m": 12.5, "y_m": 8.0, "qty": 1},
    )
    assert created.status_code == 200, created.text
    component_id = created.json()["id"]
    assert created.json()["component_type"] == "valve"

    moved = client.put(
        f"/api/designs/{design_id}/components/{component_id}",
        json={"component_type": "valve", "x_m": 20.0, "y_m": 8.0, "qty": 2},
    )
    assert moved.status_code == 200
    assert moved.json()["x_m"] == 20.0
    assert moved.json()["qty"] == 2

    detail = client.get(f"/api/designs/{design_id}").json()
    assert len(detail["components"]) == 1
    assert detail["components"][0]["x_m"] == 20.0

    deleted = client.delete(f"/api/designs/{design_id}/components/{component_id}")
    assert deleted.status_code == 200

    detail_after = client.get(f"/api/designs/{design_id}").json()
    assert detail_after["components"] == []


def test_reopening_scheme_file_resumes_its_existing_design(client):
    farmer_id = _farmer(client)
    scheme_file_id = _scheme_file(client, farmer_id)

    assert client.get(f"/api/scheme-files/{scheme_file_id}/design").status_code == 404

    design_id = _design(client, scheme_file_id)
    resumed = client.get(f"/api/scheme-files/{scheme_file_id}/design")
    assert resumed.status_code == 200
    assert resumed.json()["id"] == design_id


def test_component_for_wrong_design_is_rejected(client):
    farmer_id = _farmer(client)
    scheme_file_id = _scheme_file(client, farmer_id)
    design_a = _design(client, scheme_file_id)

    farmer_id_2 = _farmer(client)
    scheme_file_id_2 = _scheme_file(client, farmer_id_2)
    design_b = _design(client, scheme_file_id_2)

    created = client.post(
        f"/api/designs/{design_a}/components", json={"component_type": "filter", "x_m": 1, "y_m": 1}
    ).json()

    resp = client.put(
        f"/api/designs/{design_b}/components/{created['id']}", json={"component_type": "filter", "x_m": 2, "y_m": 2}
    )
    assert resp.status_code == 404
