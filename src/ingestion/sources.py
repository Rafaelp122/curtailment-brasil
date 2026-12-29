"""Listagem ONS S3 (HEAD gatilho) e CCEE CKAN (GET direto) + orquestração."""

from __future__ import annotations

import json
import re
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlencode

from ingestion import manifest, storage
from ingestion.config import DATASET_SPECS, DatasetSpec, Settings, SourceName
from ingestion.http import InvalidPayloadError, SafeHttpClient

ONS_S3_BASE = "https://ons-aws-prod-opendata.s3.amazonaws.com"
CCEE_PACKAGE_SHOW = "https://dadosabertos.ccee.org.br/api/3/action/package_show"
S3_NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}


@dataclass(frozen=True, slots=True)
class RemoteResource:
    source: SourceName
    competencia: str
    url: str
    filename: str


def _unique_sorted(items: list[RemoteResource]) -> list[RemoteResource]:
    keys = [(r.source, r.competencia) for r in items]
    if len(keys) != len(set(keys)):
        raise InvalidPayloadError(f"Competência duplicada em {items[0].source}")
    return sorted(items, key=lambda r: r.competencia)


def list_ons_resources(client: SafeHttpClient, spec: DatasetSpec) -> list[RemoteResource]:
    pattern, items, token = re.compile(spec.filename_pattern), [], None
    while True:
        params = {"list-type": "2", "prefix": spec.prefix_or_slug}
        if token:
            params["continuation-token"] = token
        root = ET.fromstring(client.get_bytes(f"{ONS_S3_BASE}/?{urlencode(params)}"))
        for node in root.findall("s3:Contents", S3_NS):
            key = node.findtext("s3:Key", default="", namespaces=S3_NS)
            name = key.rsplit("/", 1)[-1]
            if m := pattern.search(name):
                comp = f"{m.group(1)}-{m.group(2)}"
                items.append(RemoteResource(spec.name, comp, f"{ONS_S3_BASE}/{key}", name))
        if root.findtext("s3:IsTruncated", default="false", namespaces=S3_NS) != "true":
            break
        token = root.findtext("s3:NextContinuationToken", default="", namespaces=S3_NS) or None
        if not token:
            break
    return _unique_sorted(items)


def list_ccee_resources(client: SafeHttpClient, spec: DatasetSpec) -> list[RemoteResource]:
    pattern = re.compile(spec.filename_pattern)
    payload = json.loads(client.get_bytes(f"{CCEE_PACKAGE_SHOW}?id={spec.prefix_or_slug}"))
    if not payload.get("success"):
        raise InvalidPayloadError(f"CKAN retornou success=false para {spec.prefix_or_slug}")
    items = [
        RemoteResource(spec.name, m.group(1), str(res["url"]), f"{res['name']}.csv")
        for res in payload.get("result", {}).get("resources", [])
        if str(res.get("format", "")).upper() == "CSV"
        and res.get("url")
        and (m := pattern.search(str(res.get("name", ""))))
    ]
    return _unique_sorted(items)


def sync_sources(
    client: SafeHttpClient,
    settings: Settings,
    *,
    sources: tuple[SourceName, ...] = ("ons_eol", "ons_ufv", "ccee_pld"),
    competencia: str | None = None,
    force_refresh: bool = False,
    run_id: str | None = None,
    validator: Callable[[Path, DatasetSpec], storage.ValidationResult] | None = None,
) -> list[manifest.ManifestEntry]:
    rid = run_id or f"run-{uuid.uuid4().hex[:12]}"
    manifest_p = storage.resolve_safe_path(settings.data_dir, "manifest.jsonl")
    revisions_p = storage.resolve_safe_path(settings.data_dir, "audit_revisions.jsonl")
    quarantine_d = storage.resolve_safe_path(settings.data_dir, "quarantine")
    committed = manifest.latest_committed(manifest_p)
    check_fn = validator or storage.validate_with_duckdb
    results: list[manifest.ManifestEntry] = []
    for src in sources:
        spec = DATASET_SPECS[src]
        lister = list_ons_resources if spec.portal == "ons" else list_ccee_resources
        for res in lister(client, spec):
            if competencia and res.competencia != competencia:
                continue
            prev = committed.get((res.source, res.competencia))
            final_p = storage.resolve_safe_path(
                settings.raw_dir, res.source, res.competencia, res.filename
            )
            if spec.portal == "ons" and not force_refresh and prev and final_p.is_file():
                etag, lm = client.head(res.url)
                if etag and lm and etag == prev.remote_etag and lm == prev.remote_last_modified:
                    entry = manifest.ManifestEntry(
                        rid, res.source, res.competencia, res.url, etag, lm, prev.local_sha256,
                        prev.row_count, prev.schema_hash, "skipped", manifest.utc_now_iso(),
                    )
                    manifest.append_manifest(manifest_p, entry)
                    results.append(entry)
                    continue
            tmp_p = final_p.with_suffix(f"{final_p.suffix}.tmp")
            try:
                dl = client.stream_to_file(res.url, tmp_p)
                val = check_fn(tmp_p, spec)
            except InvalidPayloadError:
                storage.quarantine_file(tmp_p, quarantine_d, res.source, res.competencia)
                entry = manifest.ManifestEntry(
                    rid, res.source, res.competencia, res.url, None, None,
                    None, None, None, "quarantined", manifest.utc_now_iso(),
                )
                manifest.append_manifest(manifest_p, entry)
                results.append(entry)
                continue
            etag, lm = (dl.etag, dl.last_modified) if spec.portal == "ons" else (None, None)
            if not force_refresh and prev is not None and dl.sha256 == prev.local_sha256:
                if final_p.is_file():
                    tmp_p.unlink(missing_ok=True)
                else:
                    storage.atomic_replace(tmp_p, final_p)
                status = "skipped"
            elif prev is not None and prev.local_sha256 and dl.sha256 != prev.local_sha256:
                storage.atomic_replace(tmp_p, final_p)
                status = "revised"
            else:
                storage.atomic_replace(tmp_p, final_p)
                status = "ok"
            entry = manifest.ManifestEntry(
                rid, res.source, res.competencia, dl.final_url, etag, lm,
                dl.sha256, val.row_count, val.schema_hash, status, manifest.utc_now_iso(),
            )
            if status in {"ok", "revised"}:
                committed[(res.source, res.competencia)] = entry
            elif status == "skipped" and prev is not None and (etag or lm):
                committed[(res.source, res.competencia)] = replace(
                    prev, remote_etag=etag or prev.remote_etag,
                    remote_last_modified=lm or prev.remote_last_modified,
                )
            if status == "revised" and prev is not None and prev.local_sha256:
                manifest.append_revision(revisions_p, manifest.RevisionEntry(
                    rid, res.source, res.competencia, prev.local_sha256, dl.sha256,
                    dl.final_url, etag, lm, entry.fetched_at_utc,
                ))
            manifest.append_manifest(manifest_p, entry)
            results.append(entry)
    return results
