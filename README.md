# curtailment-brasil

*Open Data Product* para mensurar em base horária o impacto físico e financeiro do *curtailment* (`constrained-off`) renovável no Brasil — um caso real de **precificação dinâmica sob restrição de capacidade** ancorado em dados abertos oficiais (**ONS**, **CCEE** e **ANEEL**).

> **Status atual:** **Gates 1, 2 e 3 aprovados; Fatia 1 (`src/ingestion/`, PR #5) e Fatia 2 (`dbt-duckdb` Silver→Gold, `SCD2` ANEEL, 7 testes singulares e `SQLFluff`) implementadas; próxima etapa: Fatia 3 (GitHub Actions + Release).** Execute `just status` como fonte única de estado das etapas, ADRs, lacunas e contratos. Spike real versionada em [docs/spikes/2026-12-28-ons-ccee-profiling.md](./docs/spikes/2026-12-28-ons-ccee-profiling.md); execução oficial prevista em GitHub Actions + GitHub Releases.

## Retomada Rápida (`<= 10 min`, `RNF-05`)

```bash
uv sync --locked --extra analytics    # Python 3.12 (.python-version) + duckdb + dbt-duckdb
just verify                           # ruff, basedpyright, pytest, dbt build, sqlfluff, kit-test, status e check estrito
uv run curtailment-ingest sync --help # CLI de ingestão (ONS S3 + CCEE CKAN)
```

> **Nota sobre `gh` local (`v2.45.0`):** `gh issue view <n>` falha no GraphQL legado (`projectCards`). Use `gh issue view <n> --json number,title,body,state,labels` ou `gh api repos/Rafaelp122/curtailment-brasil/issues/<n>`.

## Testes: `tests/factories/` vs `tests/fixtures/`

- **`tests/factories/`** (`.py`, `stdlib` + `duckdb` para geração Parquet): builders dinâmicos para testes unitários e de borda no `pytest` (variam 1 campo por cenário).
- **`tests/fixtures/`** (`.csv`, `.parquet`, `.jsonl`): arquivos estáticos sintéticos no formato exato de disco para testes de integração e `dbt build` offline no CI.
- **`data/`** permanece 100% fora do Git (dados brutos, `manifest.jsonl`, `audit_revisions.jsonl` e `quarantine/`).

## Documentação (`solo-spec-kit` v0.5.1)

| Arquivo | Papel |
| --- | --- |
| [AGENTS.md](./AGENTS.md) | Regras, *hard stop* e guardrails sempre ativos |
| [PLAYBOOK.md](./PLAYBOOK.md) | Guia enxuto das 6 etapas e referências |
| [docs/01-VISION.md](./docs/01-VISION.md) | **Gate 1** — problema, motivações, metas, **Non-Goals** e riscos |
| [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) | Linguagem Ubíqua e limites regulatórios oficiais ANEEL (`2024–2026`) |
| [docs/03-ROADMAP.md](./docs/03-ROADMAP.md) | Espinha dorsal, linha de corte do MVP (v1) e Icebox |
| [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) | Arquitetura Medallion × `dbt`, RNFs e Runbook mínimo |
| [docs/adr/README.md](./docs/adr/README.md) | Índice das decisões arquiteturais (`0001`, `0002`) |
| [docs/data/bus-matrix.md](./docs/data/bus-matrix.md) | Matriz Bus, KPIs, STTMs e contratos `ODCS v3.2.0` |
| [docs/specs/ingestao-idempotente.md](./docs/specs/ingestao-idempotente.md) | Spec EARS/Gherkin da Fatia 1 (`P-01..P-05` respondidas pela spike) |
| [checklists/quality-gates.md](./checklists/quality-gates.md) | Guia binário dos Gates 1–6, EARS, redação e INVEST |

## Verificação Local

```bash
just verify                  # suíte completa (Python + dbt build + SQLFluff + solo_kit + --strict-prose --strict-open)
just status                  # fonte única: etapas, ADRs, P-XX, [ABERTO] e contratos
just kit-test                # testes do utilitário solo_kit (stdlib pura)
just check --strict-prose    # valida links, âncoras, comandos just, e/ou, ADRs, STTM e ODCS
```

## Licença

MIT — veja [LICENSE](./LICENSE).
