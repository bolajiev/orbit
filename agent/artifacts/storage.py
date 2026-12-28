"""Durable artifact storage restricted to the configured artifact directory."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from ..errors import ErrorCode, OrbitError

MAX_ARTIFACT_BYTES = 2 * 1024 * 1024


class ArtifactStorage:
    def __init__(self, artifact_dir: Path | str) -> None:
        self.base = Path(artifact_dir).expanduser().resolve()
        self.base.mkdir(parents=True, exist_ok=True)
        try:
            self.base.chmod(0o700)
        except OSError:
            pass

    def resolve(self, storage_path: str) -> Path:
        if not storage_path or "\x00" in storage_path:
            raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Invalid artifact path.")
        candidate = Path(storage_path)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Artifact path is outside approved storage.")
        if len(candidate.parts) != 1:
            raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Artifact path is outside approved storage.")
        resolved = (self.base / candidate).resolve()
        if not resolved.is_relative_to(self.base) or resolved == self.base:
            raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Artifact path is outside approved storage.")
        return resolved

    def write_text(self, filename: str, content: str) -> tuple[str, Path, int]:
        safe_name = Path(filename).name
        if safe_name != filename or not safe_name.endswith(".md"):
            raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Invalid artifact filename.")
        data = content.encode("utf-8")
        if len(data) > MAX_ARTIFACT_BYTES:
            raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Artifact exceeds the size limit.")
        target = self.resolve(safe_name)
        tmp_path: str | None = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".tmp-", suffix=".md", dir=str(self.base))
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, target)
            tmp_path = None
        except OSError as exc:
            raise OrbitError(
                ErrorCode.ARTIFACT_WRITE_FAILED,
                "Could not write the artifact to durable storage.",
                retryable=True,
            ) from exc
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        return safe_name, target, len(data)

    def read_text(self, storage_path: str, max_bytes: int = MAX_ARTIFACT_BYTES) -> str:
        path = self.resolve(storage_path)
        try:
            if not path.exists() or not path.is_file():
                raise OrbitError(ErrorCode.NOT_FOUND, "Artifact file is missing from storage.")
            if path.stat().st_size > max_bytes:
                raise OrbitError(ErrorCode.ARTIFACT_WRITE_FAILED, "Artifact is too large to display.")
            return path.read_text(encoding="utf-8")
        except OrbitError:
            raise
        except OSError as exc:
            raise OrbitError(ErrorCode.NOT_FOUND, "Artifact could not be read.") from exc

    def path_for(self, storage_path: str) -> Path:
        path = self.resolve(storage_path)
        if not path.exists():
            raise OrbitError(ErrorCode.NOT_FOUND, "Artifact file is missing from storage.")
        return path
