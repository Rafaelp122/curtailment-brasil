"""Cliente HTTP síncrono com guarda SSRF, anti-HTML-200, retry e streaming."""

from __future__ import annotations

import hashlib
import ipaddress
import random
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt

from ingestion.config import ALLOWED_HOSTS

RETRYABLE_STATUS: frozenset[int] = frozenset({429, 500, 502, 503, 504})
MAX_REDIRECTS = 5
MAX_RETRY_AFTER_S = 60.0


class SecurityValidationError(RuntimeError):
    """Bloqueio de esquema, host fora da allowlist ou IP não global (SSRF)."""


class InvalidPayloadError(RuntimeError):
    """Payload HTML falso, excesso de bytes ou schema divergente."""


class PortalUnavailableError(RuntimeError):
    """Portal indisponível após esgotar tentativas."""


class _RetryableHttpError(RuntimeError):
    def __init__(self, status_code: int, retry_after: str | None) -> None:
        super().__init__(f"HTTP {status_code}")
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class DownloadResult:
    final_url: str
    etag: str | None
    last_modified: str | None
    sha256: str
    size_bytes: int


def _resolve_host_ips(host: str) -> list[str]:
    return [str(info[4][0]) for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]


def validate_url(
    url: str,
    *,
    allowed_hosts: frozenset[str] = ALLOWED_HOSTS,
    resolver: Callable[[str], list[str]] = _resolve_host_ips,
) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise SecurityValidationError(f"URL recusada (exige https): {url}")
    host = parsed.hostname.lower()
    if host not in allowed_hosts:
        raise SecurityValidationError(f"Host fora da allowlist: {host}")
    try:
        ips = resolver(host)
    except OSError as exc:
        raise PortalUnavailableError(f"Falha DNS para {host}: {exc}") from exc
    if not ips:
        raise SecurityValidationError(f"Host sem IP resolvido: {host}")
    for raw_ip in ips:
        if not ipaddress.ip_address(raw_ip).is_global:
            raise SecurityValidationError(f"IP não global bloqueado ({host} -> {raw_ip})")


def _looks_like_html(content_type: str, head: bytes) -> bool:
    ctype = content_type.lower()
    sample = head.lstrip(b"\xef\xbb\xbf \t\r\n")[:32].lower()
    return ("text/html" in ctype or "application/xhtml" in ctype) or sample.startswith(
        (b"<!doctype html", b"<html")
    )


def _retry_delay(attempt: int, retry_after: str | None) -> float:
    if retry_after and retry_after.strip().isdigit():
        return min(float(retry_after.strip()), MAX_RETRY_AFTER_S)
    return min(2.0**attempt, 16.0) + random.uniform(0.0, 0.5)


class SafeHttpClient:
    """Wrapper sobre httpx.Client validando todo hop de redirect."""

    def __init__(
        self,
        client: httpx.Client,
        *,
        max_retries: int = 3,
        max_bytes: int = 50 * 1024 * 1024,
        resolver: Callable[[str], list[str]] = _resolve_host_ips,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._max_retries = max_retries
        self._max_bytes = max_bytes
        self._resolver = resolver
        self._sleep = sleep_fn

    def _wait(self, state: object) -> float:
        attempt = getattr(state, "attempt_number", 1) - 1
        outcome = getattr(state, "outcome", None)
        exc = outcome.exception() if outcome is not None else None
        return _retry_delay(
            attempt, exc.retry_after if isinstance(exc, _RetryableHttpError) else None
        )

    def _run[T](self, url: str, op: Callable[[], T]) -> T:
        try:
            for attempt in Retrying(
                stop=stop_after_attempt(self._max_retries + 1),
                retry=retry_if_exception_type((_RetryableHttpError, httpx.TransportError)),
                wait=self._wait,
                sleep=self._sleep,
                reraise=True,
            ):
                with attempt:
                    return op()
        except (_RetryableHttpError, httpx.TransportError) as exc:
            raise PortalUnavailableError(f"Falha de rede em {url}: {exc}") from exc
        except httpx.HTTPStatusError as exc:
            raise PortalUnavailableError(f"HTTP {exc.response.status_code} em {url}") from exc
        raise PortalUnavailableError(f"Portal indisponível após retries: {url}")

    def _request_hops(self, method: str, url: str) -> httpx.Response:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            validate_url(current, resolver=self._resolver)
            resp = self._client.request(method, current, follow_redirects=False)
            if resp.is_redirect and "location" in resp.headers:
                current = urljoin(current, resp.headers["location"])
                resp.close()
                continue
            if resp.status_code in RETRYABLE_STATUS:
                status, ra = resp.status_code, resp.headers.get("retry-after")
                resp.close()
                raise _RetryableHttpError(status, ra)
            resp.raise_for_status()
            return resp
        raise SecurityValidationError(f"Excesso de redirecionamentos a partir de {url}")

    def head(self, url: str) -> tuple[str | None, str | None]:
        resp = self._run(url, lambda: self._request_hops("HEAD", url))
        try:
            etag = resp.headers.get("etag")
            return (etag.strip('"') if etag else None), resp.headers.get("last-modified")
        finally:
            resp.close()

    def get_bytes(self, url: str) -> bytes:
        resp = self._run(url, lambda: self._request_hops("GET", url))
        try:
            return resp.read()
        finally:
            resp.close()

    def stream_to_file(self, url: str, tmp_path: Path) -> DownloadResult:
        def _op() -> DownloadResult:
            current = url
            for _ in range(MAX_REDIRECTS + 1):
                validate_url(current, resolver=self._resolver)
                with self._client.stream("GET", current, follow_redirects=False) as resp:
                    if resp.is_redirect and "location" in resp.headers:
                        current = urljoin(current, resp.headers["location"])
                        continue
                    if resp.status_code in RETRYABLE_STATUS:
                        raise _RetryableHttpError(resp.status_code, resp.headers.get("retry-after"))
                    resp.raise_for_status()
                    return self._write_stream(resp, tmp_path, current)
            raise SecurityValidationError(f"Excesso de redirects: {url}")

        return self._run(url, _op)

    def _write_stream(self, resp: httpx.Response, tmp_path: Path, url: str) -> DownloadResult:
        hasher, total, first = hashlib.sha256(), 0, b""
        ctype = resp.headers.get("content-type", "")
        tmp_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with tmp_path.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    if not first:
                        first = chunk
                        if _looks_like_html(ctype, first):
                            fh.write(chunk)
                            raise InvalidPayloadError(f"HTML 200 inesperado em {url}")
                    total += len(chunk)
                    if total > self._max_bytes:
                        raise InvalidPayloadError(f"Excedeu max_bytes={self._max_bytes}")
                    hasher.update(chunk)
                    fh.write(chunk)
        except InvalidPayloadError:
            if total > self._max_bytes:
                tmp_path.unlink(missing_ok=True)
            raise
        if not first and _looks_like_html(ctype, b""):
            raise InvalidPayloadError(f"HTML 200 vazio em {url}")
        etag = resp.headers.get("etag")
        return DownloadResult(
            url, etag.strip('"') if etag else None, resp.headers.get("last-modified"),
            hasher.hexdigest(), total,
        )
