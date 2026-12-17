"""HTTP routes (HTML views and JSON API) for the cookbook application."""

from __future__ import annotations

from typing import Any

from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from cookbook.db import (
    create_recipe,
    delete_recipe,
    get_db,
    get_or_create_tag,
    get_recipe,
    list_recipes,
    list_tags,
    normalize_ingredients,
    parse_new_tag_names,
    update_recipe,
)

bp = Blueprint("cookbook", __name__)


def _parse_int_list(values: list[Any]) -> list[int]:
    """Convert a list of raw form/JSON values to integers, skipping invalid items."""
    parsed: list[int] = []
    for val in values:
        try:
            parsed.append(int(val))
        except (TypeError, ValueError):
            continue
    return parsed


def _extract_form_recipe_data() -> tuple[dict[str, Any], list[str]]:
    """Extract and validate recipe fields from an HTML form submission."""
    title = request.form.get("title", "").strip()
    ingredients_raw = request.form.getlist("ingredients[]")
    if not ingredients_raw:
        ingredients_raw = [request.form.get("ingredients", "")]
    ingredients_list = normalize_ingredients(ingredients_raw)
    preparation = request.form.get("preparation", "").strip()
    selected_tag_ids = _parse_int_list(request.form.getlist("tag_ids"))
    new_tag_names = parse_new_tag_names(request.form.get("new_tags", ""))

    errors: list[str] = []
    if not title:
        errors.append("Recipe title is required.")
    if not ingredients_list:
        errors.append("At least one ingredient is required.")
    if not preparation:
        errors.append("Preparation description is required.")

    payload = {
        "title": title,
        "ingredients_list": ingredients_list,
        "preparation": preparation,
        "selected_tag_ids": selected_tag_ids,
        "new_tag_names": new_tag_names,
        "new_tags_raw": request.form.get("new_tags", "").strip(),
    }
    return payload, errors


