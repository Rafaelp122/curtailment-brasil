# Relatório Analítico — Curtailment Renovável no Brasil (`data-v2026-12-30`)

Relatório gerado de forma determinística a partir dos Parquets Gold publicados na GitHub Release **`data-v2026-12-30`** (`scripts/publish_pipeline.py render-report`).

## 1. Metadados e Reprodutibilidade

- **Release:** `data-v2026-12-30`
- **Recursos comprometidos (`manifest.jsonl`):** `102` (`ccee_pld`: `6`, `ons_eol`: `63`, `ons_ufv`: `33`)
- **Revisões retroativas (`audit_revisions.jsonl`):** `0`
- **Lacunas de telemetria (`dual_source` com PLD):** `328.048` slots de 30 min

```bash
gh release download data-v2026-12-30 --dir /tmp/curtailment-data-v2026-12-30
(cd /tmp/curtailment-data-v2026-12-30 && sha256sum -c SHA256SUMS.txt)
uv run python scripts/publish_pipeline.py render-report --release-dir /tmp/curtailment-data-v2026-12-30 --tag data-v2026-12-30 --out analysis/README.md
```

## 2. Resumo por Janela Temporal e Fonte

A janela **`dual_source`** (`>= 2024-04`) é mantida segregada de **`eol_historico`** (`2021-10` a `2024-03`).

| Janela | Fonte | Período | Meses fech./abertos | Corte (TWh) | Geração (TWh) | Taxa (%) | PLD Simples (R$/MWh) | PLD Cortado (R$/MWh) | V_real (R$ mi) | V_unif (R$ mi) | eps_perfil (R$ mi) | Lacunas (slots 30 min) |
| --- | --- | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dual_source` | `EOL` | `2024-04` a `2026-12` | 32/2 | 43,632 | 301,482 | 12,64 | 180,13 | 118,84 | 5.185,01 | 7.529,88 | 2.344,87 | 173.104 |
| `dual_source` | `UFV` | `2024-04` a `2026-12` | 32/1 | 15,922 | 91,217 | 14,86 | 175,07 | 85,59 | 1.362,84 | 2.622,45 | 1.259,62 | 154.944 |
| `eol_historico` | `EOL` | `2021-10` a `2024-03` | 30/0 | 2,006 | 202,264 | 0,98 | 72,01 | 69,93 | 140,28 | 149,34 | 9,06 | 56.285 |

> *Nota sobre meses parciais em `dual_source`:* `2026-12` está aberto até o dia `28` (`672 h` em `EOL` e `UFV`), e `2025-06` em `EOL/SE` registra `168 h` (últimos `7` dias do mês, entrada do primeiro ativo eólico centralizado no `SE` na base do ONS). Nas séries mensais por subsistema, `109/118` recortes `EOL` (`0` negativos) e `61/66` recortes `UFV` (`1` negativo) tiveram `eps_perfil_rs > 0`.

## 3. Erro de Perfil por Subsistema (`eps_perfil_rs = V_unif - V_real`)

Sinal positivo indica que a média simples **superestima** a exposição marginal (típico de cortes concentrados no vale solar do meio-dia). Sinal negativo indica **subestimação** (cortes mais intensos em horas caras). `COVAR_POP` médio reportado apenas para inspeção de sinal; a identidade exata vale em cada mês/recorte.

| Janela | Fonte | Subsistema | Corte (TWh) | Taxa (%) | PLD Simples | PLD Cortado | V_real (R$ mi) | V_unif (R$ mi) | eps_perfil (R$ mi) | COVAR_POP médio | Lacunas |
| --- | --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dual_source` | `EOL` | `N` | 0,245 | 4,56 | 167,90 | 75,12 | 18,41 | 41,88 | 23,47 | -973,41 | 86 |
| `dual_source` | `EOL` | `NE` | 42,527 | 13,21 | 161,77 | 119,96 | 5.101,38 | 7.367,00 | 2.265,63 | -93.800,50 | 165.778 |
| `dual_source` | `EOL` | `S` | 0,769 | 4,76 | 195,90 | 76,24 | 58,60 | 106,07 | 47,47 | -1.962,85 | 7.077 |
| `dual_source` | `EOL` | `SE` | 0,091 | 5,58 | 207,01 | 72,92 | 6,62 | 14,92 | 8,30 | -597,77 | 163 |
| `dual_source` | `UFV` | `NE` | 9,978 | 16,85 | 161,77 | 82,97 | 827,86 | 1.609,86 | 782,00 | -32.368,40 | 118.171 |
| `dual_source` | `UFV` | `SE` | 5,945 | 12,41 | 188,37 | 89,99 | 534,98 | 1.012,59 | 477,61 | -19.778,54 | 36.773 |
| `eol_historico` | `EOL` | `N` | 0,002 | 0,04 | 71,91 | 68,34 | 0,13 | 0,14 | 0,01 | -0,36 | 12 |
| `eol_historico` | `EOL` | `NE` | 1,993 | 1,07 | 71,96 | 69,94 | 139,38 | 148,38 | 9,00 | -413,00 | 54.209 |
| `eol_historico` | `EOL` | `S` | 0,011 | 0,08 | 72,17 | 67,93 | 0,76 | 0,82 | 0,06 | -2,70 | 2.064 |

