# Matriz Bus e Catálogo de KPIs

<!-- Gate 3 em revisão (alinhado ao Gate 2 aprovado e à spike docs/spikes/2026-12-28-ons-ccee-profiling.md). -->

## Matriz Bus Simplificada (Processos × Dimensões Conformadas)

| Camada Medallion | Processo de Negócio | Tabela / Modelo | Grão (1 linha representa...) | `dim_tempo` | `dim_subsistema` | `dim_ponto_geracao` (`id_ons`) | `snap_pld_limites_aneel` (`SCD2`) |
| --- | --- | --- | --- | :---: | :---: | :---: | :---: |
| **Bronze (`raw`)** | Auditoria de ingestão e revisões | `bronze_manifest` | 1 tentativa de coleta de 1 `Recurso` em 1 execução (`run_id`) | X *(execução)* | | | |
| **Silver (`staging`)** | Restrição semi-horária | `stg_ons_curtailment` | 1 `fonte` × 1 `id_ons` × 1 intervalo semi-horário (`30 min`, `America/Sao_Paulo`) | X | X | X | |
| **Silver (`staging`)** | Preço horário | `stg_ccee_pld_horario` | 1 `id_subsistema` (`N`, `NE`, `SE`, `S`) × 1 hora cheia (`HORA 0..23`, `America/Sao_Paulo`) | X | X | | X *(validação piso/teto)* |
| **Silver (`intermediate`)** | Agregação `30 min → 1 h` + join PLD | `int_curtailment_hourly` | 1 `fonte` × 1 `id_ons` × 1 hora cheia (`America/Sao_Paulo`) × 1 `cod_razaorestricao` | X | X | X | |
| **Gold (`marts`)** | Curtailment horário valorado | `gold_curtailment_hourly` | 1 `fonte` × 1 `id_ons` × 1 hora cheia (`America/Sao_Paulo`) × 1 `cod_razaorestricao` *(inclui `SEM_RESTRICAO` para `C_h = 0`)* | X | X | X | |
| **Gold (`marts`)** | Decomposição de erro de perfil | `gold_aggregation_error` | 1 `janela_tipo` (`dual_source` / `eol_historico`) × 1 `competencia` (`YYYY-MM`) × 1 `id_subsistema` × 1 `fonte` | X | X | | |

> **Escopo v1:** `geracao_usina_2_ho`, `SIGA/ANEEL` e `dim_empreendimento` (`ceg` vazio/`'-'` em `92,81%–93,85%` das linhas da spike) estão fora da v1 (`ADR 0002`). Contratos `ODCS v3.2.0` + `STTM` ficam nas fronteiras (**Bronze** e **Gold** — Opção A); a camada **Silver** (`staging/` + `intermediate/`) é validada por testes `dbt`.

## Catálogo de KPIs (Definição Única)

### KPI-01 — Energia Cortada (`corte_mwh`)

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Energia Cortada (`corte_mwh`) |
| **Tipo** | `simples` (aditiva em tempo, Subsistema, razão e Ponto de Geração) |
| **Fórmula exata** | `CASE WHEN NOT is_restricted THEN CAST(0 AS DECIMAL(18,6)) WHEN has_telemetry_gap THEN NULL ELSE CAST(COALESCE(val_geracaonaorealizadaapuradafinal, GREATEST(0, val_geracaoreferenciafinal - val_geracao)) AS DECIMAL(18,6)) * CAST(0.5 AS DECIMAL(18,6)) END` |
| **Grão** | Semi-horário (`30 min`) em `stg_ons_curtailment`; agregado por `SUM()` (proibido `AVG()`) para hora cheia em `gold_curtailment_hourly` |
| **Filtros obrigatórios** | Avaliar `is_restricted` (`val_geracaolimitada IS NOT NULL OR cod_razaorestricao IS NOT NULL`) antes de qualquer imputação |
| **Fonte oficial** | `stg_ons_curtailment` → `gold_curtailment_hourly` (ONS `restricao_coff_eolica_tm` e `restricao_coff_fotovoltaica_tm`) |
| **Regra de borda** | `has_telemetry_gap = TRUE` mantém `corte_mwh` como `NULL` (nunca `0.0`); contabilizar em `n_telemetry_gap_slots`. Na spike, `GNRaf` coincidiu exatamente com o *fallback* em todas as 5 amostras (`0,00 MWh`) |

