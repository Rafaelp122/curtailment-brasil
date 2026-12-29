"""Persistência append-only de manifest.jsonl e audit_revisions.jsonl."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields, replace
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


_MANIFEST_FIELDS: frozenset[str] = frozenset(f.name for f in fields(ManifestEntry))


def latest_committed(manifest_path: Path) -> dict[tuple[str, str], ManifestEntry]:
    latest: dict[tuple[str, str], ManifestEntry] = {}
    if not manifest_path.is_file():
        return latest
    with manifest_path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            raw = json.loads(line)
            data = {k: v for k, v in raw.items() if k in _MANIFEST_FIELDS}
            if data.get("status") in {"ok", "revised"}:
                entry = ManifestEntry(**data)
                latest[(entry.source, entry.competencia)] = entry
            elif data.get("status") == "skipped":
                src, comp = data.get("source"), data.get("competencia")
                prev = latest.get((src, comp)) if isinstance(src, str) and isinstance(comp, str) \
                    else None
                etag, lm = data.get("remote_etag"), data.get("remote_last_modified")
                if prev and data.get("local_sha256") == prev.local_sha256 and (etag or lm):
                    latest[(prev.source, prev.competencia)] = replace(
                        prev, remote_etag=etag or prev.remote_etag,
                        remote_last_modified=lm or prev.remote_last_modified,
                    )
    return latest


def append_manifest(manifest_path: Path, entry: ManifestEntry) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")


def append_revision(revisions_path: Path, entry: RevisionEntry) -> None:
    revisions_path.parent.mkdir(parents=True, exist_ok=True)
    with revisions_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
