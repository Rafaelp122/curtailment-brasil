# Matriz Bus e Catálogo de KPIs

<!-- Rascunho Fase 1 (em revisão). STTM e contratos ODCS v3.2.0 finais serão preenchidos após o spike real (P-01..P-05) na Fase 2. -->

## Matriz Bus Simplificada (Processos × Dimensões Conformadas)

| Processo de Negócio | Tabela Fato / Mart | Grão (1 linha representa...) | `dim_tempo` | `dim_submercado` | `dim_ponto_geracao` | `dim_empreendimento` (`SCD2` prospectivo) |
| --- | --- | --- | :---: | :---: | :---: | :---: |
| Restrição operativa (*constrained-off*) | `fct_constrained_off` | 1 Ponto de Geração × 1 intervalo semi-horário (`30 min`) × 1 `cod_razaorestricao` | X | X | X | X *(via `LEFT JOIN` em `ceg` nullable)* |
| Geração verificada horária | `fct_geracao_usina` | 1 Ponto de Geração × 1 hora cheia (`UTC`) | X | X | X | X *(via `LEFT JOIN` em `ceg` nullable)* |
| Formação de preço (`PLD Horário`) | `fct_pld_horario` | 1 Submercado (`SE`, `S`, `NE`, `N`) × 1 hora cheia (`UTC`) | X | X | | |
| Consolidação executiva mensal | `mart_curtailment_mensal` | 1 `competencia` (`YYYY-MM`) × 1 Submercado × 1 `tipo_fonte` × 1 `cod_razaorestricao` | X | X | | |

## Catálogo de KPIs (Definição Única)

### KPI-01 — Energia Cortada (`corte_mwh`)

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Energia Cortada (`corte_mwh`) |
| **Tipo** | `simples` (aditiva em tempo, Submercado e Ponto de Geração) |
| **Fórmula exata** | `SUM(CASE WHEN tem_restricao_ativa THEN GREATEST(0, COALESCE(val_geracaoreferenciafinal, val_geracaoreferencia) - val_geracao) * CAST(0.5 AS DECIMAL(18,4)) ELSE 0 END)` |
| **Grão** | Semi-horário (`30 min`) na fato nativa; somado em `:00` + `:30` antes do join horário com `PLD Horário` |
| **Filtros obrigatórios** | `tem_restricao_ativa = TRUE` (`val_geracaolimitada IS NOT NULL` e `cod_razaorestricao IS NOT NULL` — regra a confirmar em `P-02`) |
| **Fonte oficial (modelo/tabela)** | `fct_constrained_off` (ONS `Restricoes_coff_eolicas` e `Restricoes_coff_fotovoltaica`) |
| **Regra de borda** | Fator `0.5` converte `MWmed` (30 min) para `MWh`. Manter coluna de auditoria `corte_bruto_mwh` usando `val_geracaoreferencia`. Confirmar em `P-02` que não há mistura de registros de 60 min |

### KPI-02 — Percentual de Curtailment (`pct_curtailment`)

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Percentual de Curtailment (`pct_curtailment`) |
| **Tipo** | `razão` (não aditiva — recalcular no grão consultado) |
| **Fórmula exata** | `SUM(corte_mwh) / NULLIF(SUM(geracao_mwh + corte_mwh), 0)` |
| **Grão** | Mensal (`competencia`) × Submercado × `tipo_fonte` (ou qualquer agregação acima da hora cheia) |
| **Filtros obrigatórios** | Agregar `corte_mwh` e `geracao_mwh` no mesmo grão horário antes de somar |
| **Fonte oficial (modelo/tabela)** | `mart_curtailment_mensal` (ONS `Restricoes_coff_*` + `geracao_usina_2_ho`) |
| **Regra de borda** | Denominador nulo retorna `NULL` (nunca `0`). Quando `geracao_mwh` vier de `geracao_usina_2_ho`, preservar Conjuntos com `ceg` nulo via `sk_ponto_geracao` (`P-03`) |

### KPI-03 — Valor Econômico Estimado a PLD (`valor_estimado_rs`)

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Estimativa Bruta de Receita Frustrada a PLD (`valor_estimado_rs`) |
| **Tipo** | `derivada` (sempre segmentada por `cod_razaorestricao`) |
| **Fórmula exata** | `SUM(corte_mwh_hora * pld_hora_rs_mwh)` em `DECIMAL(18,2)` |
| **Grão** | Hora cheia (`UTC`) × Submercado × Ponto de Geração, agregada em `mart_curtailment_mensal` |
| **Filtros obrigatórios** | Somar os dois intervalos `:00` e `:30` da mesma hora antes de multiplicar pelo `PLD Horário` (sem duplicar o preço). Quebrar por `cod_razaorestricao` (`REL`, `CNF`, `ENE`, `PAR`, `OUT`) |
| **Fonte oficial (modelo/tabela)** | `mart_curtailment_mensal` (`fct_constrained_off` × `fct_pld_horario` da CCEE) |
| **Regra de borda** | Estimativa bruta de custo de oportunidade no Submercado — **não** representa o ressarcimento oficial liquidado pela CCEE (`ESS`, franquias, PPAs e perdas). `REL` é historicamente elegível a ressarcimento sob REN 1.030/2022 e 1.073/2023; `CNF` e `ENE` não geram ressarcimento automático nas regras originais |

## Regras de Validação

- Nenhuma regra de transformação final entra em STTM ou contrato `ODCS v3.2.0` antes de concluir o *profiling* real (`P-01..P-05`) em [ingestao-idempotente.md](../specs/ingestao-idempotente.md).
- Templates ativos para a Fase 2: [sttm-template.csv](./_templates/sttm-template.csv) e [data-contract-template.yaml](./_templates/data-contract-template.yaml).
- Rode `just check --strict-prose` para validar links, CSV STTM (12 colunas) e estrutura `ODCS v3.2.0`.
