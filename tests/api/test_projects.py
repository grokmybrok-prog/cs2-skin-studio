"""Project library: save, versions, archive, search, import, backup."""

import io
import json
import zipfile

from storage.png_swatch import solid_png


def _project(client, name="Нож тест", **extra):
    body = {"name": name, "description": "Черновик студии", "tags": ["тест"], "weapon_label": "user-label"}
    body.update(extra)
    response = client.post("/api/v1/projects", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_autosave_versions_and_restore(client):
    project = _project(client)
    listed = client.get(f"/api/v1/projects/{project['id']}/versions")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    changed = client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"description": "Вторая редакция", "autosave": True},
    )
    assert changed.status_code == 200
    versions = client.get(f"/api/v1/projects/{project['id']}/versions").json()
    assert len(versions) == 2

    same = client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"description": "Вторая редакция", "autosave": True},
    )
    assert same.status_code == 200
    assert len(client.get(f"/api/v1/projects/{project['id']}/versions").json()) == 2

    first = [row for row in versions if row["number"] == 1][0]
    restored = client.post(
        f"/api/v1/projects/{project['id']}/versions/{first['id']}/restore",
        json={"actor": "qa", "note": "откат"},
    )
    assert restored.status_code == 200
    assert restored.json()["description"] == "Черновик студии"
    assert restored.json()["status"] == "idea"
    assert restored.json()["status_label_ru"] == "Идея"


def test_verified_and_published_require_recorded_actions(client):
    project = _project(client)
    denied = client.patch(f"/api/v1/projects/{project['id']}", json={"status": "verified"})
    assert denied.status_code == 409
    denied_pub = client.patch(f"/api/v1/projects/{project['id']}", json={"status": "published"})
    assert denied_pub.status_code == 409

    early = client.post(
        f"/api/v1/projects/{project['id']}/publish",
        json={"actor": "qa", "note": "рано", "destination": "локальная заметка"},
    )
    assert early.status_code == 409

    verified = client.post(
        f"/api/v1/projects/{project['id']}/verify",
        json={"actor": "qa", "note": "смотрел превью", "evidence": "ручная проверка тестового ресурса"},
    )
    assert verified.status_code == 200
    assert verified.json()["status"] == "verified"
    published = client.post(
        f"/api/v1/projects/{project['id']}/publish",
        json={"actor": "qa", "note": "выложил сам", "destination": "заметка, не Steam"},
    )
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    actions = client.get(f"/api/v1/projects/{project['id']}/actions").json()
    kinds = {row["action"] for row in actions}
    assert {"verify", "publish"} <= kinds


def test_archive_restore_duplicate_search_and_groups(client):
    collection = client.post("/api/v1/collections", json={"name": "Ночные", "description": ""}).json()
    alpha = _project(client, name="Альфа", collection_id=collection["id"], favorite=True)
    beta = _project(client, name="Бета", tags=["другое"])
    found = client.get("/api/v1/projects", params={"q": "Альфа", "favorite": True, "tag": "тест"})
    assert found.status_code == 200
    assert [row["id"] for row in found.json()["items"]] == [alpha["id"]]

    grouped = client.get("/api/v1/projects", params={"group_by": "collection"}).json()
    assert grouped["groups"]
    names = {group["collection_name"] for group in grouped["groups"]}
    assert "Ночные" in names
    assert None in names

    archived = client.post(f"/api/v1/projects/{beta['id']}/archive", json={"actor": "qa", "note": "в архив"})
    assert archived.json()["status"] == "idea"
    assert archived.json()["archived"] is True
    blocked = client.patch(f"/api/v1/projects/{beta['id']}", json={"description": "нет"})
    assert blocked.status_code == 409
    restored = client.post(f"/api/v1/projects/{beta['id']}/restore", json={"actor": "qa", "note": "назад"})
    assert restored.json()["status"] == "idea"
    assert restored.json()["archived"] is False

    concept = client.post(
        f"/api/v1/projects/{alpha['id']}/concepts",
        json={"title": "Тестовый концепт", "prompt": "плоский цвет", "palette": ["#112233"], "test_resource": True},
    )
    assert concept.status_code == 201
    upload = client.post(
        f"/api/v1/projects/{alpha['id']}/assets",
        files={"file": ("swatch.png", solid_png(), "image/png")},
        data={"kind": "reference", "test_resource": "true"},
    )
    assert upload.status_code == 201, upload.text

    copy = client.post(f"/api/v1/projects/{alpha['id']}/duplicate", json={"actor": "qa", "note": "копия"})
    assert copy.status_code == 201
    copied = copy.json()
    assert copied["status"] == "idea"
    assert copied["name"].startswith("Копия — ")
    assert len(client.get(f"/api/v1/projects/{copied['id']}/concepts").json()) == 1
    assert len(client.get(f"/api/v1/projects/{copied['id']}/assets").json()) == 1


