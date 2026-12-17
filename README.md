# Kitchen Ledger (Cookbook App)

A Python 3, Flask, and SQLite CRUD cookbook application with an expandable tag system.

## Features

- **Create, List, View, Modify, and Delete recipes**
- Each recipe stores:
  - Title
  - Dynamic ingredient list (with interactive prep check-off on the recipe view)
  - Preparation description
  - Multiple tags
- **Expandable tag list**: select existing tags or add new tags directly while creating or editing a recipe (via inline `+ Add Tag` button or comma-separated `new_tags` on form submit)
- **Search & tag filtering** on the recipe list page
- **JSON API endpoints** (`/api/recipes`, `/api/tags`) alongside the server-rendered frontend

## Setup & Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>.

The SQLite database is automatically created at `instance/cookbook.sqlite` on first startup.

## Running Tests

```bash
.venv/bin/pytest
```
