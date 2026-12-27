# 0002 — Formula curtailment grao 30min PLD submercado e CEG nullable

- **Status:** `Proposed`
- **Data:** 2026-12-26

## Contexto e Problema

O cálculo do *curtailment* (`constrained-off`) cruza fontes com grãos, identificadores e regras regulatórias distintos: `Restricoes_coff_*` do ONS (semi-horário em `MWmed`), `geracao_usina_2_ho` do ONS (horário, com `ceg` nulo ou `'-'` em `Conjunto de Usinas`, Tipo III e `MMGD`), `PLD_HORARIO` da CCEE (horário por `Submercado`, sem `ceg`) e `SIGA` da ANEEL (snapshot atual sem histórico retroativo). Decidir incorretamente o fator temporal, a chave de join ou o tratamento regulatório dobra volumes, descarta MWh em silêncio ou vende uma precisão financeira inexistente.

## Motivadores (Decision Drivers)

- Critérios de sucesso de reconciliação (`≤ 0,001 MWh`) e Non-Goals em [01-VISION.md](../01-VISION.md).
- Linguagem Ubíqua (`Subsistema` vs `Submercado`, `Ponto de Geração` e `Snapshot Prospectivo`) em [02-GLOSSARY.md](../02-GLOSSARY.md).
- Catálogo de KPIs em [bus-matrix.md](../data/bus-matrix.md) e aderência conceitual às REN ANEEL nº 1.030/2022 e nº 1.073/2023.

## Opções Consideradas

- **Opção A (proposta):**
  - Preservar cada tabela fato no grão nativo (`30 min` em `fct_constrained_off`, `1 h` em `fct_geracao_usina` e `fct_pld_horario`).
  - Calcular `corte_mwh = GREATEST(0, COALESCE(val_geracaoreferenciafinal, val_geracaoreferencia) - val_geracao) * 0.5` somente quando `val_geracaolimitada IS NOT NULL` e `cod_razaorestricao IS NOT NULL`, mantendo `corte_bruto_mwh` (com `val_geracaoreferencia`) para auditoria.
  - Somar os dois intervalos (`:00` e `:30`) antes de multiplicar pelo `PLD Horário` do Submercado em `DECIMAL` (nunca `float`).
  - Segmentar sempre `valor_estimado_rs` por `cod_razaorestricao` (`REL` historicamente elegível a ressarcimento sob franquias; `CNF` e `ENE` sem ressarcimento automático nas regras originais).
  - Modelar `dim_ponto_geracao` com `sk_ponto_geracao` e `ceg` nullable (`LEFT JOIN` com o snapshot prospectivo `SCD Tipo 2` do `SIGA`, nunca `INNER JOIN`).
- **Opção B:** somar `ref - geracao` em todas as linhas sem filtro de restrição ativa, multiplicar direto sem fator `0,5`, usar `INNER JOIN` em `ceg` com `SIGA` e exibir apenas um total único de `R$` sem separação regulatória.

## Decisão e Justificativa

Propomos **Opção A**, porque evita dobrar `MWh` (erro de `MWmed` em 30 min), impede perda silenciosa de geração em Conjuntos sem `CEG`, impede falso *curtailment* em intervalos sem ordem de corte e comunica com precisão o limite econômico do dado (`valor_estimado_rs` é estimativa bruta a `PLD` de Submercado, não ressarcimento oficial `ESS` liquidado na `CCEE`). Nomes exatos de colunas e a taxa de nulos serão confirmados no *spike* (`P-02..P-05`) antes da promoção para `Accepted`.

## Consequências

- **Boas:** números auditáveis e defensáveis em entrevistas e análises técnicas; reconciliação matemática garantida entre camadas; transparência sobre o que é elegível vs não elegível na regulação.
- **Ruins / Trade-offs:** exige camada intermediária de agregação `30 min → 1 h`, `sk_ponto_geracao` própria e documentação explícita de que o `SCD Tipo 2` do `SIGA` acumula histórico apenas de `T0` em diante.

## Como Verificar (Confirmation)

- Confirmar `P-02`, `P-03`, `P-04` e `P-05` no *spike* da Fase 2.1 antes de alterar o status para `Accepted`.
- Na Fase 2.4 (`dbt build`), os 3 testes singulares (`assert_coff_mwh_reconciled`, `assert_no_pld_fanout` e `assert_inactive_restriction_zero_corte`) devem passar sem erro.
