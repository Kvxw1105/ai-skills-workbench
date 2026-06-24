from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Override the module-level store and registry with tmp_path-based instances."""
    from app.store import SkillStore
    from app.skill_registry import SkillRegistry
    from app.installer import SkillInstaller
    from app.models import PlatformTarget
    import app.main as main_mod

    db = tmp_path / "api_test.sqlite"
    new_store = SkillStore(db)

    central_dir = tmp_path / "central"
    central_dir.mkdir()
    agent_dir = tmp_path / "agent_x"
    agent_dir.mkdir()

    platforms = [
        PlatformTarget("central", "Central", "central", str(central_dir)),
        PlatformTarget("agent_x", "Agent X", "test", str(agent_dir)),
    ]
    new_registry = SkillRegistry(platforms, store=new_store)
    new_installer = SkillInstaller(new_registry)

    # Create test skills in central
    for name in ("alpha", "beta", "gamma"):
        skill_dir = central_dir / name
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(f"---\nname: {name}\n---\n")

    monkeypatch.setattr(main_mod, "store", new_store)
    monkeypatch.setattr(main_mod, "registry", new_registry)
    monkeypatch.setattr(main_mod, "installer", new_installer)

    return TestClient(app)


class TestCollectionsAPI:
    def test_create_and_list(self, client):
        r = client.post("/api/collections", json={"name": "TestKit", "description": "desc"})
        assert r.status_code == 200
        cid = r.json()["id"]
        r2 = client.get("/api/collections")
        assert r2.status_code == 200
        colls = r2.json()
        assert len(colls) == 1
        assert colls[0]["id"] == cid

    def test_get_with_items(self, client):
        r = client.post("/api/collections", json={"name": "Kit"})
        cid = r.json()["id"]
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        r2 = client.get(f"/api/collections/{cid}")
        assert r2.status_code == 200
        assert len(r2.json()["items"]) == 1

    def test_get_nonexistent_404(self, client):
        r = client.get("/api/collections/nope")
        assert r.status_code == 404

    def test_update(self, client):
        r = client.post("/api/collections", json={"name": "Old"})
        cid = r.json()["id"]
        r2 = client.put(f"/api/collections/{cid}", json={"name": "New"})
        assert r2.status_code == 200
        assert r2.json()["name"] == "New"

    def test_delete(self, client):
        r = client.post("/api/collections", json={"name": "Gone"})
        cid = r.json()["id"]
        r2 = client.delete(f"/api/collections/{cid}")
        assert r2.status_code == 200
        r3 = client.get(f"/api/collections/{cid}")
        assert r3.status_code == 404

    def test_add_remove_item(self, client):
        r = client.post("/api/collections", json={"name": "Kit"})
        cid = r.json()["id"]
        r2 = client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        assert r2.status_code == 200
        r3 = client.delete(f"/api/collections/{cid}/items/alpha")
        assert r3.status_code == 200
        r4 = client.get(f"/api/collections/{cid}")
        assert len(r4.json()["items"]) == 0

    def test_add_duplicate_item_409(self, client):
        r = client.post("/api/collections", json={"name": "Kit"})
        cid = r.json()["id"]
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        r2 = client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        assert r2.status_code == 409


class TestCollectionInstall:
    def test_install_collection(self, client):
        # Need to scan first so skills are in the registry
        client.post("/api/scan")
        r = client.post("/api/collections", json={"name": "Deploy"})
        cid = r.json()["id"]
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "beta"})

        r2 = client.post(f"/api/collections/{cid}/install", json={"agent_ids": ["agent_x"]})
        assert r2.status_code == 200
        data = r2.json()
        assert len(data["succeeded"]) == 2
        assert len(data["failed"]) == 0

    def test_install_empty_collection(self, client):
        r = client.post("/api/collections", json={"name": "Empty"})
        cid = r.json()["id"]
        r2 = client.post(f"/api/collections/{cid}/install", json={"agent_ids": ["agent_x"]})
        assert r2.status_code == 200
        assert r2.json()["message"] == "collection is empty"

    def test_install_nonexistent_collection(self, client):
        r = client.post("/api/collections/nope/install", json={"agent_ids": ["agent_x"]})
        assert r.status_code == 404


class TestCollectionExportImport:
    def test_export(self, client):
        r = client.post("/api/collections", json={"name": "Kit", "description": "my kit"})
        cid = r.json()["id"]
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        r2 = client.get(f"/api/collections/{cid}/export")
        assert r2.status_code == 200
        data = r2.json()
        assert data["version"] == 1
        assert data["name"] == "Kit"
        assert "alpha" in data["skills"]
        assert data["exportedFrom"] == "skills-manage"

    def test_import(self, client):
        # First scan so skills are in db
        client.post("/api/scan")
        r = client.post("/api/collections/import", json={
            "data": {
                "name": "Imported Kit",
                "description": "from json",
                "skills": ["alpha", "nonexistent-skill"],
            }
        })
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "Imported Kit"
        assert "alpha" in data["imported"]
        assert "nonexistent-skill" in data["skipped"]

    def test_import_missing_name(self, client):
        r = client.post("/api/collections/import", json={"data": {"skills": []}})
        assert r.status_code == 400

    def test_export_import_roundtrip(self, client):
        client.post("/api/scan")
        # Create and populate
        r = client.post("/api/collections", json={"name": "Round", "description": "trip"})
        cid = r.json()["id"]
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "alpha"})
        client.post(f"/api/collections/{cid}/items", json={"skill_id": "beta"})
        # Export
        exported = client.get(f"/api/collections/{cid}/export").json()
        # Import as new
        r2 = client.post("/api/collections/import", json={"data": exported})
        assert r2.status_code == 200
        assert r2.json()["name"] == "Round"
        assert set(r2.json()["imported"]) == {"alpha", "beta"}
