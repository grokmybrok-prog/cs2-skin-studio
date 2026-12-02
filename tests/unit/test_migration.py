"""Legacy status rows migrate onto section 24 without inventing verified or published."""

from sqlalchemy import create_engine, text

from projects.migrate import apply_status_migration


def test_legacy_status_migration():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE projects (id TEXT PRIMARY KEY, status TEXT, previous_status TEXT, archived_at TEXT)"
            )
        )
        connection.execute(text("CREATE TABLE project_versions (id TEXT PRIMARY KEY, snapshot TEXT)"))
        connection.execute(
            text("INSERT INTO projects (id, status, previous_status) VALUES (:id, :status, :previous)"),
            [
                {"id": "1", "status": "draft", "previous": None},
                {"id": "2", "status": "in_progress", "previous": None},
                {"id": "3", "status": "review", "previous": None},
                {"id": "4", "status": "error", "previous": None},
                {"id": "5", "status": "verified", "previous": None},
                {"id": "6", "status": "published", "previous": None},
                {"id": "7", "status": "archived", "previous": "draft"},
                {"id": "8", "status": "concept", "previous": None},
            ],
        )
        connection.execute(text("""INSERT INTO project_versions VALUES ('v', '{"status": "draft"}')"""))
        apply_status_migration(connection)
        rows = {
            row["id"]: (row["status"], row["archived"])
            for row in connection.execute(text("SELECT id, status, archived FROM projects")).mappings()
        }
        snapshot = connection.execute(text("SELECT snapshot FROM project_versions WHERE id = 'v'")).scalar_one()
    assert rows == {
        "1": ("idea", 0),
        "2": ("textures", 0),
        "3": ("ready_for_cs2", 0),
        "4": ("textures", 0),
        "5": ("verified", 0),
        "6": ("published", 0),
        "7": ("idea", 1),
        "8": ("concept", 0),
    }
    assert "idea" in snapshot
    assert "draft" not in snapshot
