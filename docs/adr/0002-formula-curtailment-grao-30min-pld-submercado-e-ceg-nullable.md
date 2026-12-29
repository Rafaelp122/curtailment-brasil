# 0002 — Fórmula de curtailment, grão 30 min → 1 h, covariância, join PLD e CEG sem uso em v1

- **Status:** `Accepted`
- **Data:** 2026-12-28 *(revisado pós-spike; criação original em 2026-12-26)*

## Contexto e Problema

A spike real de `2026-12-28` ([2026-12-28-ons-ccee-profiling.md](../spikes/2026-12-28-ons-ccee-profiling.md)) eliminou diversas incertezas sobre as bases primárias de ONS e CCEE:

- As **25 colunas** de `restricao_coff_eolica_tm` (`2021_10`–`2026_12`) e `restricao_coff_fotovoltaica_tm` (`2024_04`–`2026_12`) são **100% uniformes**, já incluindo `val_geracaonaorealizadaapuradafinal` (`GNRaf`) e `num_minutos_*`.
- A matriz `2×2` `(val_geracaolimitada IS NULL, cod_razaorestricao IS NULL)` teve **0 linhas unilaterais** nas 5 amostras detalhadas; `(id_ons, din_instante)` é único (`48/48` meias-horas por `(ativo, dia)`, `bad_min = 0`).
- **Lacunas reais de telemetria:** quando há restrição ativa, `val_geracaoreferenciafinal` e `GNRaf` aparecem nulos em `0,43%` a `21,63%` das linhas por motivo nas amostras (ex.: `UFV_2025_08` `CNF`: `2.849 / 13.171 = 21,63%`, `ENE`: `4.500 / 21.720 = 20,72%`; `EOL_2026_08` `REL`: `1.257 / 6.988 = 17,99%`; `EOL_2026_12` `CNF`: `61 / 14.344 = 0,43%`).
- **`ceg` vazio ou `'-'`** em `92,81%` a `93,85%` das linhas (maioria `Conjunto de Usinas`).
- Comparação com `geracao_usina_2_ho` (`2025-08`) mostrou cobertura de `99,6%` (EOL) e `99,3%` (UFV) sobre a geração centralizada (`Conjuntos`, `TIPO I`, `TIPO II-B` e `TIPO II-C`).
- Na CCEE (`pld_horario`), `HORA` vai de **`0` a `23`** em todos os anos (`2021`, `2024`, `2025`, `2026`), porém `2021`/`2024` usam zero à esquerda (`'00'`) e `2025`/`2026` não (`'0'`); `SUBMERCADO` vem por extenso (`NORTE`, `NORDESTE`, `SUDESTE`, `SUL`).

## Motivadores (Decision Drivers)