def test_import_export_backup_and_traversal(client):
    project = _project(client, name="Экспорт")
    client.post(
        f"/api/v1/projects/{project['id']}/concepts",
        json={"title": "Источник", "prompt": "только тест", "test_resource": True},
    )
    exported = client.get(f"/api/v1/projects/{project['id']}/export")
    assert exported.status_code == 200
    assert exported.content[:2] == b"PK"

    imported = client.post(
        "/api/v1/projects/import",
        params={"actor": "qa"},
        files={"file": ("sources.zip", exported.content, "application/zip")},
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["id"] != project["id"]
    assert imported.json()["name"] == "Экспорт"
    assert imported.json()["status"] == "idea"

    # A zip that claims verified must still come in as draft.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps({"format": "cs2ss-project-source", "version": 1, "label": "test", "game_injection": False}),
        )
        archive.writestr(
            "project.json",
            json.dumps({"name": "Не проверен", "description": "", "status": "verified", "tags": []}),
        )
    forced = client.post(
        "/api/v1/projects/import",
        params={"actor": "qa"},
        files={"file": ("forced.zip", buffer.getvalue(), "application/zip")},
    )
    assert forced.status_code == 201
    assert forced.json()["status"] == "idea"

    slipped = io.BytesIO()
    with zipfile.ZipFile(slipped, "w") as archive:
        archive.writestr("../evil.txt", "nope")
    rejected = client.post(
        "/api/v1/projects/import",
        params={"actor": "qa"},
        files={"file": ("bad.zip", slipped.getvalue(), "application/zip")},
    )
    assert rejected.status_code == 400

    blocked = client.post(
        f"/api/v1/projects/{project['id']}/assets",
        files={"file": ("weapon.mdl", b"not a model", "application/octet-stream")},
    )
    assert blocked.status_code == 400

    backup = client.post(f"/api/v1/projects/{project['id']}/backups", params={"note": "ручной"})
    assert backup.status_code == 201, backup.text
    restored = client.post(f"/api/v1/backups/{backup.json()['id']}/restore", params={"actor": "qa"})
    assert restored.status_code == 201
    assert restored.json()["name"] == "Экспорт"


def test_concepts_materials_editors_roundtrip(client):
    project = _project(client, name="Контент")
    material = client.post(
        f"/api/v1/projects/{project['id']}/materials",
        json={"name": "Тест", "shader": "studio_pbr_stub", "parameters": {"roughness": 0.4}, "test_resource": True},
    )
    assert material.status_code == 201, material.text
    charm = client.post(
        f"/api/v1/projects/{project['id']}/charms",
        json={"name": "Жетон", "tint": "#abcdef", "geometry": "test_token", "test_resource": True},
    )
    assert charm.status_code == 201, charm.text
    sticker = client.post(
        f"/api/v1/projects/{project['id']}/stickers",
        json={"name": "Метка", "slot": 1, "wear": 0.2, "test_resource": True},
    )
    assert sticker.status_code == 201
    editor = client.put(
        f"/api/v1/projects/{project['id']}/editors/texture",
        json={"document": {"strokes": [], "stub": True}},
    )
    assert editor.status_code == 200
    assert client.get(f"/api/v1/projects/{project['id']}/editors/texture").json()["kind"] == "texture"
    bad_geometry = client.post(
        f"/api/v1/projects/{project['id']}/charms",
        json={"name": "Чужой", "tint": "#abcdef", "geometry": "valve-mesh"},
    )
    assert bad_geometry.status_code == 422
