"""SQLite database helpers, schema initialization, and query functions."""

from __future__ import annotations

import os
import sqlite3
from typing import Any

from flask import current_app, g

DEFAULT_TAGS = (
    "Breakfast",
    "Lunch",
    "Dinner",
    "Dessert",
    "Vegetarian",
    "Quick",
)

SAMPLE_RECIPES = (
    {
        "title": "Lemon Garlic Herb Pasta",
        "ingredients": [
            "300g spaghetti or linguine",
            "3 tbsp extra-virgin olive oil",
            "4 cloves garlic, thinly sliced",
            "1 lemon (zest and juice)",
            "1/4 cup fresh parsley, chopped",
            "1/3 cup grated Parmesan cheese",
            "Salt and freshly cracked black pepper",
        ],
        "preparation": (
            "1. Bring a large pot of salted water to a boil and cook the pasta until al dente. "
            "Reserve 1/2 cup of pasta water before draining.\n\n"
            "2. Warm olive oil in a wide skillet over medium-low heat. Add sliced garlic and "
            "saute gently for 1-2 minutes until fragrant without browning.\n\n"
            "3. Toss the drained pasta into the skillet with lemon zest, lemon juice, and a "
            "splash of reserved pasta water. Remove from heat, fold in Parmesan and parsley, "
            "season with salt and pepper, and serve immediately."
        ),
        "tags": ["Dinner", "Vegetarian", "Quick"],
    },
    {
        "title": "Honey Cinnamon Oat Pancakes",
        "ingredients": [
            "1 cup rolled oats",
            "1 cup milk (or oat milk)",
            "1 large egg",
            "1 tbsp honey or maple syrup",
            "1 tsp baking powder",
            "1/2 tsp ground cinnamon",
            "Pinch of salt",
            "Butter or oil for the griddle",
        ],
        "preparation": (
            "1. Blend rolled oats in a blender until finely ground, then add milk, egg, honey, "
            "baking powder, cinnamon, and salt. Blend until smooth and let rest for 5 minutes.\n\n"
            "2. Heat a lightly greased skillet or griddle over medium heat. Pour 1/4 cup batter "
            "per pancake and cook for 2-3 minutes until bubbles form on top.\n\n"
            "3. Flip and cook another 1-2 minutes until golden brown. Serve warm with fresh fruit "
            "and an extra drizzle of honey."
        ),
        "tags": ["Breakfast", "Vegetarian"],
    },
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    ingredients TEXT NOT NULL,
    preparation TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS recipe_tags (
    recipe_id INTEGER NOT NULL,
    tag_id INTEGER NOT NULL,
    PRIMARY KEY (recipe_id, tag_id),
    FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_recipe_tags_tag_id ON recipe_tags(tag_id);
"""


def get_db() -> sqlite3.Connection:
    """Return a per-request SQLite connection with foreign keys enabled."""
    if "db" not in g:
        db_path = current_app.config["DATABASE"]
        parent_dir = os.path.dirname(db_path)
        if parent_dir and db_path != ":memory:":
            os.makedirs(parent_dir, exist_ok=True)
        conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    """Close the per-request SQLite connection if open."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed_tags: bool = True, seed_recipes: bool = False) -> None:
    """Create tables and optionally seed starter tags and recipes."""
    db = get_db()
    db.executescript(SCHEMA_SQL)

    if seed_tags:
        existing_tag_count = db.execute("SELECT COUNT(*) FROM tags").fetchone()[0]
        if existing_tag_count == 0:
            for tag_name in DEFAULT_TAGS:
                db.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag_name,))

    if seed_recipes:
        existing_recipe_count = db.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        if existing_recipe_count == 0:
            for sample in SAMPLE_RECIPES:
                create_recipe(
                    db,
                    title=sample["title"],
                    ingredients=sample["ingredients"],
                    preparation=sample["preparation"],
                    tag_ids=[],
                    new_tag_names=sample["tags"],
                    commit=False,
                )

    db.commit()


def normalize_tag_name(name: str) -> str:
    """Trim surrounding whitespace and collapse internal spacing."""
    return " ".join(name.strip().split())


