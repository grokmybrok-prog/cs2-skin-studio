"""Project statuses from spec section 24, in that order.

Verified and published are privileged. A field update, autosave, import,
version restore, or Auto Studio run must not set them. Archive is an
operational flag, not one of these eight statuses. Failure stays on the job.
"""

from __future__ import annotations

# English slugs are the API values. Russian labels are the spec wording.
STATUS_ORDER = (
    "idea",
    "concept",
    "textures",
    "editing",
    "testing",
    "ready_for_cs2",
    "verified",
    "published",
)

STATUS_LABELS_RU = {
    "idea": "Идея",
    "concept": "Концепт",
    "textures": "Создание текстур",
    "editing": "Редактирование",
    "testing": "Тестирование",
    "ready_for_cs2": "Готов к проверке в CS2",
    "verified": "Проверен",
    "published": "Опубликован",
}

FREE_STATUSES = frozenset({"idea", "concept", "textures", "editing", "testing", "ready_for_cs2"})
PRIVILEGED_STATUSES = frozenset({"verified", "published"})
ALL_STATUSES = FREE_STATUSES | PRIVILEGED_STATUSES

# Previous backend values. None of these become verified or published.
LEGACY_STATUS_MAP = {
    "draft": "idea",
    "in_progress": "textures",
    "review": "ready_for_cs2",
    "error": "textures",
}


class StatusError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def assert_patch_status(target: str) -> None:
    if target in PRIVILEGED_STATUSES:
        raise StatusError(
            "privileged_status",
            f"Status '{target}' cannot be set by a field update. "
            "Record a real verify or publish action.",
        )
    if target not in FREE_STATUSES:
        raise StatusError("invalid_status", f"Unknown status '{target}'.")


def coerce_stored_status(status: str | None) -> str:
    """Map a stored or legacy slug onto a section 24 status. Never invents verified or published."""
    if status in LEGACY_STATUS_MAP:
        return LEGACY_STATUS_MAP[status]
    if status in ALL_STATUSES:
        return status
    return "idea"


def coerce_snapshot_status(status: str | None, *, current: str) -> str:
    """Version restore keeps privileged status only when the project already has it."""
    requested = coerce_stored_status(status)
    if requested in PRIVILEGED_STATUSES and current not in PRIVILEGED_STATUSES:
        return "ready_for_cs2"
    return requested
