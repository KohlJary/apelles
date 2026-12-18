"""Every stored reference is public domain and says where it came from."""
import json
from pathlib import Path

REFS = Path(__file__).resolve().parent.parent / "references"


def _check(manifest, key, required):
    data = json.loads((REFS / manifest).read_text())
    folder = (REFS / manifest).parent
    rows = data[key]
    assert rows
    listed = {r["file"] for r in rows}
    on_disk = {p.name for p in folder.glob("*.jpg")}
    assert listed == on_disk, "every image is listed, and every listed image is there"
    for r in rows:
        for field in required:
            assert r.get(field), f"{r['file']} has no {field}"
        assert "public domain" in r["license"].lower() or "cc0" in r["license"].lower()


def test_bargue_plates_carry_provenance():
    _check("bargue/plates.json", "plates", ["source", "work", "license", "stored_as"])


def test_masters_are_met_open_access_with_provenance():
    _check("masters/masters.json", "masters", ["source", "work", "license", "object_url", "accession", "stored_as"])
