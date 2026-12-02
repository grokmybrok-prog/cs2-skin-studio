"""Rewrite legacy project statuses. Used by Alembic revision 0002."""

from __future__ import annotations

import json

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

from projects.statuses import LEGACY_STATUS_MAP, coerce_stored_status


def apply_status_migration(connection: Connection) -> None:
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    if "projects" not in tables:
        return
    columns = {column["name"] for column in inspector.get_columns("projects")}
    if "archived" not in columns:
        connection.execute(text("ALTER TABLE projects ADD COLUMN archived BOOLEAN NOT NULL DEFAULT 0"))
    has_archived_at = "archived_at" in columns or "archived_at" in {
        column["name"] for column in inspect(connection).get_columns("projects")
    }
    selected = "id, status, previous_status" + (", archived_at" if has_archived_at else "")
    rows = connection.execute(text(f"SELECT {selected} FROM projects")).mappings().all()
    for row in rows:
        status = row["status"]
        previous = row["previous_status"]
        archived_at = row["archived_at"] if has_archived_at else None
        was_archived = status == "archived" or archived_at is not None and status == "archived"
        if status == "archived":
            new_status = coerce_stored_status(previous if previous and previous != "archived" else "draft")
            connection.execute(
                text("UPDATE projects SET status = :status, archived = 1, previous_status = :previous WHERE id = :id"),
                {"status": new_status, "previous": coerce_stored_status(previous) if previous else new_status, "id": row["id"]},
            )
            continue
        updates: dict[str, str] = {}
        if status in LEGACY_STATUS_MAP:
            updates["status"] = LEGACY_STATUS_MAP[status]
        if previous in LEGACY_STATUS_MAP:
            updates["previous"] = LEGACY_STATUS_MAP[previous]
        elif previous == "archived":
            updates["previous"] = "idea"
        if not updates:
            continue
        connection.execute(
            text(
                "UPDATE projects SET status = COALESCE(:status, status), previous_status = COALESCE(:previous, previous_status) WHERE id = :id"
            ),
            {"status": updates.get("status"), "previous": updates.get("previous"), "id": row["id"]},
        )
    if "project_versions" not in tables:
        return
    versions = connection.execute(text("SELECT id, snapshot FROM project_versions")).mappings().all()
    for version in versions:
        raw = version["snapshot"]
        if isinstance(raw, str):
            try:
                snapshot = json.loads(raw)
            except json.JSONDecodeError:
                continue
        elif isinstance(raw, dict):
            snapshot = dict(raw)
        else:
            continue
        if "status" not in snapshot:
            continue
        original = snapshot["status"]
        snapshot["status"] = coerce_stored_status(original if original != "archived" else "draft")
        if snapshot["status"] == original:
            continue
        connection.execute(
            text("UPDATE project_versions SET snapshot = :snapshot WHERE id = :id"),
            {"snapshot": json.dumps(snapshot, ensure_ascii=False), "id": version["id"]},
        )
