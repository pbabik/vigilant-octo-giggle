"""Flask application factory for the cookbook CRUD application."""

from __future__ import annotations

import os
from typing import Any

import click
from flask import Flask

from cookbook.db import close_db, get_db, init_db
from cookbook.routes import bp


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Flask cookbook application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("COOKBOOK_SECRET_KEY", "dev-cookbook-secret"),
        DATABASE=os.path.join(app.instance_path, "cookbook.sqlite"),
        SEED_TAGS=True,
        SEED_RECIPES=True,
    )

    if test_config is not None:
        app.config.from_mapping(test_config)

    if app.config.get("TESTING"):
        app.config.setdefault("SEED_RECIPES", False)
        if test_config is None or "SEED_RECIPES" not in test_config:
            app.config["SEED_RECIPES"] = False

    os.makedirs(app.instance_path, exist_ok=True)

    app.teardown_appcontext(close_db)
    app.register_blueprint(bp)

    @app.cli.command("init-db")
    @click.option("--no-seed", is_flag=True, help="Initialize schema without sample data.")
    def init_db_command(no_seed: bool) -> None:
        """Initialize the SQLite database."""
        init_db(seed_tags=not no_seed, seed_recipes=not no_seed)
        click.echo("Initialized the cookbook database.")

    with app.app_context():
        db = get_db()
        has_recipes_table = (
            db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='recipes'"
            ).fetchone()
            is not None
        )
        init_db(
            seed_tags=bool(app.config.get("SEED_TAGS", True)),
            seed_recipes=(
                not has_recipes_table and bool(app.config.get("SEED_RECIPES", True))
            ),
        )

    return app
