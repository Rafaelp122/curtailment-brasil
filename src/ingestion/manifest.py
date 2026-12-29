"""Persistência append-only de manifest.jsonl e audit_revisions.jsonl."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    run_id: str
    source: str
    competencia: str
    source_url: str
    remote_etag: str | None
    remote_last_modified: str | None
    local_sha256: str | None
    row_count: int | None
    schema_hash: str | None
    status: str
    fetched_at_utc: str


@dataclass(frozen=True, slots=True)
class RevisionEntry:
    run_id: str
    source: str
    competencia: str
    previous_sha256: str
    new_sha256: str
    source_url: str
    remote_etag: str | None
    remote_last_modified: str | None
    detected_at_utc: str


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def latest_committed(manifest_path: Path) -> dict[tuple[str, str], ManifestEntry]:
    latest: dict[tuple[str, str], ManifestEntry] = {}
    if not manifest_path.is_file():
        return latest
    with manifest_path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            data = json.loads(line)
            if data.get("status") in {"ok", "revised"}:
                entry = ManifestEntry(**data)
                latest[(entry.source, entry.competencia)] = entry
    return latest


def append_manifest(manifest_path: Path, entry: ManifestEntry) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")


def append_revision(revisions_path: Path, entry: RevisionEntry) -> None:
    revisions_path.parent.mkdir(parents=True, exist_ok=True)
    with revisions_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
