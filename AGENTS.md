# AGENTS.md

<!-- Instruções sempre ativas para agentes de IA (Antigravity, Codex, Gemini CLI, Cursor, Copilot CLI e Claude Code). -->
<!-- Após criar seu projeto com "Use this template", preencha o bloco abaixo (mantenha este arquivo em 1 tela). -->

## Contexto do Projeto

- **Nome:** `curtailment-brasil`
- **Cliente externo?** `não`
- **Stack principal:** `Python 3.12 (planejado: uv, httpx, tenacity), DuckDB, dbt-duckdb, Docker`
- **Comandos principais:** `just test, just check --strict-prose (e just verify na Fase 2)`

## Fonte da Verdade (Docs-as-Code)

Antes de implementar **feature nova, alterar regra de negócio ou decisão arquitetural**, consulte apenas os arquivos relevantes *(não é necessário ler todas as docs em bugfix trivial; se `docs/data/bus-matrix.md` existir, consulte-o antes de alterar KPI ou grão)*:

- [README.md](./README.md) — visão geral e comandos iniciais
- [PLAYBOOK.md](./PLAYBOOK.md) — guia enxuto das 6 etapas, *Brownfield* e cola de comandos
- [docs/01-VISION.md](./docs/01-VISION.md) — problema, métricas e **Non-Goals**
- [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) — Linguagem Ubíqua (termos oficiais)
- [docs/03-ROADMAP.md](./docs/03-ROADMAP.md) — espinha dorsal, corte do MVP e Icebox *(status vive nas Issues)*
- [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) — módulos, fronteiras, RNFs e Runbook mínimo
- [docs/adr/README.md](./docs/adr/README.md) — índice de decisões (regra dos 3 meses)
- [docs/specs/](./docs/specs/_template-feature.md) — specs *Just-in-Time* (EARS + Gherkin + *delta*)
- [docs/data/bus-matrix.md](./docs/data/bus-matrix.md) — Matriz Bus, grãos nativos e KPIs *(templates em `docs/data/_templates/`)*
- [checklists/quality-gates.md](./checklists/quality-gates.md) — Gates 1–6, padrões EARS, regras de redação e INVEST
- [.github/ISSUE_TEMPLATE/](./.github/ISSUE_TEMPLATE/vertical-slice.yml) — `vertical-slice.yml`, `spike.yml`, `bug.yml` e [PR Template](./.github/PULL_REQUEST_TEMPLATE.md)

## Regras Obrigatórias para Agentes

1. **Respeite `Non-Goals`:** se um pedido contrariar *Fora da v1* em [docs/01-VISION.md](./docs/01-VISION.md), pare e peça confirmação antes de implementar.
2. **Use a Linguagem Ubíqua:** adote os termos de [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) em código, Issues, specs e testes; não invente sinônimos.
3. **Escrita verificável:** evite termos vagos (lista única em [checklists/quality-gates.md](./checklists/quality-gates.md)), quebre `e/ou` em duas regras e nomeie o sujeito.
4. **ADRs são *append-only*:** aplique a regra dos 3 meses antes de criar; nunca apague ou reescreva um ADR `Accepted` — marque como `Superseded by NNNN` e crie outro.
5. **Use o `justfile` / `scripts/solo_kit.py`:** prefira `just add-data`, `just add-discovery`, `just add-dmn`, `just new-adr "Titulo"`, `just new-spec "Nome"`, `just test` e `just check` (sem `just`, rode `python3 scripts/solo_kit.py <subcomando>`).
6. **Docs vivas no mesmo commit:** ao mudar regra, termo, fronteira, env var, deploy/backup ou decisão, atualize a documentação correspondente junto com código e testes; rode `just check`.
7. **Anti-burocracia:** não adicione rituais de equipe, múltiplas personas ou padrões táticos de DDD sem pedido explícito do usuário.

## Guardrails de Arquitetura e Governança (do Projeto)

<!-- Preencha com 5–8 restrições binárias deste projeto (ver references/guardrails.md). -->
<!-- Violou 2x? Transforme em check automático (linter, teste ou receita `just verify`). -->

- **Fronteiras:** núcleo de ingestão (`src/ingestion/`) permanece plano (sem `adapters/`, sem `StateStoreProtocol`, sem `sync+async`) e não importa `pandas`, `polars` nem `pyarrow`.
- **Destino primeiro:** nenhuma coluna entra nas marts finais sem constar no STTM e em contrato `ODCS v3.2.0` (`docs/data/`).
- **Segurança e rede:** apenas `https` em hosts allowlisted (validação em todo redirect), teto de bytes em streaming, rejeição de HTML 200 e zero segredos em logs ou repositório.
- **Dados e finanças:** proibido commitar dumps brutos ou PII; valores financeiros em `DECIMAL` (nunca `float`); idempotência por `SHA-256` local (nunca `ETag` S3 como hash).
- **Confirmação obrigatória:** adicionar dependência nova, alterar grão ou fórmula regulatória, ou criar custo ou recurso em cloud.
- **Verificação:** na Fase 1, rodar `just test` e `just check --strict-prose`; na Fase 2, somar lint, typecheck, testes e `dbt build`.

## Quando Usar a Skill `solo-spec-kit`

Carregue [`.agents/skills/solo-spec-kit/SKILL.md`](./.agents/skills/solo-spec-kit/SKILL.md) e leia **apenas** a referência do cenário atual:

| Cenário | Referência dentro da skill |
| --- | --- |
| Iniciar projeto novo, adotar em repo existente (*brownfield*) ou preencher docs iniciais | [`init.md`](./.agents/skills/solo-spec-kit/references/init.md) |
| Customizar `AGENTS.md` com guardrails de arquitetura, fronteiras ou segurança | [`guardrails.md`](./.agents/skills/solo-spec-kit/references/guardrails.md) |
| Criar, refinar ou quebrar GitHub Issues (`vertical-slice`, `spike`, `bug`) | [`issue.md`](./.agents/skills/solo-spec-kit/references/issue.md) |
| Especificar feature não trivial, mudança (*delta*), EARS, Gherkin ou DMN (se ativo) | [`spec.md`](./.agents/skills/solo-spec-kit/references/spec.md) |
| Avaliar, criar ou substituir decisão arquitetural / ADR | [`adr.md`](./.agents/skills/solo-spec-kit/references/adr.md) |
| Finalizar fatia/PR/commit, checar Gate 6, testes e sincronia de docs (`just check`) | [`docs-sync.md`](./.agents/skills/solo-spec-kit/references/docs-sync.md) |

*(A referência de dados/BI `data-contract.md` é copiada automaticamente para `.agents/skills/solo-spec-kit/references/` ao rodar `just add-data`.)*
