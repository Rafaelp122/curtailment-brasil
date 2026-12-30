"""Testes offline da ingestão (BR-01..BR-08, ADR 0001 e runner efêmero)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from ingestion.cli import main as cli_main
from ingestion.config import DATASET_SPECS
from ingestion.http import (
    InvalidPayloadError,
    PortalUnavailableError,
    SafeHttpClient,
    SecurityValidationError,
    validate_url,
)
from ingestion.manifest import latest_committed
from ingestion.sources import CCEE_MIRROR_STATE, CCEE_RELEASE_BASE, ONS_S3_BASE, sync_sources
from ingestion.storage import (
    ValidationResult,
    gunzip_bounded,
    resolve_safe_path,
    validate_with_duckdb,
)
from tests.factories.ingestion import (
    make_ccee_csv,
    make_ccee_gz_entry,
    make_ccee_mirror_json,
    make_ons_parquet,
    make_s3_list_xml,
    make_settings,
)

PUBLIC_RESOLVER = lambda _host: ["93.184.216.34"]  # noqa: E731
FIXTURES_DIR = Path(__file__).parent / "fixtures"
ONS_KEY = "dataset/restricao_coff_eolica_tm/RESTRICAO_COFF_EOLICA_2025_08.parquet"
ONS_KEY_2 = "dataset/restricao_coff_eolica_tm/RESTRICAO_COFF_EOLICA_2025_09.parquet"
ONS_URL = f"{ONS_S3_BASE}/{ONS_KEY}"
CCEE_URL = f"{CCEE_RELEASE_BASE}/dados-2026-12/pld_horario_2026.v1.csv.gz"
ONS_XML_PAGE_1 = make_s3_list_xml([ONS_KEY])


def _mirror_for(raw_bytes: bytes, *, sha256: str | None = None) -> tuple[bytes, bytes]:
    gz_bytes, meta = make_ccee_gz_entry(
        raw_bytes, anexo="pld_horario_2026.v1.csv.gz", sha256=sha256,
    )
    return gz_bytes, make_ccee_mirror_json({
        "pld_historico_semanal_2001_2020": meta,
        "pld_horario_2026": meta,
    })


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
        return_value=httpx.Response(
            302, headers={"Location": "http://169.254.169.254/latest/meta-data/"}
        )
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
    settings = make_settings(tmp_path)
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
        assert get_route.call_count == 2
        assert not (tmp_path / "audit_revisions.jsonl").exists()

        # 4ª execução: ETag novo foi absorvido -> volta a pular apenas com HEAD (sem re-download)
        fourth = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
        assert fourth[0].status == "skipped"
        assert get_route.call_count == 2


@respx.mock
def test_ons_revised_and_force_refresh(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    respx.get(f"{ONS_S3_BASE}/").mock(return_value=httpx.Response(200, content=ONS_XML_PAGE_1))
    get_route = respx.get(ONS_URL).mock(
        return_value=httpx.Response(
            200, content=b"V1", headers={"ETag": '"e1"', "Last-Modified": "Mon, 01 Dec 2026 GMT"}
        )
    )
    respx.head(ONS_URL).mock(
        return_value=httpx.Response(
            200, headers={"ETag": '"e2"', "Last-Modified": "Tue, 02 Dec 2026 GMT"}
        )
    )
    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        r1 = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
        assert r1[0].status == "ok"

        get_route.mock(
            return_value=httpx.Response(
                200,
                content=b"V2",
                headers={"ETag": '"e2"', "Last-Modified": "Tue, 02 Dec 2026 GMT"},
            )
        )
        r2 = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
        assert r2[0].status == "revised"
        assert (tmp_path / "audit_revisions.jsonl").is_file()

        r3 = sync_sources(
            http, settings, sources=("ons_eol",), force_refresh=True, validator=_ok_validator
        )
        assert r3[0].status == "ok"
        assert get_route.call_count == 3


@respx.mock
def test_ephemeral_runner_materializes_missing_raw_files(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    gz_bytes, mirror_json = _mirror_for(b"CCEE_BYTES")
    respx.get(f"{ONS_S3_BASE}/").mock(return_value=httpx.Response(200, content=ONS_XML_PAGE_1))
    respx.get(ONS_URL).mock(
        return_value=httpx.Response(
            200,
            content=b"ONS_BYTES",
            headers={"ETag": '"e1"', "Last-Modified": "Wed, 23 Dec 2026 GMT"},
        )
    )
    respx.get(CCEE_MIRROR_STATE).mock(return_value=httpx.Response(200, content=mirror_json))
    respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=gz_bytes))

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        sync_sources(http, settings, validator=_ok_validator)

        ons_file = tmp_path / "raw/ons_eol/2025-08/RESTRICAO_COFF_EOLICA_2025_08.parquet"
        ccee_file = tmp_path / "raw/ccee_pld/2026/pld_horario_2026.csv"
        ons_file.unlink()
        ccee_file.unlink()

        rerun = sync_sources(http, settings, validator=_ok_validator)
        assert [e.status for e in rerun] == ["skipped", "skipped"]
        assert ons_file.read_bytes() == b"ONS_BYTES"
        assert ccee_file.read_bytes() == b"CCEE_BYTES"
        assert not (tmp_path / "audit_revisions.jsonl").exists()


@respx.mock
def test_br03_and_br08_ccee_skips_head_and_detects_change_by_sha256(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    gz_v1, mirror_v1 = _mirror_for(b"v1")
    mirror_route = respx.get(CCEE_MIRROR_STATE).mock(
        return_value=httpx.Response(200, content=mirror_v1)
    )
    head_route = respx.head(CCEE_URL).mock(return_value=httpx.Response(405))
    csv_route = respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=gz_v1))

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        r1 = sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
        assert r1[0].status == "ok"
        assert r1[0].source_url == CCEE_URL

        gz_v2, mirror_v2 = _mirror_for(b"v2")
        mirror_route.mock(return_value=httpx.Response(200, content=mirror_v2))
        csv_route.mock(return_value=httpx.Response(200, content=gz_v2))
        r2 = sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
        assert r2[0].status == "revised"
        assert head_route.call_count == 0

        rev_lines = (tmp_path / "audit_revisions.jsonl").read_text().splitlines()
        revs = [json.loads(line) for line in rev_lines]
        assert len(revs) == 1
        assert revs[0]["previous_sha256"] != revs[0]["new_sha256"]


@respx.mock
def test_br04_and_br06_html_200_quarantined_and_keeps_good_file(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    gz_good, mirror_good = _mirror_for(b"GOOD_CSV")
    respx.get(CCEE_MIRROR_STATE).mock(return_value=httpx.Response(200, content=mirror_good))
    csv_route = respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=gz_good))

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
def test_ccee_mirror_sha_mismatch_and_gzip_bomb_blocked(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    gz_bytes, bad_mirror = _mirror_for(b"REAL_CSV", sha256="f" * 64)
    respx.get(CCEE_MIRROR_STATE).mock(return_value=httpx.Response(200, content=bad_mirror))
    respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=gz_bytes))
    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        r = sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)
    assert r[0].status == "quarantined"

    gz_big, _ = make_ccee_gz_entry(b"A" * 1024)
    gz_file = tmp_path / "bomb.csv.gz"
    gz_file.write_bytes(gz_big)
    out_file = tmp_path / "bomb.csv"
    with pytest.raises(InvalidPayloadError, match="max_bytes"):
        gunzip_bounded(gz_file, out_file, max_bytes=128)
    assert not out_file.exists()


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
def test_retry_after_on_429_and_exhaustion() -> None:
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


@respx.mock
def test_s3_pagination_and_duplicate_competencia_rejected(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    p1 = make_s3_list_xml([ONS_KEY], truncated=True, next_token="tok2")
    p2 = make_s3_list_xml([ONS_KEY_2])
    respx.get(f"{ONS_S3_BASE}/").mock(
        side_effect=[httpx.Response(200, content=p1), httpx.Response(200, content=p2)]
    )
    respx.get(ONS_URL).mock(return_value=httpx.Response(200, content=b"A"))
    respx.get(f"{ONS_S3_BASE}/{ONS_KEY_2}").mock(return_value=httpx.Response(200, content=b"B"))

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        res = sync_sources(http, settings, sources=("ons_eol",), validator=_ok_validator)
    assert [e.competencia for e in res] == ["2025-08", "2025-09"]

    bad_mirror = make_ccee_mirror_json({
        "pld_horario_2026": {
            "release": "../evil",
            "anexo": "pld_horario_2026.abc.csv.gz",
            "sha256": "a" * 64,
        },
    })
    respx.get(CCEE_MIRROR_STATE).mock(return_value=httpx.Response(200, content=bad_mirror))
    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        with pytest.raises(InvalidPayloadError, match="inválida"):
            sync_sources(http, settings, sources=("ccee_pld",), validator=_ok_validator)


@respx.mock
def test_sync_with_real_duckdb_validator_and_static_fixture(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    ons_pq = make_ons_parquet(tmp_path / "src_ons.parquet")
    ccee_bytes = (FIXTURES_DIR / "pld_horario_sample.csv").read_bytes()
    gz_bytes, mirror_json = _mirror_for(ccee_bytes)
    respx.get(f"{ONS_S3_BASE}/").mock(return_value=httpx.Response(200, content=ONS_XML_PAGE_1))
    respx.get(ONS_URL).mock(return_value=httpx.Response(200, content=ons_pq.read_bytes()))
    respx.get(CCEE_MIRROR_STATE).mock(return_value=httpx.Response(200, content=mirror_json))
    respx.get(CCEE_URL).mock(return_value=httpx.Response(200, content=gz_bytes))

    with httpx.Client() as raw:
        http = SafeHttpClient(raw, resolver=PUBLIC_RESOLVER, sleep_fn=lambda _s: None)
        res = sync_sources(http, settings)
    assert [(e.source, e.status, e.row_count) for e in res] == [
        ("ons_eol", "ok", 1),
        ("ccee_pld", "ok", 5),
    ]


def test_duckdb_validation_allowlist_types_empty_and_domain(tmp_path: Path) -> None:
    good_pq = make_ons_parquet(tmp_path / "good.parquet")
    extra_pq = make_ons_parquet(tmp_path / "extra.parquet", extra_col=True)
    empty_pq = make_ons_parquet(tmp_path / "empty.parquet", empty=True)
    bad_type_pq = make_ons_parquet(
        tmp_path / "bad_type.parquet", overrides={"val_geracao": "'abc'"},
    )

    assert validate_with_duckdb(good_pq, DATASET_SPECS["ons_eol"]).row_count == 1
    with pytest.raises(InvalidPayloadError, match="extra_col"):
        validate_with_duckdb(extra_pq, DATASET_SPECS["ons_eol"])
    with pytest.raises(InvalidPayloadError, match="vazio"):
        validate_with_duckdb(empty_pq, DATASET_SPECS["ons_eol"])
    with pytest.raises(InvalidPayloadError, match="Tipo inválido"):
        validate_with_duckdb(bad_type_pq, DATASET_SPECS["ons_eol"])

    good_csv = tmp_path / "pld.csv"
    good_csv.write_bytes(make_ccee_csv())
    assert validate_with_duckdb(good_csv, DATASET_SPECS["ccee_pld"]).row_count == 1

    bad_hora = tmp_path / "bad_hora.csv"
    bad_hora.write_bytes(make_ccee_csv([
        {
            "MES_REFERENCIA": "202508",
            "SUBMERCADO": "NORDESTE",
            "PERIODO_COMERCIALIZACAO": "1",
            "DIA": "01",
            "HORA": "99",
            "PLD_HORA": "306.74",
        }
    ]))
    with pytest.raises(InvalidPayloadError, match="Domínio inválido"):
        validate_with_duckdb(bad_hora, DATASET_SPECS["ccee_pld"])

    bad_pld = tmp_path / "bad_pld.csv"
    bad_pld.write_bytes(make_ccee_csv([
        {
            "MES_REFERENCIA": "202508",
            "SUBMERCADO": "NORDESTE",
            "PERIODO_COMERCIALIZACAO": "1",
            "DIA": "01",
            "HORA": "0",
            "PLD_HORA": "ABC",
        }
    ]))
    with pytest.raises(InvalidPayloadError, match="Domínio inválido"):
        validate_with_duckdb(bad_pld, DATASET_SPECS["ccee_pld"])


def test_manifest_tolerates_extra_fields(tmp_path: Path) -> None:
    manifest_p = tmp_path / "manifest.jsonl"
    manifest_p.write_text(
        json.dumps({
            "run_id": "r1",
            "source": "ons_eol",
            "competencia": "2025-08",
            "source_url": ONS_URL,
            "remote_etag": "e1",
            "remote_last_modified": "Wed, 23 Dec 2026 GMT",
            "local_sha256": "a" * 64,
            "row_count": 10,
            "schema_hash": "b" * 64,
            "status": "ok",
            "fetched_at_utc": "2026-12-28T00:00:00Z",
            "future_field": "ignored",
        }) + "\n",
        encoding="utf-8",
    )
    committed = latest_committed(manifest_p)
    assert committed[("ons_eol", "2025-08")].remote_etag == "e1"


def test_cli_includes_github_run_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_RUN_ID", "999")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    captured: dict[str, str | None] = {}

    def _fake_sync(*_args: object, **kwargs: object) -> list[object]:
        captured["run_id"] = kwargs.get("run_id")  # type: ignore[assignment]
        return []

    monkeypatch.setattr("ingestion.cli.sync_sources", _fake_sync)
    assert cli_main(["sync", "--source", "ccee_pld", "--data-dir", str(tmp_path)]) == 0
    assert captured["run_id"] == "gha-999-2"


def test_cli_invalid_args_returns_2() -> None:
    with pytest.raises(SystemExit) as exc:
        cli_main(["sync", "--source", "invalida"])
    assert exc.value.code == 2
