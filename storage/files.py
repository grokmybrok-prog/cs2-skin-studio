"""Path-traversal-safe local storage.

User-controlled paths never leave the storage root. Uploaded names are
sanitized, extensions are allow-listed, and image magic bytes are checked.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tga", ".json", ".txt"}
BLOCKED_EXTENSIONS = {
    ".exe",
    ".dll",
    ".bat",
    ".cmd",
    ".ps1",
    ".py",
    ".sh",
    ".so",
    ".mdl",
    ".vmdl",
    ".vmat",
    ".vtex",
    ".vtf",
    ".zip",
    ".7z",
}


class StorageError(Exception):
    code = "storage_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class PathTraversalError(StorageError):
    code = "path_traversal"


class UploadRejected(StorageError):
    code = "upload_rejected"


class TooLargeError(StorageError):
    code = "too_large"


def safe_relative(value: str) -> str:
    if not isinstance(value, str) or value.strip() == "":
        raise PathTraversalError("empty path")
    if "\x00" in value:
        raise PathTraversalError("null byte in path")
    normalized = value.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        raise PathTraversalError("absolute path")
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if any(part == ".." for part in parts):
        raise PathTraversalError("parent segment")
    if not parts:
        raise PathTraversalError("empty path")
    return "/".join(parts)


def sanitize_filename(name: str) -> str:
    base = Path(name.replace("\\", "/")).name
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    base = base.strip("._")[:120]
    if not base:
        base = "upload.bin"
    return base


def validate_upload(filename: str, data: bytes, *, trusted_archive: bool = False) -> str:
    safe = sanitize_filename(filename)
    ext = Path(safe).suffix.lower()
    if ext in BLOCKED_EXTENSIONS and not (trusted_archive and ext == ".zip"):
        raise UploadRejected(f"extension '{ext}' is not allowed")
    if not trusted_archive and ext not in ALLOWED_EXTENSIONS:
        raise UploadRejected(f"extension '{ext or 'none'}' is not allowed")
    if trusted_archive and ext not in ALLOWED_EXTENSIONS | {".zip"}:
        raise UploadRejected(f"extension '{ext or 'none'}' is not allowed")
    if data.startswith(b"MZ") or data.startswith(b"\x7fELF"):
        raise UploadRejected("executable content is not allowed")
    if ext == ".png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise UploadRejected("png contents do not match the file type")
    if ext in {".jpg", ".jpeg"} and not data.startswith(b"\xff\xd8\xff"):
        raise UploadRejected("jpeg contents do not match the file type")
    if ext == ".webp" and not (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        raise UploadRejected("webp contents do not match the file type")
    return safe


class FileStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, relative: str) -> Path:
        rel = safe_relative(relative)
        candidate = (self.root / rel).resolve()
        root = self.root.resolve()
        if candidate != root and root not in candidate.parents:
            raise PathTraversalError("path escapes storage root")
        return candidate

    def put(self, relative: str, data: bytes, *, max_bytes: int) -> str:
        if len(data) > max_bytes:
            raise TooLargeError(f"object is larger than {max_bytes} bytes")
        rel = safe_relative(relative)
        path = self._resolve(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(path, flags, 0o644)
        try:
            os.write(fd, data)
        finally:
            os.close(fd)
        return rel

    def get(self, relative: str) -> bytes:
        path = self._resolve(relative)
        if not path.is_file():
            raise StorageError("file not found")
        return path.read_bytes()

    def delete(self, relative: str) -> None:
        path = self._resolve(relative)
        if path.is_file():
            path.unlink()

    def delete_tree(self, relative: str) -> None:
        path = self._resolve(relative)
        if path == self.root.resolve():
            raise PathTraversalError("refusing to delete storage root")
        if path.exists():
            shutil.rmtree(path)