## 4. Decomposição por Razão de Restrição (`dual_source`, com PLD)

| Razão (`RO-AO.BR.13`) | Corte (TWh) | Participação (%) | Exposição Marginal (R$ mi) | Lacunas |
| --- | ---: | ---: | ---: | ---: |
| `ENE` | 35,810 | 60,13 | 2.860,43 | 181.331 |
| `CNF` | 17,247 | 28,96 | 2.912,12 | 122.007 |
| `REL` | 6,497 | 10,91 | 775,30 | 24.710 |

> *Nota:* nos dados reais publicados até `2026-12-28`, `ENE` (`R$ 79,88/MWh` implícito), `CNF` (`R$ 168,85/MWh` — maior exposição em `R$` mesmo com menos da metade da energia de `ENE`) e `REL` (`R$ 119,33/MWh`) explicam `100%` dos cortes. Os códigos `PAR` e `OUT` permanecem no domínio `RO-AO.BR.13` para futuras publicações.

## 5. Perfil Horário Médio (`dual_source`, `America/Sao_Paulo`)

```mermaid
xychart-beta
    title "Corte medio horario por fonte (dual_source, MWh/h)"
    x-axis ["00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23"]
    y-axis "MWh/h"
    line [801.2, 707.6, 652.3, 597.4, 544.9, 570.0, 1141.0, 2601.0, 3915.8, 4463.1, 4573.9, 4179.7, 3915.0, 3201.4, 2477.8, 1917.7, 1193.6, 547.6, 530.6, 802.0, 1057.2, 1128.3, 1071.8, 953.6]
    line [0.0, 0.0, 0.0, 0.0, 0.0, 1.5, 238.1, 1299.2, 2031.7, 2388.1, 2567.7, 2372.1, 2177.8, 1495.4, 855.2, 380.9, 79.3, 3.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
```

*(Linha 1: `EOL`; Linha 2: `UFV`.)*

```mermaid
xychart-beta
    title "PLD medio horario entre submercados (dual_source, R$/MWh)"
    x-axis ["00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23"]
    y-axis "R$/MWh"
    bar [192.80, 185.29, 180.52, 177.44, 178.99, 183.03, 173.16, 149.54, 133.34, 121.59, 119.89, 121.29, 116.58, 132.72, 147.16, 166.84, 195.08, 219.93, 264.78, 256.30, 233.45, 226.21, 209.35, 198.28]
```

| Hora (BRT) | EOL médio (MWh/h) | UFV médio (MWh/h) | PLD médio (R$/MWh) |
| :---: | ---: | ---: | ---: |
| `00h` | 801,2 | 0,0 | 192,80 |
| `01h` | 707,6 | 0,0 | 185,29 |
| `02h` | 652,3 | 0,0 | 180,52 |
| `03h` | 597,4 | 0,0 | 177,44 |
| `04h` | 544,9 | 0,0 | 178,99 |
| `05h` | 570,0 | 1,5 | 183,03 |
| `06h` | 1.141,0 | 238,1 | 173,16 |
| `07h` | 2.601,0 | 1.299,2 | 149,54 |
| `08h` | 3.915,8 | 2.031,7 | 133,34 |
| `09h` | 4.463,1 | 2.388,1 | 121,59 |
| `10h` | 4.573,9 | 2.567,7 | 119,89 |
| `11h` | 4.179,7 | 2.372,1 | 121,29 |
| `12h` | 3.915,0 | 2.177,8 | 116,58 |
| `13h` | 3.201,4 | 1.495,4 | 132,72 |
| `14h` | 2.477,8 | 855,2 | 147,16 |
| `15h` | 1.917,7 | 380,9 | 166,84 |
| `16h` | 1.193,6 | 79,3 | 195,08 |
| `17h` | 547,6 | 3,5 | 219,93 |
| `18h` | 530,6 | 0,0 | 264,78 |
| `19h` | 802,0 | 0,0 | 256,30 |
| `20h` | 1.057,2 | 0,0 | 233,45 |
| `21h` | 1.128,3 | 0,0 | 226,21 |
| `22h` | 1.071,8 | 0,0 | 209,35 |
| `23h` | 953,6 | 0,0 | 198,28 |

## 6. Escopo, Limitações e Tese Transferível

- **Não equivale a `ESS`:** `valor_estimado_rs` e `v_real_rs` representam exposição marginal bruta ao PLD horário no MCP, sem franquias (`REN 1.030/2022`), contratos bilaterais (`PPA`/`ECONT`) nem medições individuais do `SMF`.
- **Escopo físico centralizado:** cobre `Conjuntos`, `TIPO I`, `TIPO II-B` e `TIPO II-C` (fora `Tipo III` e `MMGD`). Lacunas de telemetria (`has_telemetry_gap`) são preservadas como `NULL` na Silver e contabilizadas em `n_telemetry_gap_slots`, tornando o volume cortado o **limite inferior apurado**.
- **Razão `PAR`:** significa Restrição Indicada no Parecer de Acesso (não parada programada).
- **Tese transferível:** ilustra **precificação dinâmica sob restrição de capacidade** — multiplicar volume agregado por preço médio esconde a covariância `N * COVAR_POP(C_h, P_h)` e pode errar o impacto financeiro em sinais opostos conforme o perfil horário de cada ativo.
