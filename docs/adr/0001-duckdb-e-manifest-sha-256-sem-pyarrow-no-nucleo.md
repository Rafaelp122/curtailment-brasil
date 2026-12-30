# 0001 — DuckDB e manifest SHA-256 sem pyarrow no núcleo

- **Status:** `Accepted`
- **Data:** 2026-12-28 *(revisado pós-spike; criação original em 2026-12-26)*

## Contexto e Problema

A spike real de `2026-12-28` ([2026-12-28-ons-ccee-profiling.md](../spikes/2026-12-28-ons-ccee-profiling.md)) confirmou duas fontes públicas com comportamentos HTTP e formatos distintos:

- **ONS S3 (`ons-aws-prod-opendata`):** arquivos Parquet mensais (`210,1 MB` EOL + `38,0 MB` UFV) com suporte a `HEAD` (`200`), `If-None-Match` (`304`) e **`6/63` `ETag` multipart** (`<md5>-2`) no eólico — o `ETag` não equivale ao MD5 do conteúdo. Além disso, `60/60` EOL e `30/30` UFV até `2026-09` exibiram `LastModified = 2026-12-23`.
- **CCEE (`pda-download.ccee.org.br`):** arquivos CSV anuais (`1,02 MB` a `1,31 MB`) em **`utf-8`**, separador `;` e decimal **ponto** (`.`). O servidor responde **`HTTP 405` a `HEAD`** e o metadado `last_modified` do CKAN está defasado (`2026-06-09` em `pld_horario_2026`, embora o arquivo contenha dados até `2026-12-29`).

Precisamos manter `src/ingestion/` enxuto (`RNF-05`), garantir detecção confiável de revisões retroativas e evitar dependências duplicadas (`pandas`, `polars`, `pyarrow`) apenas para ler Parquet ou CSV.

## Motivadores (Decision Drivers)

- `RNF-01` (Custo `R$ 0/mês`), `RNF-03` (Confiabilidade, idempotência, quarentena) e `RNF-05` (Manutenção) em [04-ARCHITECTURE.md](../04-ARCHITECTURE.md).
- Guardrail de `AGENTS.md`: núcleo plano sem `pandas`, `polars` ou `pyarrow` diretos em `[project].dependencies`, sem `adapters/` e sem `StateStoreProtocol`.

## Opções Consideradas

- **Opção A (proposta):** `src/ingestion/` declara apenas `httpx` e `tenacity` + `manifest.jsonl` append-only com `SHA-256` local calculado no stream. No **ONS S3**, `HEAD` (`ETag` + `LastModified`) atua apenas como gatilho barato para evitar rebaixar `248 MB` inalterados; quando o download ocorre, `SHA-256` define a identidade real e detecta revisões (`audit_revisions`). Na **CCEE**, a ingestão ignora `HEAD` (`405`) e `last_modified` do CKAN, executa `GET` direto dos CSVs anuais (~`1 MB`) e compara `SHA-256` local. O **`DuckDB`** (usado por `dbt-duckdb` na camada Silver→Gold) valida Parquet e CSV nativamente, com `SQLFluff` no CI e `dbt snapshot` (`SCD Tipo 2`) sobre parâmetros ANEEL e revisões.
- **Opção B:** tornar `pyarrow`, `pandas` ou `polars` obrigatórios no núcleo Python, persistir estado em `SQLite` e `JSON` simultaneamente e usar `ETag` HTTP ou `last_modified` do CKAN como critério único de skip em ambas as fontes.

## Decisão e Justificativa

Propomos **Opção A**, porque:

1. Elimina `pandas`, `polars` e `pyarrow` como dependências diretas de ingestão e análise — `DuckDB` lê Parquet e CSV (`utf-8`, `;`, decimal `.`) nativamente e executa `dbt-duckdb` no mesmo motor.
2. Evita falsos skips na CCEE (onde `last_modified` do CKAN mentiu em 6 meses) e falsos conflitos no ONS (onde `ETag` multipart `-2` não corresponde a hash puro).
3. Substitui dois stores redundantes (`SQLite` + `JSON`) por um único log append-only (`manifest.jsonl`) com trilha de auditoria e detecção de revisões (`audit_revisions`).

## Consequências

- **Boas:** menor superfície de dependências diretas; funciona em runner efêmero do GitHub Actions carregando apenas `manifest.jsonl` da Release anterior; reexecução no ONS evita transferir `248 MB` via `HEAD`/`304`; CCEE captura atualizações diárias com ~`1 MB` por ano; trilha imutável de `SHA-256`.
- **Ruins / Trade-offs:** `dbt-duckdb` ainda pode trazer dependências transitivas no `uv.lock` (geridas pelo `uv`, nunca importadas por `src/ingestion/`); `manifest.jsonl` exige concorrência `1` na escrita local; validar conteúdo Parquet em `storage.py` requer `duckdb` disponível no ambiente analítico.

## Como Verificar (Confirmation)

- Inspecionar `[project].dependencies` em `pyproject.toml`: apenas `httpx` e `tenacity` no núcleo de ingestão (zero `pandas`, `polars` ou `pyarrow` diretos).
- Teste `test_ons_etag_change_same_sha256_skips_revision`: `ETag` multipart diferente (`abc-2` vs `xyz-3`) com mesmo `SHA-256` não gera revisão espúria em `audit_revisions`.
- Teste `test_ccee_skips_head_and_detects_change_by_sha256`: garante que a coleta da CCEE nunca dispara `HEAD`, ignora `last_modified` defasado do CKAN e detecta revisão somente quando `SHA-256` muda.

## Nota de Atualização (2026-12-29)

- Os testes de verificação listados em *Como Verificar* correspondem em `tests/test_ingestion.py` a `test_ons_head_skip_and_etag_change_same_sha256_skips_revision` e `test_br03_and_br08_ccee_skips_head_and_detects_change_by_sha256`.
- O `dbt snapshot` (`SCD Tipo 2`) da v1 aplica-se apenas a `snap_pld_limites_aneel` (seed ANEEL); `audit_revisions.jsonl` já é log append-only imutável.

## Nota de Atualização (2026-12-30)

- No smoke real em GitHub Actions (`run 52681966641`), o `ONS S3` baixou `96/96` arquivos (`63` EOL + `33` UFV) sem erro em `~21 s`, mas `dadosabertos.ccee.org.br` e `pda-download.ccee.org.br` retornaram `HTTP/2 403` da Akamai CDN (`akamai-grn`) para clientes HTTP não-navegador tanto no runner quanto localmente (mesmo em `/robots.txt` e `/dataset/pld_horario`).
- Sem contornar WAF nem fazer *spoofing*, a ingestão de `ccee_pld` passou a consumir os **arquivos originais `.csv.gz` da CCEE** espelhados em Releases públicas de [`asymptora/dados`](https://github.com/asymptora/dados) (`MIT` / `CC BY 4.0`, via `estado/ccee.json`), com allowlist restrita (`raw.githubusercontent.com`, `github.com`, `release-assets.githubusercontent.com`, `objects.githubusercontent.com`), descompressão limitada a `max_bytes` (`gunzip_bounded`) e conferência obrigatória do `SHA-256` descomprimido contra `estado/ccee.json` antes da validação `DuckDB`.
- O `src/ingestion/` passou de `696` para `742` linhas para acomodar a descompressão `gzip` limitada e a verificação do hash do espelho (sem alterar a arquitetura plana).