def _extract_json_recipe_data(data: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Extract and validate recipe fields from a JSON payload."""
    title = str(data.get("title", "")).strip()
    raw_ingredients = data.get("ingredients", [])
    if not isinstance(raw_ingredients, (list, str)):
        raw_ingredients = []
    ingredients_list = normalize_ingredients(raw_ingredients)
    preparation = str(data.get("preparation", "")).strip()

    raw_tag_ids = data.get("tag_ids", [])
    selected_tag_ids = (
        _parse_int_list(raw_tag_ids) if isinstance(raw_tag_ids, list) else []
    )
    raw_new_tags = data.get("tags", data.get("new_tags", []))
    new_tag_names = parse_new_tag_names(
        raw_new_tags if isinstance(raw_new_tags, (list, str)) else []
    )

    errors: list[str] = []
    if not title:
        errors.append("Recipe title is required.")
    if not ingredients_list:
        errors.append("At least one ingredient is required.")
    if not preparation:
        errors.append("Preparation description is required.")

    return {
        "title": title,
        "ingredients_list": ingredients_list,
        "preparation": preparation,
        "selected_tag_ids": selected_tag_ids,
        "new_tag_names": new_tag_names,
    }, errors


@bp.route("/")
def index() -> str:
    """List recipes with optional search query and tag filter."""
    db = get_db()
    query = request.args.get("q", "").strip()
    raw_tag = request.args.get("tag", "").strip()
    active_tag_id: int | None = None
    if raw_tag:
        try:
            active_tag_id = int(raw_tag)
        except ValueError:
            active_tag_id = None

    recipes = list_recipes(db, query=query or None, tag_id=active_tag_id)
    tags = list_tags(db)
    active_tag = next((t for t in tags if t["id"] == active_tag_id), None)

    return render_template(
        "index.html",
        recipes=recipes,
        tags=tags,
        query=query,
        active_tag_id=active_tag_id,
        active_tag=active_tag,
    )


@bp.route("/recipes/new", methods=["GET", "POST"])
def create_recipe_view() -> Any:
    """Render and handle the recipe creation form."""
    db = get_db()
    tags = list_tags(db)

    if request.method == "POST":
        payload, errors = _extract_form_recipe_data()
        if errors:
            for error in errors:
                flash(error, "error")
            return (
                render_template(
                    "recipe_form.html",
                    mode="create",
                    recipe=None,
                    form_data=payload,
                    tags=tags,
                ),
                400,
            )

        recipe_id = create_recipe(
            db,
            title=payload["title"],
            ingredients=payload["ingredients_list"],
            preparation=payload["preparation"],
            tag_ids=payload["selected_tag_ids"],
            new_tag_names=payload["new_tag_names"],
        )
        flash(f'Created "{payload["title"]}".', "success")
        return redirect(url_for("cookbook.recipe_detail", recipe_id=recipe_id))

    return render_template(
        "recipe_form.html",
        mode="create",
        recipe=None,
        form_data={
            "title": "",
            "ingredients_list": [""],
            "preparation": "",
            "selected_tag_ids": [],
            "new_tags_raw": "",
        },
        tags=tags,
    )


@bp.route("/recipes/<int:recipe_id>")
def recipe_detail(recipe_id: int) -> str:
    """Display a single recipe."""
    db = get_db()
    recipe = get_recipe(db, recipe_id)
    if recipe is None:
        abort(404)
    return render_template("recipe_detail.html", recipe=recipe)


@bp.route("/recipes/<int:recipe_id>/edit", methods=["GET", "POST"])
def edit_recipe_view(recipe_id: int) -> Any:
    """Render and handle editing an existing recipe."""
    db = get_db()
    recipe = get_recipe(db, recipe_id)
    if recipe is None:
        abort(404)

    tags = list_tags(db)

    if request.method == "POST":
        payload, errors = _extract_form_recipe_data()
        if errors:
            for error in errors:
                flash(error, "error")
            return (
                render_template(
                    "recipe_form.html",
                    mode="edit",
                    recipe=recipe,
                    form_data=payload,
                    tags=tags,
                ),
                400,
            )

        update_recipe(
            db,
            recipe_id,
            title=payload["title"],
            ingredients=payload["ingredients_list"],
            preparation=payload["preparation"],
            tag_ids=payload["selected_tag_ids"],
            new_tag_names=payload["new_tag_names"],
        )
        flash(f'Updated "{payload["title"]}".', "success")
        return redirect(url_for("cookbook.recipe_detail", recipe_id=recipe_id))

    return render_template(
        "recipe_form.html",
        mode="edit",
        recipe=recipe,
        form_data={
            "title": recipe["title"],
            "ingredients_list": recipe["ingredients_list"] or [""],
            "preparation": recipe["preparation"],
            "selected_tag_ids": [tag["id"] for tag in recipe["tags"]],
            "new_tags_raw": "",
        },
        tags=tags,
    )


@bp.route("/recipes/<int:recipe_id>/delete", methods=["POST"])
def delete_recipe_view(recipe_id: int) -> Any:
    """Delete a recipe and return to the recipe list."""
    db = get_db()
    recipe = get_recipe(db, recipe_id)
    if recipe is None:
        abort(404)
    delete_recipe(db, recipe_id)
    flash(f'Deleted "{recipe["title"]}".', "success")
    return redirect(url_for("cookbook.index"))


@bp.route("/api/tags", methods=["GET", "POST"])
def api_tags() -> Any:
    """List tags or create a new tag inline."""
    db = get_db()
    if request.method == "GET":
        return jsonify({"tags": list_tags(db)})

    data = request.get_json(silent=True) or {}
    raw_name = str(data.get("name", ""))
    try:
        tag, created = get_or_create_tag(db, raw_name)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"tag": tag, "created": created}), (201 if created else 200)


@bp.route("/api/recipes", methods=["GET", "POST"])
def api_recipes() -> Any:
    """List or create recipes via JSON."""
    db = get_db()
    if request.method == "GET":
        query = request.args.get("q", "").strip() or None
        raw_tag = request.args.get("tag", "").strip()
        tag_id: int | None = None
        if raw_tag:
            try:
                tag_id = int(raw_tag)
            except ValueError:
                return jsonify({"error": "Invalid tag filter."}), 400
        return jsonify({"recipes": list_recipes(db, query=query, tag_id=tag_id)})

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON object body is required."}), 400

    payload, errors = _extract_json_recipe_data(data)
    if errors:
        return jsonify({"errors": errors}), 400

    recipe_id = create_recipe(
        db,
        title=payload["title"],
        ingredients=payload["ingredients_list"],
        preparation=payload["preparation"],
        tag_ids=payload["selected_tag_ids"],
        new_tag_names=payload["new_tag_names"],
    )
    return jsonify({"recipe": get_recipe(db, recipe_id)}), 201


@bp.route("/api/recipes/<int:recipe_id>", methods=["GET", "PUT", "DELETE"])
def api_recipe_item(recipe_id: int) -> Any:
    """Fetch, update, or delete a single recipe via JSON."""
    db = get_db()
    if request.method == "GET":
        recipe = get_recipe(db, recipe_id)
        if recipe is None:
            return jsonify({"error": "Recipe not found."}), 404
        return jsonify({"recipe": recipe})

    if request.method == "DELETE":
        if not delete_recipe(db, recipe_id):
            return jsonify({"error": "Recipe not found."}), 404
        return jsonify({"deleted": True})

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON object body is required."}), 400

    payload, errors = _extract_json_recipe_data(data)
    if errors:
        return jsonify({"errors": errors}), 400

    updated = update_recipe(
        db,
        recipe_id,
        title=payload["title"],
        ingredients=payload["ingredients_list"],
        preparation=payload["preparation"],
        tag_ids=payload["selected_tag_ids"],
        new_tag_names=payload["new_tag_names"],
    )
    if not updated:
        return jsonify({"error": "Recipe not found."}), 404

    return jsonify({"recipe": get_recipe(db, recipe_id)})
