"""Testes offline da Fatia 1 (src/ingestion/) cobrindo BR-01..BR-08 e ADR 0001."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import httpx
import pytest
import respx

from ingestion.cli import main as cli_main
from ingestion.config import DATASET_SPECS, ONS_ALLOWLIST_COLUMNS, Settings
from ingestion.http import (
    InvalidPayloadError,
    PortalUnavailableError,
    SafeHttpClient,
    SecurityValidationError,
    validate_url,
)
from ingestion.sources import CCEE_PACKAGE_SHOW, ONS_S3_BASE, sync_sources
from ingestion.storage import ValidationResult, resolve_safe_path, validate_with_duckdb

PUBLIC_RESOLVER = lambda _host: ["93.184.216.34"]  # noqa: E731

ONS_XML_PAGE_1 = b"""<?xml version="1.0" encoding="UTF-8"?>
<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <IsTruncated>false</IsTruncated>
  <Contents>
    <Key>dataset/restricao_coff_eolica_tm/RESTRICAO_COFF_EOLICA_2025_08.parquet</Key>
  </Contents>
</ListBucketResult>
"""

CCEE_PKG_JSON = json.dumps(
    {
        "success": True,
        "result": {
            "resources": [
                {
                    "name": "pld_historico_semanal_2001_2020",
                    "format": "CSV",
                    "url": "https://pda-download.ccee.org.br/old/content",
                },
                {
                    "name": "pld_horario_2026",
                    "format": "CSV",
                    "last_modified": "2026-06-09T16:37:15",
                    "url": "https://pda-download.ccee.org.br/2026/content",
                },
            ]
        },
    }
).encode()

ONS_URL = f"{ONS_S3_BASE}/dataset/restricao_coff_eolica_tm/RESTRICAO_COFF_EOLICA_2025_08.parquet"
CCEE_URL = "https://pda-download.ccee.org.br/2026/content"


def _make_settings(tmp_path: Path, max_bytes: int = 1024 * 1024) -> Settings:
    return Settings(data_dir=tmp_path, raw_dir=tmp_path / "raw", max_bytes=max_bytes)


def _ok_validator(_path: Path, _spec: object) -> ValidationResult:
    return ValidationResult(row_count=10, schema_hash="a" * 64)


def test_br01_blocks_non_https_disallowed_host_and_private_ip() -> None:
    with pytest.raises(SecurityValidationError):
        validate_url("http://ons-aws-prod-opendata.s3.amazonaws.com/x", resolver=PUBLIC_RESOLVER)
    with pytest.raises(SecurityValidationError):
        validate_url("https://evil.example.com/x", resolver=PUBLIC_RESOLVER)
    with pytest.raises(SecurityValidationError):
        validate_url(ONS_URL, resolver=lambda _h: ["169.254.169.254"])
    with pytest.raises(SecurityValidationError):
        validate_url(ONS_URL, resolver=lambda _h: ["127.0.0.1"])


@respx.mock
def test_br01_blocks_ssrf_redirect(tmp_path: Path) -> None:
    respx.get(ONS_URL).mock(
        return_value=httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})
    )
    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        with pytest.raises(SecurityValidationError):
            http.stream_to_file(ONS_URL, tmp_path / "f.tmp")


def test_path_traversal_blocked(tmp_path: Path) -> None:
    with pytest.raises(SecurityValidationError):
        resolve_safe_path(tmp_path / "raw", "..", "etc", "passwd")


@respx.mock
def test_ons_head_skip_and_etag_change_same_sha256_skips_revision(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    respx.get(f"{ONS_S3_BASE}/").mock(return_value=httpx.Response(200, content=ONS_XML_PAGE_1))
    get_route = respx.get(ONS_URL).mock(
        return_value=httpx.Response(
            200,
            content=b"PARQUET_BYTES_V1",
            headers={"ETag": '"abc-2"', "Last-Modified": "Wed, 23 Dec 2026 13:33:33 GMT"},
        )
    )
    head_route = respx.head(ONS_URL).mock(
        return_value=httpx.Response(
            200, headers={"ETag": '"abc-2"', "Last-Modified": "Wed, 23 Dec 2026 13:33:33 GMT"}
        )
    )

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        first = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
        assert first[0].status == "ok"
        assert get_route.call_count == 1

        # 2ª execução: HEAD igual -> pula sem chamar GET
        second = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
        assert second[0].status == "skipped"
        assert head_route.call_count == 1
        assert get_route.call_count == 1

        # 3ª execução: ETag multipart mudou, mas bytes são idênticos -> skipped sem revisão
        head_route.mock(
            return_value=httpx.Response(
                200, headers={"ETag": '"xyz-3"', "Last-Modified": "Thu, 24 Dec 2026 10:00:00 GMT"}
            )
        )
        get_route.mock(
            return_value=httpx.Response(
                200,
                content=b"PARQUET_BYTES_V1",
                headers={"ETag": '"xyz-3"', "Last-Modified": "Thu, 24 Dec 2026 10:00:00 GMT"},
            )
        )
        third = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
        assert third[0].status == "skipped"
        assert not (tmp_path / "audit_revisions.jsonl").exists()


@respx.mock
def test_br03_and_br08_ccee_skips_head_and_detects_change_by_sha256(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    respx.get(CCEE_PACKAGE_SHOW).mock(return_value=httpx.Response(200, content=CCEE_PKG_JSON))
    head_route = respx.head(CCEE_URL).mock(return_value=httpx.Response(405))
    csv_route = respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=b"v1"))

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        r1 = sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
        assert r1[0].status == "ok"

        csv_route.mock(return_value=httpx.Response(200, content=b"v2"))
        r2 = sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
        assert r2[0].status == "revised"
        assert head_route.call_count == 0

        rev_lines = (tmp_path / "audit_revisions.jsonl").read_text().splitlines()
        revs = [json.loads(line) for line in rev_lines]
        assert len(revs) == 1
        assert revs[0]["previous_sha256"] != revs[0]["new_sha256"]


@respx.mock
def test_br04_and_br06_html_200_quarantined_and_keeps_good_file(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    respx.get(CCEE_PACKAGE_SHOW).mock(return_value=httpx.Response(200, content=CCEE_PKG_JSON))
    csv_route = respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=b"GOOD_CSV"))

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
        good_file = tmp_path / "raw/ccee_pld/2026/pld_horario_2026.csv"
        assert good_file.read_bytes() == b"GOOD_CSV"

        csv_route.mock(
            return_value=httpx.Response(
                200, content=b"<html>Erro</html>", headers={"Content-Type": "text/html"}
            )
        )
        r2 = sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
        assert r2[0].status == "quarantined"
        assert good_file.read_bytes() == b"GOOD_CSV"
        assert list((tmp_path / "quarantine/ccee_pld").glob("2026-*"))


@respx.mock
def test_br05_max_bytes_aborts_and_removes_tmp(tmp_path: Path) -> None:
    respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=b"X" * 1024))
    tmp_file = tmp_path / "big.tmp"
    with httpx.Client() as raw:
        http = SafeHttpClient(
            raw, max_bytes=100, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None
        )
        with pytest.raises(InvalidPayloadError, match="max_bytes"):
            http.stream_to_file(CCEE_URL, tmp_file)
    assert not tmp_file.exists()


@respx.mock
def test_retry_after_on_429_and_exhaustion(tmp_path: Path) -> None:
    waits: list[float] = []
    route = respx.get(CCEE_URL).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "2"}),
            httpx.Response(200, content=b"ok"),
        ]
    )
    with httpx.Client() as raw:
        http = SafeHttpClient(raw, max_retries=2, resolver=PUBLIC_RESOLVER, sleep_fn=waits.append)
        assert http.get_bytes(CCEE_URL) == b"ok"
    assert route.call_count == 2
    assert waits == [2.0]

    respx.get(ONS_URL).mock(return_value=httpx.Response(503))
    with httpx.Client() as raw:
        http = SafeHttpClient(
            raw, max_retries=1, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None
        )
        with pytest.raises(PortalUnavailableError):
            http.get_bytes(ONS_URL)


def test_duckdb_validation_allowlist_parquet_and_csv(tmp_path: Path) -> None:
    con = duckdb.connect()
    cols_sql = ", ".join(f"'x' AS {c}" for c in ONS_ALLOWLIST_COLUMNS)
    good_pq = tmp_path / "good.parquet"
    bad_pq = tmp_path / "bad.parquet"
    con.execute(f"COPY (SELECT {cols_sql}) TO '{good_pq}' (FORMAT PARQUET)")
    con.execute(f"COPY (SELECT {cols_sql}, 'y' AS extra_col) TO '{bad_pq}' (FORMAT PARQUET)")
    con.close()

    res = validate_with_duckdb(good_pq, DATASET_SPECS["ons_eol"])
    assert res.row_count == 1
    assert len(res.schema_hash) == 64

    with pytest.raises(InvalidPayloadError, match="extra_col"):
        validate_with_duckdb(bad_pq, DATASET_SPECS["ons_eol"])

    good_csv = tmp_path / "pld.csv"
    good_csv.write_text(
        "MES_REFERENCIA;SUBMERCADO;PERIODO_COMERCIALIZACAO;DIA;HORA;PLD_HORA\n"
        "202508;NORDESTE;1;01;0;306.74\n",
        encoding="utf-8",
    )
    assert validate_with_duckdb(good_csv, DATASET_SPECS["ccee_pld"]).row_count == 1


def test_cli_invalid_args_returns_2() -> None:
    with pytest.raises(SystemExit) as exc:
        cli_main(["sync", "--source", "invalida"])
    assert exc.value.code == 2
