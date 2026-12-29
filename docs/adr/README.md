# ADRs — Decisões Arquiteturais

<!-- Registre apenas decisões caras de reverter (máx. 1 tela por ADR). -->

## Regra dos "3 Meses"

Antes de criar um novo arquivo aqui, responda:

> **Daqui a 90 dias, vou precisar lembrar por que escolhi esta opção e descartei as outras?**

- **Não:** apenas implemente e siga adiante.
- **Sim:** rode `just new adr "Título"` (cria o arquivo e **já adiciona a linha no índice abaixo**).

## Ciclo de Status

`Proposed` → `Accepted` / `Rejected` → `Superseded` *(histórico só de acréscimo: nunca apague um ADR aceito; marque como `Superseded by NNNN` e aponte para o novo).*

## Índice de Decisões

<!-- Conecte cada ADR ao RNF ou requisito motivador em ../04-ARCHITECTURE.md ou ../01-VISION.md. -->

| ID | Título | Status | Data | Motivador |
| --- | --- | --- | --- | --- |
| `0000` | [Template de ADR](./0000-template.md) | Template | — | — |
| `0001` | [DuckDB e manifest SHA-256 sem pyarrow no núcleo](./0001-duckdb-e-manifest-sha-256-sem-pyarrow-no-nucleo.md) | `Accepted` | 2026-12-28 | `RNF-01`, `RNF-03`, `RNF-05` |
| `0002` | [Fórmula curtailment, grão 30 min → 1 h, covariância, join PLD e CEG sem uso em v1](./0002-formula-curtailment-grao-30min-pld-submercado-e-ceg-nullable.md) | `Accepted` | 2026-12-28 | `RO-AO.BR.13`, conservação numérica e `COVAR_POP` |
