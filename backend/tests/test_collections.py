from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.store import SkillStore


@pytest.fixture
def db(tmp_path):
    return SkillStore(tmp_path / "test.sqlite")


class TestCollectionsCRUD:
    def test_create_and_get(self, db):
        c = db.create_collection("Frontend Kit", description="Skills for FE dev")
        assert c["name"] == "Frontend Kit"
        assert c["description"] == "Skills for FE dev"
        fetched = db.get_collection(c["id"])
        assert fetched is not None
        assert fetched["id"] == c["id"]

    def test_list_empty(self, db):
        assert db.list_collections() == []

    def test_list_with_count(self, db):
        c = db.create_collection("Test")
        db.add_collection_item(c["id"], "skill-a")
        db.add_collection_item(c["id"], "skill-b")
        colls = db.list_collections()
        assert len(colls) == 1
        assert colls[0]["item_count"] == 2

    def test_update(self, db):
        c = db.create_collection("Old Name")
        db.update_collection(c["id"], name="New Name", description="Updated")
        fetched = db.get_collection(c["id"])
        assert fetched["name"] == "New Name"
        assert fetched["description"] == "Updated"

    def test_update_nonexistent_raises(self, db):
        with pytest.raises(KeyError, match="collection not found"):
            db.update_collection("no-such-id", name="X")

    def test_delete(self, db):
        c = db.create_collection("ToDelete")
        db.add_collection_item(c["id"], "skill-x")
        db.delete_collection(c["id"])
        assert db.get_collection(c["id"]) is None
        assert db.list_collection_items(c["id"]) == []

    def test_delete_nonexistent_raises(self, db):
        with pytest.raises(KeyError, match="collection not found"):
            db.delete_collection("no-such-id")


class TestCollectionItems:
    def test_add_and_list(self, db):
        c = db.create_collection("Kit")
        db.add_collection_item(c["id"], "alpha")
        db.add_collection_item(c["id"], "beta")
        items = db.list_collection_items(c["id"])
        assert len(items) == 2
        assert items[0]["skill_id"] == "alpha"
        assert items[1]["skill_id"] == "beta"
        assert items[0]["sort_order"] < items[1]["sort_order"]

    def test_add_duplicate_raises(self, db):
        c = db.create_collection("Kit")
        db.add_collection_item(c["id"], "alpha")
        with pytest.raises(ValueError, match="already in collection"):
            db.add_collection_item(c["id"], "alpha")

    def test_add_to_nonexistent_raises(self, db):
        with pytest.raises(KeyError, match="collection not found"):
            db.add_collection_item("no-such-id", "alpha")

    def test_remove(self, db):
        c = db.create_collection("Kit")
        db.add_collection_item(c["id"], "alpha")
        db.remove_collection_item(c["id"], "alpha")
        assert db.list_collection_items(c["id"]) == []

    def test_remove_nonexistent_raises(self, db):
        c = db.create_collection("Kit")
        with pytest.raises(KeyError, match="not in collection"):
            db.remove_collection_item(c["id"], "no-such-skill")

    def test_delete_collection_cascades_items(self, db):
        c = db.create_collection("Kit")
        db.add_collection_item(c["id"], "alpha")
        db.add_collection_item(c["id"], "beta")
        db.delete_collection(c["id"])
        # Items are gone with the collection
        assert db.list_collection_items(c["id"]) == []