- Critérios de sucesso de cobertura e conservação numérica em [01-VISION.md](../01-VISION.md).
- Linguagem Ubíqua (`GNRaf`, `is_restricted`, `has_telemetry_gap`, `Subsistema` vs `Submercado`, `COVAR_POP`) em [02-GLOSSARY.md](../02-GLOSSARY.md).
- Definições regulatórias verificadas (`RO-AO.BR.13`, `PAR` = Parecer de Acesso, escopo centralizado) em [02-GLOSSARY.md](../02-GLOSSARY.md#referência-regulatória-mínima).

## Opções Consideradas

- **Opção A (proposta):**
  - **Allowlist explícita:** ingerir apenas as `25` colunas verificadas do ONS e as `6` colunas verificadas da CCEE (sem `union_by_name=true` cego); alteração inesperada falha ou vai para `data/quarantine/`.
  - **Gate de restrição:** `is_restricted := (val_geracaolimitada IS NOT NULL OR cod_razaorestricao IS NOT NULL)` antes de qualquer imputação (`0.0` = corte total; `NULL` = operação normal; `OR` mantido de forma defensiva).
  - **Lacuna de telemetria:** `has_telemetry_gap := (is_restricted AND val_geracaonaorealizadaapuradafinal IS NULL AND val_geracaoreferenciafinal IS NULL)`; preservar `corte_mwh` como `NULL` (nunca converter silenciosamente para `0.0`) e reportar contagem de lacunas por mês/motivo.
  - **Métrica física primária (`30 min`):** adotar `GNRaf` (`val_geracaonaorealizadaapuradafinal`) com *fallback* determinístico `GREATEST(0, val_geracaoreferenciafinal - val_geracao)` apenas se `GNRaf` for nulo e `G_Ref_Final` não nulo (na spike, `GNRaf` coincidiu exatamente com o *fallback* em todas as 5 amostras até `0,00 MWh`). Converter `MWmed` para `MWh` multiplicando por `CAST(0.5 AS DECIMAL(18, 6))`. Manter `val_geracaonaorealizadaapurada` e `val_geracaoreferencia` apenas para auditoria.
  - **Taxa percentual sem `geracao_usina_2_ho`:** `SUM(corte_mwh) / NULLIF(SUM(geracao_mwh + corte_mwh), 0)`, documentando escopo = geração centralizada (`Conjuntos`, `TIPO I`, `TIPO II-B`, `TIPO II-C`; fora `Tipo III` e `MMGD`).
  - **Conversão `30 min → 1 h` e join PLD:** agregar com `DATE_TRUNC('hour', din_instante)` e **`SUM()`** (proibido `AVG()` em linhas filtradas) em `America/Sao_Paulo`. Normalizar `CAST(HORA AS INTEGER)` e `SUBMERCADO` → `id_subsistema` (`N`/`NE`/`SE`/`S`). Executar **`LEFT JOIN`** + flag `has_pld` (exigindo `100%` de cobertura via teste em meses fechados).
  - **Identidade da covariância (`RN-05`):** calcular **`COVAR_POP(corte_mwh_hora, pld_hora_rs_mwh)`** sobre todas as `N` horas do recorte (incluindo horas com `C_h = 0`). Verificar `V_real = V_unif + N * COVAR_POP(C, P)` com agregações financeiras em `DECIMAL(18, 2)` e tolerância `abs(lhs - rhs) <= GREATEST(1e-3, 1e-9 * GREATEST(abs(lhs), abs(rhs)))`.
  - **Domínio de `cod_razaorestricao`:** aceitar `ENE`, `CNF`, `REL`, `PAR` (*Restrição Indicada no Parecer de Acesso*), `OUT` e `NULL`; segmentar sempre `valor_estimado_rs` por motivo e explicitar que `valor_estimado_rs` não equivale a `ESS`.
  - **Segregação temporal e `CEG`:** isolar `2024-04-01`–`2026-12-31` (`is_dual_source_window = TRUE`) de `2021-10-01`–`2024-03-31` (apenas eólica). Manter `ceg` como coluna nullable sem join em `SIGA` na v1.
  - **`SCD Tipo 2` na v1:** aplicar `dbt snapshot` aos limites anuais de PLD da `ANEEL` (seed versionado) e registro de revisões — não ao `SIGA`.
- **Opção B:** zerar `GNRaf` nulo em linhas restritas, usar `AVG()` na agregação horária, `COVAR_SAMP`, `INNER JOIN` com CCEE, `union_by_name=true` sem allowlist e exigir `geracao_usina_2_ho` e `SIGA` já na v1.

## Decisão e Justificativa

Propomos **Opção A**, porque evita dobrar volumes (`0.5 * MWmed`), elimina viés de +100% em horas com corte em apenas uma meia hora (`SUM` vs `AVG`), preserva a honestidade estatística sobre lacunas de telemetria (`0,43%` a `21,63%` por motivo nas amostras), aplica corretamente `COVAR_POP` com tolerância relativa/absoluta compatível com `R$ 10^9` e corta duas fontes desnecessárias para a v1 (`geracao_usina_2_ho` e `SIGA`).

## Consequências

- **Boas:** cálculos reproduzíveis até a casa do centavo/mWh; zero descarte silencioso de `Conjuntos` sem `CEG`; proteção contra *schema drift* silencioso; transparência sobre cobertura e lacunas de telemetria.
- **Ruins / Trade-offs:** `corte_mwh` representa o limite inferior apurado pelo ONS (lacunas de telemetria ficam explícitas como `NULL`); `Tipo III` e `MMGD` ficam fora do escopo; o `dbt snapshot` `SCD2` da v1 acompanha parâmetros anuais `ANEEL`/revisões em vez de atributos físicos de usinas.

## Como Verificar (Confirmation)

- Testes singulares `dbt` previstos na entrega v1:
  - `assert_hourly_grid_48_slots` (grade de 48 patamares por ativo/dia nos meses fechados);
  - `assert_corte_conservation` (`corte_mwh >= 0`, `geracao_mwh >= 0`, soma por motivo igual ao total com tolerância `≤ 0,001 MWh`);
  - `assert_pld_hour_0_to_23_and_coverage` (`MIN(hora)=0`, `MAX(hora)=23`, `has_pld = TRUE` em `100%` dos meses fechados e zero fanout);
  - `assert_inactive_restriction_zero_corte` (quando `is_restricted = FALSE`, `corte_mwh = 0`);
  - `assert_telemetry_gap_never_zeroed` (quando `has_telemetry_gap = TRUE`, `corte_mwh IS NULL`);
  - `assert_covariance_identity` (`V_real` vs `V_unif + N * COVAR_POP(C, P)` dentro de `rtol = 1e-9`, `atol = 1e-3`).

## Nota de Atualização (2026-12-29)

- **`assert_telemetry_gap_never_zeroed`:** deve rodar na camada **Silver** (`stg_ons_curtailment`), onde existe `has_telemetry_gap` (a Gold expõe `n_telemetry_gap_slots`).
- **Guarda `NULL` no fallback:** no DuckDB, `GREATEST(0, ref_final - val_geracao)` ignora `NULL`; incluir `val_geracao IS NULL` na proteção para evitar conversão silenciosa para `0.0`, e fazer `CAST(... * 0.5 AS DECIMAL(18,6))` para evitar `DECIMAL(18,12)`.
- **Identidade `COVAR_POP`:** validar `rtol=1e-9, atol=1e-3` sobre os valores **não arredondados** (CTE no `dbt`); após arredondamento para `DECIMAL(18,2)` na Gold (`gold_aggregation_error.odcs.yaml`), usar `atol=0.02` (dois arredondamentos somam até `0,01`).
- **Casos de borda fechados:** `cod_razaorestricao IS NULL` com `val_geracaolimitada IS NOT NULL` mapeia para `'OUT'` na Silver (nunca `'SEM_RESTRICAO'`); `is_dual_source_window` usa `din_instante >= '2024-04-01'` (sem teto fixo `2026-12-31`); `ceg` permanece até a Silver e fica fora da Gold; `SCD2` aplica-se apenas a `snap_pld_limites_aneel`.