def normalize_ingredients(raw_ingredients: str | list[str]) -> list[str]:
    """Normalize ingredient input (newline string or list) into non-empty lines."""
    if isinstance(raw_ingredients, str):
        lines = raw_ingredients.splitlines()
    else:
        lines = []
        for item in raw_ingredients:
            lines.extend(str(item).splitlines())
    return [line.strip() for line in lines if line.strip()]


def parse_new_tag_names(raw_tags: str | list[str] | None) -> list[str]:
    """Parse comma-separated or list-based new tag names into unique normalized values."""
    if not raw_tags:
        return []
    items = [raw_tags] if isinstance(raw_tags, str) else raw_tags
    parsed: list[str] = []
    seen: set[str] = set()
    for item in items:
        for part in str(item).split(","):
            cleaned = normalize_tag_name(part)
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                parsed.append(cleaned)
    return parsed


def get_or_create_tag(
    db: sqlite3.Connection, name: str, *, commit: bool = True
) -> tuple[dict[str, Any], bool]:
    """Return (tag_dict, created_flag) for a tag name, matching case-insensitively."""
    cleaned = normalize_tag_name(name)
    if not cleaned:
        raise ValueError("Tag name cannot be empty.")

    existing = db.execute(
        "SELECT id, name FROM tags WHERE name = ? COLLATE NOCASE",
        (cleaned,),
    ).fetchone()
    if existing is not None:
        return {"id": existing["id"], "name": existing["name"]}, False

    cursor = db.execute("INSERT INTO tags (name) VALUES (?)", (cleaned,))
    if commit:
        db.commit()
    return {"id": cursor.lastrowid, "name": cleaned}, True


