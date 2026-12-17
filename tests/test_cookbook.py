"""Tests for the SQLite + Flask cookbook CRUD application."""

from __future__ import annotations

import pytest

from cookbook import create_app


@pytest.fixture()
def app(tmp_path):
    db_path = tmp_path / "test_cookbook.sqlite"
    application = create_app(
        {
            "TESTING": True,
            "DATABASE": str(db_path),
            "SECRET_KEY": "test-secret",
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def test_seeded_default_tags_and_empty_initial_recipes(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"No recipes found" in res.data

    tags_res = client.get("/api/tags")
    assert tags_res.status_code == 200
    tag_names = [t["name"] for t in tags_res.get_json()["tags"]]
    assert "Breakfast" in tag_names
    assert "Dinner" in tag_names


def test_create_recipe_with_new_inline_tags_and_list_detail(client):
    res = client.post(
        "/recipes/new",
        data={
            "title": "Tomato Basil Soup",
            "ingredients[]": ["4 ripe tomatoes", "1 clove garlic", "Fresh basil"],
            "preparation": "Roast tomatoes and garlic.\n\nBlend with basil and simmer.",
            "tag_ids": [],
            "new_tags": "Comfort Food, Gluten-Free",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Tomato Basil Soup" in res.data
    assert b"4 ripe tomatoes" in res.data
    assert b"Comfort Food" in res.data
    assert b"Gluten-Free" in res.data

    # Verify new tags appear in the expandable tag list for subsequent recipes
    new_form = client.get("/recipes/new")
    assert new_form.status_code == 200
    assert b"Comfort Food" in new_form.data
    assert b"Gluten-Free" in new_form.data

    # Verify recipe appears on index and can be filtered by new tag and search query
    tags_res = client.get("/api/tags").get_json()["tags"]
    comfort_tag = next(t for t in tags_res if t["name"] == "Comfort Food")
    filtered = client.get(f"/?tag={comfort_tag['id']}&q=basil")
    assert filtered.status_code == 200
    assert b"Tomato Basil Soup" in filtered.data


def test_api_tags_creates_and_deduplicates_case_insensitively(client):
    create_res = client.post("/api/tags", json={"name": "  Spicy   Food  "})
    assert create_res.status_code == 201
    created_tag = create_res.get_json()["tag"]
    assert created_tag["name"] == "Spicy Food"

    dup_res = client.post("/api/tags", json={"name": "spicy food"})
    assert dup_res.status_code == 200
    assert dup_res.get_json()["created"] is False
    assert dup_res.get_json()["tag"]["id"] == created_tag["id"]

    empty_res = client.post("/api/tags", json={"name": "   "})
    assert empty_res.status_code == 400


def test_modify_and_delete_recipe_via_html(client):
    client.post(
        "/recipes/new",
        data={
            "title": "Simple Toast",
            "ingredients[]": ["2 slices bread", "1 tbsp butter"],
            "preparation": "Toast bread and spread butter.",
            "new_tags": "Snack",
        },
        follow_redirects=True,
    )
    recipes = client.get("/api/recipes").get_json()["recipes"]
    assert len(recipes) == 1
    recipe_id = recipes[0]["id"]

    edit_res = client.post(
        f"/recipes/{recipe_id}/edit",
        data={
            "title": "Garlic Herb Toast",
            "ingredients[]": ["2 slices sourdough", "2 tbsp garlic butter", "Parsley"],
            "preparation": "Spread garlic butter and broil until golden.",
            "new_tags": "Crispy",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200
    assert b"Garlic Herb Toast" in edit_res.data
    assert b"2 slices sourdough" in edit_res.data
    assert b"Crispy" in edit_res.data
    assert b"Simple Toast" not in edit_res.data

    list_res = client.get("/")
    assert b"Garlic Herb Toast" in list_res.data
    assert b"Simple Toast" not in list_res.data

    delete_res = client.post(f"/recipes/{recipe_id}/delete", follow_redirects=True)
    assert delete_res.status_code == 200
    assert b"No recipes found" in delete_res.data
    assert client.get(f"/recipes/{recipe_id}").status_code == 404


def test_create_validation_preserves_input_on_error(client):
    res = client.post(
        "/recipes/new",
        data={
            "title": "Incomplete Dish",
            "ingredients[]": [""],
            "preparation": "",
            "new_tags": "Experimental",
        },
    )
    assert res.status_code == 400
    assert b"At least one ingredient is required." in res.data
    assert b"Preparation description is required." in res.data
    assert b"Incomplete Dish" in res.data


def test_json_recipe_crud_endpoints(client):
    create_res = client.post(
        "/api/recipes",
        json={
            "title": "Berry Smoothie",
            "ingredients": ["1 cup berries", "1 banana", "1 cup yogurt"],
            "preparation": "Blend everything until smooth.",
            "tags": ["Smoothie", "Quick"],
        },
    )
    assert create_res.status_code == 201
    recipe = create_res.get_json()["recipe"]
    recipe_id = recipe["id"]
    assert recipe["title"] == "Berry Smoothie"
    assert [t["name"] for t in recipe["tags"]] == ["Quick", "Smoothie"]

    update_res = client.put(
        f"/api/recipes/{recipe_id}",
        json={
            "title": "Berry Mint Smoothie",
            "ingredients": ["1 cup berries", "1 banana", "Fresh mint"],
            "preparation": "Blend with ice and mint.",
            "tags": ["Smoothie", "Refreshing"],
        },
    )
    assert update_res.status_code == 200
    updated = update_res.get_json()["recipe"]
    assert updated["title"] == "Berry Mint Smoothie"
    assert [t["name"] for t in updated["tags"]] == ["Refreshing", "Smoothie"]

    del_res = client.delete(f"/api/recipes/{recipe_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/recipes/{recipe_id}").status_code == 404
