# AGENTS.md

<!-- Instruções sempre ativas para agentes de IA (Antigravity, Codex, Gemini CLI, Cursor, Copilot CLI e Claude Code). -->
<!-- Mantenha este arquivo em ~1 tela (solo-spec-kit v0.5.1 + lean-python-architect). -->

## Contexto do Projeto

- **Nome:** `curtailment-brasil`
- **Cliente externo?** `não`
- **Stack principal:** `Python 3.12 (uv, httpx, tenacity), DuckDB, dbt-duckdb, SQLFluff, pytest`
- **Comandos principais:** `just status`, `just check --strict-prose`, `just kit-test` *(adicionar `just verify` quando houver código)*

## Fonte da Verdade (Docs-as-Code sob demanda)

Antes de implementar feature nova, mudar regra de negócio ou decisão arquitetural, leia apenas os arquivos relevantes que já existirem *(se `docs/data/bus-matrix.md` existir, consulte-o antes de alterar KPI ou grão)*:

- [README.md](./README.md) — visão geral e comandos iniciais
- [PLAYBOOK.md](./PLAYBOOK.md) — guia enxuto das 6 etapas, *Brownfield* e referências
- [docs/01-VISION.md](./docs/01-VISION.md) — problema, métricas e **Non-Goals** (`Gate 1`)
- [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md) + [docs/04-ARCHITECTURE.md](./docs/04-ARCHITECTURE.md) — Linguagem Ubíqua, fronteiras, RNFs e Runbook (`Gate 2`)
- [docs/03-ROADMAP.md](./docs/03-ROADMAP.md) — espinha dorsal, corte do MVP e Icebox (`Gate 3`; status vive nas Issues)
- [docs/adr/README.md](./docs/adr/README.md) — índice de decisões (`just new adr "Título"`, regra dos 3 meses)
- `docs/specs/` — specs *Just-in-Time* e DMN (`just new spec "Nome"` / `just new dmn "Política"`)
- [docs/data/bus-matrix.md](./docs/data/bus-matrix.md) — Matriz Bus, KPIs, STTM e contratos `ODCS v3.2.0` (`just new contract "Tabela"`)
- [checklists/quality-gates.md](./checklists/quality-gates.md) — guia de consulta dos Gates 1–6, EARS, redação e INVEST
- [.github/ISSUE_TEMPLATE/](./.github/ISSUE_TEMPLATE/vertical-slice.yml) — `vertical-slice.yml`, `spike.yml`, `bug.yml` e [PR Template](./.github/PULL_REQUEST_TEMPLATE.md)

## Regras Obrigatórias para Agentes

1. **Uma etapa por turno (*hard stop*):** respeite `Status: Aprovado` antes de avançar `domain`/`roadmap`; nunca passe `--force` sem consentimento explícito.
2. **Zero invenção:** nunca invente baselines, nomes de coluna ou métricas; baseie decisões em evidências versionadas (ex.: `docs/spikes/`) e marque lacunas como `[ABERTO]`.
3. **Respeite `Non-Goals`:** se um pedido contrariar *Fora da v1* em [docs/01-VISION.md](./docs/01-VISION.md), pare e confirme.
4. **Linguagem Ubíqua e escrita verificável:** siga [docs/02-GLOSSARY.md](./docs/02-GLOSSARY.md), evite termos vagos, quebre `e/ou` e nomeie o sujeito.
5. **ADRs são *append-only*:** nunca apague ou reescreva ADR `Accepted` — marque `Superseded by NNNN` e crie outro.
6. **Docs vivas no mesmo commit:** prefira `just new`, `just status`, `just check` e `just kit-test` e atualize docs junto com código e testes.
7. **Anti-burocracia:** não adicione rituais de equipe, múltiplas personas ou padrões táticos de DDD sem pedido explícito.

## Guardrails de Arquitetura e Governança (do Projeto)

- **Fronteiras:** ingestão em `src/ingestion/` (plana, sem `adapters/` nem `StateStoreProtocol`); transformações analíticas Silver→Gold ficam em `dbt-duckdb` (`SQLFluff` no CI) com `dbt snapshot` (SCD2) sobre paramétricas e revisões.
- **Destino primeiro:** nenhuma coluna entra nas marts finais sem constar no STTM e em contrato `ODCS v3.2.0` (`docs/data/contracts/*.odcs.yaml`).
- **Segurança e rede:** apenas `https` em hosts allowlisted (validação em todo redirect), teto de bytes em streaming, rejeição de HTML 200 e zero segredos em logs ou repo.
- **Dados e precisão:** relatórios de *spike* são versionados em `docs/spikes/`; dados brutos ficam em `data/` fora do Git; proibido commitar dumps brutos ou PII; valores financeiros em `DECIMAL` (ou tolerância explícita `rtol`/`atol` em `COVAR_POP`); `ETag` apenas como gatilho e `SHA-256` local como identidade imutável.
- **Confirmação obrigatória:** adicionar dependência nova, alterar grão ou fórmula regulatória, ou criar custo em cloud.
- **Verificação:** antes de avançar etapa ou fechar PR, rodar `just kit-test`, `just status` e `just check --strict-prose` (somar `ruff`, `basedpyright`, `pytest`, `sqlfluff`, `dbt build` e `--strict-open` quando aplicável).

## Quando Usar a Skill `solo-spec-kit`

Carregue [`.agents/skills/solo-spec-kit/SKILL.md`](./.agents/skills/solo-spec-kit/SKILL.md) para rotear exatamente a referência do cenário atual.
