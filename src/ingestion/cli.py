"""CLI argparse para ingestão idempotente de ONS e CCEE."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import httpx

from ingestion.config import SourceName, load_settings
from ingestion.http import (
    InvalidPayloadError,
    PortalUnavailableError,
    SafeHttpClient,
    SecurityValidationError,
)
from ingestion.sources import sync_sources


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ingestão idempotente ONS S3 e CCEE CKAN.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sync_p = sub.add_parser("sync", help="Sincroniza recursos para data/raw e manifest.jsonl.")
    sync_p.add_argument(
        "--source", choices=("ons_eol", "ons_ufv", "ccee_pld", "all"), default="all"
    )
    sync_p.add_argument("--competencia", default=None, help="YYYY-MM (ONS) ou YYYY (CCEE).")
    sync_p.add_argument("--data-dir", type=Path, default=None)
    sync_p.add_argument("--force-refresh", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = load_settings(args.data_dir)
    selected: tuple[SourceName, ...] = (
        ("ons_eol", "ons_ufv", "ccee_pld") if args.source == "all" else (args.source,)
    )
    gid = os.getenv("GITHUB_RUN_ID")
    run_id = f"gha-{gid}-{os.getenv('GITHUB_RUN_ATTEMPT', '1')}" if gid else None
    try:
        with httpx.Client(timeout=settings.timeout_s) as raw_client:
            http = SafeHttpClient(
                raw_client, max_retries=settings.max_retries, max_bytes=settings.max_bytes
            )
            entries = sync_sources(
                http, settings, sources=selected, competencia=args.competencia,
                force_refresh=args.force_refresh, run_id=run_id,
            )
    except (SecurityValidationError, InvalidPayloadError, PortalUnavailableError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
    counts: dict[str, int] = {}
    for entry in entries:
        counts[entry.status] = counts.get(entry.status, 0) + 1
    print(f"Sync concluído: {len(entries)} recurso(s) {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