### KPI-02 — Taxa de Curtailment sobre Potencial (`taxa_curtailment_pct`)

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Taxa de Curtailment sobre Potencial (`taxa_curtailment_pct`) |
| **Tipo** | `razão` (não aditiva — recalcular no grão consultado) |
| **Fórmula exata** | `SUM(corte_mwh) / NULLIF(SUM(geracao_mwh + COALESCE(corte_mwh, 0)), 0)` *(com flag explícita de lacunas de telemetria)* |
| **Grão** | Mensal (`competencia`) × `id_subsistema` × `fonte` (em `gold_aggregation_error`) |
| **Filtros obrigatórios** | Segregar `is_dual_source_window = TRUE` (`2024-04-01`–`2026-12-31`) de `eol_historico` (`2021-10-01`–`2024-03-31`) |
| **Fonte oficial** | `gold_aggregation_error` (sem `geracao_usina_2_ho` na v1) |
| **Regra de borda** | Escopo = geração centralizada (`Conjuntos`, `TIPO I`, `TIPO II-B`, `TIPO II-C`, cobrindo `99,6%` EOL / `99,3%` UFV em `2025-08`; fora `Tipo III` e `MMGD`). Denominador zero retorna `NULL` |

### KPI-03 — Exposição Marginal ao PLD (`valor_estimado_rs`)

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Exposição Marginal Bruta ao PLD Horário (`valor_estimado_rs`) |
| **Tipo** | `derivada` (sempre segmentada por `cod_razaorestricao`) |
| **Fórmula exata** | `CAST(SUM(corte_mwh_hora * pld_hora_rs_mwh) AS DECIMAL(18,2))` |
| **Grão** | Hora cheia (`America/Sao_Paulo`) × `id_subsistema` × `id_ons` × `cod_razaorestricao` |
| **Filtros obrigatórios** | `LEFT JOIN` defensivo em `(id_subsistema, data_hora_brt)` com `has_pld = TRUE` exigido em `100%` dos meses fechados; somar `:00` + `:30` via `SUM()` antes de multiplicar pelo `PLD Horário` |
| **Fonte oficial** | `gold_curtailment_hourly` (ONS `restricao_coff_*_tm` × CCEE `pld_horario`) |
| **Regra de borda** | Não representa ressarcimento oficial `ESS` da CCEE, franquias nem `PPA`/`SMF`. `cod_razaorestricao` aceita `ENE`, `CNF`, `REL`, `PAR` (**Restrição Indicada no Parecer de Acesso**, nunca parada programada) e `OUT` |

### KPI-04 — Erro de Perfil Horário e `PLD Médio Cortado`

| Campo | Definição |
| --- | --- |
| **Nome do KPI** | Erro de Perfil Horário (`eps_perfil_rs`) e `PLD Médio Cortado` (`pld_medio_cortado_rs_mwh`) |
| **Tipo** | `derivada` (não aditiva — recalcular por recorte de `N` horas) |
| **Fórmula exata** | `v_real_rs = SUM(C_h * P_h)`; `v_unif_rs = SUM(C_h) * AVG(P_h)`; `eps_perfil_rs = v_unif_rs - v_real_rs = -N * COVAR_POP(C_h, P_h)`; `pld_medio_cortado_rs_mwh = SUM(C_h * P_h) / NULLIF(SUM(C_h), 0)` |
| **Grão** | `janela_tipo` × `competencia` × `id_subsistema` × `fonte` (em `gold_aggregation_error`), sobre a série horária completa agregada no mesmo nível (`C_h = 0` incluído!) |
| **Filtros obrigatórios** | Usar **`COVAR_POP`** (nunca `COVAR_SAMP`) e incluir **todas** as `N` horas do recorte com `has_pld = TRUE` (inclusive horas sem corte) |
| **Fonte oficial** | `gold_aggregation_error` (derivada de `gold_curtailment_hourly`) |
| **Regra de borda** | Identidade verificada com tolerância `abs(lhs - rhs) <= GREATEST(1e-3, 1e-9 * GREATEST(abs(lhs), abs(rhs)))`. Quando `SUM(C_h) = 0`, `pld_medio_cortado_rs_mwh` é `NULL` |

## Contratos `ODCS v3.2.0` e `STTM`

- [bronze-manifest.odcs.yaml](./contracts/bronze-manifest.odcs.yaml) · [sttm-bronze-manifest.csv](./sttm-bronze-manifest.csv)
- [gold-curtailment-hourly.odcs.yaml](./contracts/gold-curtailment-hourly.odcs.yaml) · [sttm-gold-curtailment-hourly.csv](./sttm-gold-curtailment-hourly.csv)
- [gold-aggregation-error.odcs.yaml](./contracts/gold-aggregation-error.odcs.yaml) · [sttm-gold-aggregation-error.csv](./sttm-gold-aggregation-error.csv)