def list_tags(db: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return all tags ordered alphabetically with associated recipe counts."""
    rows = db.execute(
        """
        SELECT t.id, t.name, COUNT(rt.recipe_id) AS recipe_count
        FROM tags t
        LEFT JOIN recipe_tags rt ON rt.tag_id = t.id
        GROUP BY t.id, t.name
        ORDER BY t.name COLLATE NOCASE ASC
        """
    ).fetchall()
    return [dict(row) for row in rows]


def _fetch_tags_for_recipes(
    db: sqlite3.Connection, recipe_ids: list[int]
) -> dict[int, list[dict[str, Any]]]:
    """Batch-load tags keyed by recipe_id."""
    if not recipe_ids:
        return {}
    placeholders = ",".join("?" for _ in recipe_ids)
    rows = db.execute(
        f"""
        SELECT rt.recipe_id, t.id, t.name
        FROM recipe_tags rt
        JOIN tags t ON t.id = rt.tag_id
        WHERE rt.recipe_id IN ({placeholders})
        ORDER BY t.name COLLATE NOCASE ASC
        """,
        recipe_ids,
    ).fetchall()
    grouped: dict[int, list[dict[str, Any]]] = {rid: [] for rid in recipe_ids}
    for row in rows:
        grouped[row["recipe_id"]].append({"id": row["id"], "name": row["name"]})
    return grouped


def _serialize_recipe(
    row: sqlite3.Row, tags: list[dict[str, Any]]
) -> dict[str, Any]:
    """Convert a recipe database row and tag list into a view/API dict."""
    ingredients_list = normalize_ingredients(row["ingredients"])
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "ingredients_list": ingredients_list,
        "preparation": row["preparation"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "tags": tags,
    }


def _sync_recipe_tags(
    db: sqlite3.Connection,
    recipe_id: int,
    tag_ids: list[int],
    new_tag_names: list[str],
) -> None:
    """Replace a recipe's tag associations, creating any new tags inline."""
    resolved_ids: list[int] = []
    seen_ids: set[int] = set()

    if tag_ids:
        placeholders = ",".join("?" for _ in tag_ids)
        valid_rows = db.execute(
            f"SELECT id FROM tags WHERE id IN ({placeholders})",
            tag_ids,
        ).fetchall()
        for row in valid_rows:
            tid = int(row["id"])
            if tid not in seen_ids:
                seen_ids.add(tid)
                resolved_ids.append(tid)

    for tag_name in new_tag_names:
        tag_obj, _ = get_or_create_tag(db, tag_name, commit=False)
        tid = int(tag_obj["id"])
        if tid not in seen_ids:
            seen_ids.add(tid)
            resolved_ids.append(tid)

    db.execute("DELETE FROM recipe_tags WHERE recipe_id = ?", (recipe_id,))
    for tid in resolved_ids:
        db.execute(
            "INSERT INTO recipe_tags (recipe_id, tag_id) VALUES (?, ?)",
            (recipe_id, tid),
        )


def list_recipes(
    db: sqlite3.Connection,
    query: str | None = None,
    tag_id: int | None = None,
) -> list[dict[str, Any]]:
    """List recipes optionally filtered by search text and/or tag id."""
    sql = """
        SELECT DISTINCT r.id, r.title, r.ingredients, r.preparation, r.created_at, r.updated_at
        FROM recipes r
    """
    joins: list[str] = []
    conditions: list[str] = []
    params: list[Any] = []

    if tag_id is not None:
        joins.append("JOIN recipe_tags rt ON rt.recipe_id = r.id")
        conditions.append("rt.tag_id = ?")
        params.append(tag_id)

    if query and query.strip():
        like_term = f"%{query.strip()}%"
        conditions.append(
            "(r.title LIKE ? OR r.ingredients LIKE ? OR r.preparation LIKE ?)"
        )
        params.extend([like_term, like_term, like_term])

    if joins:
        sql += " " + " ".join(joins)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY r.updated_at DESC, r.id DESC"

    rows = db.execute(sql, params).fetchall()
    recipe_ids = [int(row["id"]) for row in rows]
    tags_map = _fetch_tags_for_recipes(db, recipe_ids)
    return [_serialize_recipe(row, tags_map.get(int(row["id"]), [])) for row in rows]


def get_recipe(db: sqlite3.Connection, recipe_id: int) -> dict[str, Any] | None:
    """Fetch a single recipe with its tags, or None if not found."""
    row = db.execute(
        """
        SELECT id, title, ingredients, preparation, created_at, updated_at
        FROM recipes
        WHERE id = ?
        """,
        (recipe_id,),
    ).fetchone()
    if row is None:
        return None
    tags_map = _fetch_tags_for_recipes(db, [recipe_id])
    return _serialize_recipe(row, tags_map.get(recipe_id, []))


def create_recipe(
    db: sqlite3.Connection,
    *,
    title: str,
    ingredients: str | list[str],
    preparation: str,
    tag_ids: list[int] | None = None,
    new_tag_names: list[str] | None = None,
    commit: bool = True,
) -> int:
    """Insert a new recipe and its tag associations, returning the new recipe id."""
    cleaned_ingredients = "\n".join(normalize_ingredients(ingredients))
    cursor = db.execute(
        """
        INSERT INTO recipes (title, ingredients, preparation)
        VALUES (?, ?, ?)
        """,
        (title.strip(), cleaned_ingredients, preparation.strip()),
    )
    recipe_id = int(cursor.lastrowid)
    _sync_recipe_tags(db, recipe_id, tag_ids or [], new_tag_names or [])
    if commit:
        db.commit()
    return recipe_id


def update_recipe(
    db: sqlite3.Connection,
    recipe_id: int,
    *,
    title: str,
    ingredients: str | list[str],
    preparation: str,
    tag_ids: list[int] | None = None,
    new_tag_names: list[str] | None = None,
) -> bool:
    """Update an existing recipe and its tags. Returns False if recipe does not exist."""
    cleaned_ingredients = "\n".join(normalize_ingredients(ingredients))
    cursor = db.execute(
        """
        UPDATE recipes
        SET title = ?,
            ingredients = ?,
            preparation = ?,
            updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
        WHERE id = ?
        """,
        (title.strip(), cleaned_ingredients, preparation.strip(), recipe_id),
    )
    if cursor.rowcount == 0:
        return False
    _sync_recipe_tags(db, recipe_id, tag_ids or [], new_tag_names or [])
    db.commit()
    return True


def delete_recipe(db: sqlite3.Connection, recipe_id: int) -> bool:
    """Delete a recipe by id. Returns True if a row was deleted."""
    cursor = db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()
    return cursor.rowcount > 0
