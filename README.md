# curtailment-brasil

*Open Data Product* para mensurar em base horária o impacto físico e financeiro do *curtailment* (`constrained-off`) renovável no Brasil — um caso real de **precificação dinâmica sob restrição de capacidade** ancorado em dados abertos oficiais (**ONS**, **CCEE** e **ANEEL**).

> **Status atual:** **Gate 1 (`docs/01-VISION.md`) aprovado; spike real concluída e versionada em [docs/spikes/2026-12-28-ons-ccee-profiling.md](./docs/spikes/2026-12-28-ons-ccee-profiling.md); Gate 2 em revisão.** Repositório gerido com `solo-spec-kit` v0.5.1 e execução prevista em GitHub Actions + GitHub Releases.

## Documentação (`solo-spec-kit` v0.5.1)

| Arquivo | Papel |
| --- | --- |
| [AGENTS.md](./AGENTS.md) | Regras, *hard stop* e 6 guardrails sempre ativos |
| [PLAYBOOK.md](./PLAYBOOK.md) | Guia enxuto das 6 etapas e referências |
| [docs/01-VISION.md](./docs/01-VISION.md) | **Gate 1 (`Rascunho`)** — problema, motivações, metas, **Non-Goals** e riscos |
| [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) | Linguagem Ubíqua *(a revisar após Gate 1 e spike)* |
| [docs/03-ROADMAP.md](./docs/03-ROADMAP.md) | Espinha dorsal, MVP e Icebox *(a revisar após Gate 2)* |
| [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) | Arquitetura, RNFs e Runbook *(a revisar após spike)* |
| [docs/adr/README.md](./docs/adr/README.md) | Decisões `0001` e `0002` (`Proposed` até validação do spike) |
| [docs/data/bus-matrix.md](./docs/data/bus-matrix.md) | Matriz Bus e catálogo preliminar de KPIs |
| [docs/specs/ingestao-idempotente.md](./docs/specs/ingestao-idempotente.md) | Spec EARS/Gherkin e perguntas abertas (`P-01..P-05`) |
| [checklists/quality-gates.md](./checklists/quality-gates.md) | Guia binário dos Gates 1–6, EARS, redação e INVEST |

## Verificação Local

```bash
just status                  # etapas, ADRs, perguntas P-XX, [ABERTO] e contratos
just kit-test                # testes do utilitário solo_kit (stdlib pura)
just check --strict-prose    # valida links, âncoras, ausência de 'e/ou', ADRs, STTM e ODCS
```

## Licença

MIT — veja [LICENSE](./LICENSE).
