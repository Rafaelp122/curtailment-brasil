# curtailment-brasil

*Open Data Product* horário para mensurar o impacto físico e financeiro do *curtailment* (`constrained-off`) renovável no Brasil — um caso real de **precificação dinâmica sob restrição de capacidade** ancorado em dados públicos (**ONS**, **CCEE** e limites **ANEEL**).

**Snapshot publicado:** [`data-v2026-12-30`](https://github.com/Rafaelp122/curtailment-brasil/releases/tag/data-v2026-12-30) · **Relatório completo:** [analysis/README.md](./analysis/README.md) · **Execução em nuvem:** `GitHub Actions` (`R$ 0/mês`, `1m11s`, `102` recursos, `8,82 mi` linhas horárias).

## Em 60 segundos: o que os dados reais mostram

Avaliar *curtailment* multiplicando volume total pelo PLD médio simples **superestimou a exposição marginal em `+R$ 3,60 bilhões` (`+55,0%`)** na janela *dual-source* (`2024-04` a `2026-12-28`):

| Janela `dual_source` (`2024-04`–`2026-12-28`) | Corte (TWh) | Taxa (%) | PLD Simples | PLD Cortado | Exposição Real (`V_real`) | Média Simples (`V_unif`) | Erro de Perfil (`V_unif - V_real`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Eólica (`EOL`)** | 43,632 | 12,64% | R$ 180,13/MWh | R$ 118,84/MWh | R$ 5.185,01 mi | R$ 7.529,88 mi | **+R$ 2.344,87 mi (+45,2%)** |
| **Solar (`UFV`)** | 15,922 | 14,86% | R$ 175,07/MWh | R$ 85,59/MWh | R$ 1.362,84 mi | R$ 2.622,45 mi | **+R$ 1.259,62 mi (+92,4%)** |
| **Total (`dual_source`)** | **59,554** | — | — | **R$ 109,95/MWh** | **R$ 6.547,85 mi** | **R$ 10.152,33 mi** | **+R$ 3.604,48 mi (+55,0%)** |

- **Achado 1 (contra-intuitivo):** a hipótese inicial de que apenas a solar sofreria superestimação foi refutada pelos dados — **o corte eólico também concentra no vale do meio-dia** (`4.573,9 MWh/h` às `10h` vs `1.128,3 MWh/h` às `21h` BRT), dando `eps_perfil_rs > 0` em **`109/118`** recortes `EOL` (`0` negativos) e **`61/66`** recortes `UFV`.
- **Achado 2 (volume ≠ caixa):** na mesma janela, **Confiabilidade (`CNF`, `28,96%` do volume, `R$ 168,85/MWh`) gerou mais exposição em `R$` (`R$ 2.912,12 mi`)** do que **Razão Energética (`ENE`, `60,13%` do volume, `R$ 79,88/MWh`, `R$ 2.860,43 mi`)**.
- **Evolução anual (centralizada, com PLD):** `0,013 TWh` (`2021`, out–dez) → `0,165` (`2022`) → `1,654` (`2023`) → `6,740` (`2024`) → `23,538` (`2025`) → **`29,450 TWh` (`2026` até `28/12`, `72,4%` `ENE`)**.
- **Tese transferível:** em qualquer problema de **precificação dinâmica sob restrição de capacidade**, o erro entre média simples e valoração horária real vale exatamente `-N * COVAR_POP(C_h, P_h)` — ignorar a covariância distorce decisões financeiras e regulatórias em bilhões.

> **Escopo e limites explícitos:** `v_real_rs` / `valor_estimado_rs` representam **exposição marginal bruta ao PLD horário** (não equivalem a ressarcimento oficial `ESS` da CCEE, franquias da `REN 1.030/2022` nem contratos bilaterais). Cobre geração centralizada (`Conjuntos`, `TIPO I`, `TIPO II-B`, `TIPO II-C`; fora `Tipo III` e `MMGD`). Lacunas de telemetria (`328.048` slots de 30 min em `dual_source`) ficam preservadas como `NULL` na Silver (limite inferior apurado).

## Arquitetura

```mermaid
flowchart LR
    ONS["ONS S3 (96 Parquets, HEAD+ETag)"] --> ING["src/ingestion (SSRF-safe + SHA-256)"]
    CCEE["CCEE via asymptora/dados (6 .csv.gz, CC BY 4.0)"] --> ING
    ING --> RAW["Bronze: data/raw + manifest.jsonl"]
    RAW --> VER["verify-raw (SHA-256 + quarentena)"]
    SEED["Seed ANEEL (2024-2026, SCD2)"] --> DBT["DuckDB + dbt-duckdb (Silver -> Gold + 7 invariantes)"]
    VER --> DBT
    DBT --> REL["GitHub Release data-v2026-12-30 (Parquet ZSTD + SHA256SUMS)"]
    REL --> AN["analysis/README.md"]
```

- **Proveniência da CCEE:** devido ao bloqueio `HTTP/2 403` da Akamai CDN em `dadosabertos.ccee.org.br` para clientes HTTP não-navegador (ver [ADR 0001](./docs/adr/0001-duckdb-e-manifest-sha-256-sem-pyarrow-no-nucleo.md)), a coleta consome os **arquivos originais `.csv.gz` da CCEE** espelhados em Releases públicas de [`asymptora/dados`](https://github.com/asymptora/dados) (`MIT` / `CC BY 4.0`), com descompressão limitada a `max_bytes` e conferência obrigatória de `SHA-256`.

## Consumir a Release ou Reproduzir (`<= 10 min`, `RNF-05`)

```bash
# Consumir o snapshot publicado (Parquet ZSTD + checksums)
gh release download data-v2026-12-30 --dir /tmp/curtailment-data-v2026-12-30
(cd /tmp/curtailment-data-v2026-12-30 && sha256sum -c SHA256SUMS.txt)

# Rodar a suíte offline local (Python 3.12 via .python-version)
uv sync --locked --extra analytics    # duckdb + dbt-duckdb
just verify                           # ruff, basedpyright, pytest, dbt build, sqlfluff, solo_kit e check estrito
uv run curtailment-ingest sync --help # CLI de ingestão
```

> **Nota sobre `gh` local (`v2.45.0`):** `gh issue view <n>` falha no GraphQL legado (`projectCards`). Use `gh issue view <n> --json number,title,body,state,labels` ou `gh api repos/Rafaelp122/curtailment-brasil/issues/<n>`.

## Testes: `tests/factories/` vs `tests/fixtures/`

- **`tests/factories/`** (`.py`, `stdlib` + `duckdb` para geração Parquet): builders dinâmicos para testes unitários e de borda no `pytest` (variam 1 campo por cenário).
- **`tests/fixtures/`** (`.csv`, `.parquet`, `.jsonl`): arquivos estáticos sintéticos no formato exato de disco para testes de integração e `dbt build` offline no CI.
- **`data/`** permanece 100% fora do Git (dados brutos, `manifest.jsonl`, `audit_revisions.jsonl` e `quarantine/`).

## Documentação (`solo-spec-kit` v0.5.1)

| Arquivo | Papel |
| --- | --- |
| [analysis/README.md](./analysis/README.md) | Relatório analítico completo gerado da Release `data-v2026-12-30` |
| [docs/01-VISION.md](./docs/01-VISION.md) | **Gate 1** — problema, critérios de sucesso, **Non-Goals** e riscos |
| [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) | Linguagem Ubíqua e limites regulatórios oficiais ANEEL (`2024–2026`) |
| [docs/03-ROADMAP.md](./docs/03-ROADMAP.md) | Espinha dorsal, corte do MVP (v1 — 3 fatias) e Icebox |
| [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) | Arquitetura Medallion × `dbt`, RNFs e Runbook operacional |
| [docs/adr/README.md](./docs/adr/README.md) | Decisões arquiteturais (`0001`, `0002`, *append-only*) |
| [docs/data/bus-matrix.md](./docs/data/bus-matrix.md) | Matriz Bus, KPIs, STTMs e contratos `ODCS v3.2.0` (`active=4`) |
| [docs/specs/ingestao-idempotente.md](./docs/specs/ingestao-idempotente.md) | Spec EARS/Gherkin da Fatia 1 |
| [docs/spikes/2026-12-28-ons-ccee-profiling.md](./docs/spikes/2026-12-28-ons-ccee-profiling.md) | Evidência real do profiling `ONS S3` + `CCEE` |
| [AGENTS.md](./AGENTS.md) · [PLAYBOOK.md](./PLAYBOOK.md) | Governança sempre ativa e guia das 6 etapas |

## Licença

Código sob licença MIT ([LICENSE](./LICENSE)). Dados públicos de origem: ONS (Dados Abertos) e CCEE (`CC BY 4.0`, via espelho auditável [`asymptora/dados`](https://github.com/asymptora/dados), licença MIT).
