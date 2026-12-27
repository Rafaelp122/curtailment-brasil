# ADRs — Decisões Arquiteturais

<!-- Registre apenas decisões caras de reverter (máx. 1 tela por ADR). -->

## Regra dos "3 Meses"

Antes de criar um novo arquivo aqui, responda:

> **Daqui a 90 dias, vou precisar lembrar por que escolhi esta opção e descartei as outras?**

- **Não:** apenas implemente e siga adiante.
- **Sim:** rode `just new-adr "Título"` (cria o arquivo a partir de [`0000-template.md`](./0000-template.md) e **já adiciona a linha no índice abaixo**).

## Ciclo de Status

`Proposed` → `Accepted` / `Rejected` → `Superseded` *(histórico só de acréscimo: nunca apague um ADR aceito; marque como `Superseded by NNNN` e aponte para o novo).*

## Índice de Decisões

<!-- Conecte cada ADR ao RNF ou requisito motivador em ../04-ARCHITECTURE.md ou ../01-VISION.md. -->

| ID | Título | Status | Data | Motivador |
| --- | --- | --- | --- | --- |
| `0000` | [Template de ADR](./0000-template.md) | Template | — | — |
| `0001` | [DuckDB e manifest SHA-256 sem pyarrow no nucleo](./0001-duckdb-e-manifest-sha-256-sem-pyarrow-no-nucleo.md) | `Proposed` | 2026-12-26 | `RNF-01`, `RNF-03`, `RNF-05` |
| `0002` | [Formula curtailment grao 30min PLD submercado e CEG nullable](./0002-formula-curtailment-grao-30min-pld-submercado-e-ceg-nullable.md) | `Proposed` | 2026-12-26 | Reconciliação `≤ 0,001 MWh` e REN 1.030/1.073 |
