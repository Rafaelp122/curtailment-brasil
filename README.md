# curtailment-brasil

Projeto ponta a ponta de Engenharia de Dados para mensurar e explicar o *curtailment* (`constrained-off`) de geração renovável (eólica e solar) no Brasil cruzando dados abertos de **ONS**, **CCEE** e **ANEEL**.

> **Status atual:** **Fase 1 (revisão de motivações e requisitos).** Nenhum código de pipeline foi implementado ainda — todos os ADRs permanecem como `Proposed` aguardando validação e o *spike* técnico nos portais reais (Fase 2).

## Documentação Base (`solo-spec-kit`)

| Arquivo | Papel |
| --- | --- |
| [AGENTS.md](./AGENTS.md) | Regras e guardrails sempre ativos para agentes de IA |
| [PLAYBOOK.md](./PLAYBOOK.md) | Guia enxuto das 6 etapas e cola de comandos |
| [docs/01-VISION.md](./docs/01-VISION.md) | Problema, métricas de sucesso, **Non-Goals** e restrições |
| [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) | Linguagem Ubíqua e colisões semânticas do setor elétrico |
| [docs/03-ROADMAP.md](./docs/03-ROADMAP.md) | Espinha dorsal, linha de corte do MVP e Icebox |
| [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) | Diagrama Mermaid, fronteiras, RNFs e Runbook mínimo |
| [docs/adr/README.md](./docs/adr/README.md) | Decisões arquiteturais (`Proposed` até validação) |
| [docs/data/bus-matrix.md](./docs/data/bus-matrix.md) | Matriz Bus, grãos nativos e catálogo de KPIs |
| [docs/specs/ingestao-idempotente.md](./docs/specs/ingestao-idempotente.md) | Spec EARS + Gherkin da ingestão e perguntas abertas (`P-01..P-05`) |
| [checklists/quality-gates.md](./checklists/quality-gates.md) | Critérios binários dos Gates 1 a 6 |

## Verificação Local (Fase 1)

```bash
just test                    # suíte unittest do solo_kit (stdlib pura)
just check --strict-prose    # valida links, âncoras, ausência de 'e/ou', ADRs, STTM e ODCS básico
```

## Licença

MIT — veja [LICENSE](./LICENSE).
