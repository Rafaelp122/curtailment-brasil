# Glossário do Domínio (Linguagem Ubíqua)

- **Status:** `Aprovado` <!-- Gate 2 aprovado em 2026-12-28 (pós-spike real). -->

| Termo | Contexto / Módulo | Definição Clara (1 frase) | Termos a Evitar (Sinônimos / Ambiguidades) |
| --- | --- | --- | --- |
| **Portal** | `ingestion` | Fonte pública oficial de dados abertos consumida via HTTPS na v1 (`ons` no bucket S3 público anônimo ou `ccee` via API CKAN v3 e download direto). | Site, órgão, API |
| **Pacote** | `ingestion` | Conjunto lógico de dados publicado em um Portal (prefixo S3 no ONS ou slug resolvido em `package_show` na CCEE). | Produto, base, tabela |
| **Recurso** | `ingestion` | Arquivo mensal Parquet (ONS) ou anual CSV (CCEE) pertencente a um Pacote, identificado por chave S3 ou `resource_id`. | Endpoint, dump, dataset |
| **Competência** | `ingestion` / `marts` | Período de referência energética de uma partição (`YYYY-MM` no ONS e `YYYY` na CCEE). | Data, mês, referência |
| **Curtailment (`Constrained-off`)** | `dominio` / `marts` | Energia potencial renovável (eólica ou solar) não injetada na rede por restrição operativa comandada pelo ONS em intervalo restrito. | Perda genérica, apagão, corte financeiro |
| **Intervalo Restrito (`is_restricted`)** | `staging` | Patamar semi-horário em que `val_geracaolimitada` ou `cod_razaorestricao` é não nulo, avaliado antes de qualquer imputação (`0.0` indica corte total; `NULL` indica operação normal). | Linha com corte > 0, registro nulo |
| **Lacuna de Telemetria (`has_telemetry_gap`)** | `staging` / `marts` | Intervalo restrito no qual `GNRaf` e `Geração de Referência Final` chegam nulos na fonte ONS, preservado como `NULL` sem conversão silenciosa para zero. | Corte zero, erro de ingestão |
| **Geração Verificada** | `ons` / `staging` | Potência média efetivamente medida e injetada na rede pelo ativo no intervalo semi-horário, em `MWmed` (`val_geracao`). | Produção bruta, estimativa |
| **Geração Limitada** | `ons` / `staging` | Teto máximo de geração imposto pelo ONS (`val_geracaolimitada`); nulo significa ausência de limitação ativa e `0.0` significa comando de corte total. | Meta, capacidade |
| **Geração de Referência** | `ons` / `staging` | Estimativa contrafactual bruta de potência sem corte (`val_geracaoreferencia`), mantida apenas para auditoria. | Previsão, referência final |
| **Geração de Referência Final** | `ons` / `staging` | Referência ajustada pelo ONS após critérios operativos e disponibilidade (`val_geracaoreferenciafinal`), usada no *fallback* determinístico de `GNRaf`. | Geração verificada, referência bruta |
| **GNRaf** | `ons` / `marts` | Geração Não Realizada Apurada Final publicada pelo ONS (`val_geracaonaorealizadaapuradafinal`), adotada como métrica primária de potência cortada na v1. | Corte bruto, perda financeira |
| **Razão de Restrição** | `ons` / `marts` | Código `cod_razaorestricao` que classifica a causa do corte (`ENE`: energética; `CNF`: confiabilidade; `REL`: indisponibilidade externa; `PAR`: restrição indicada no Parecer de Acesso; `OUT`: outros). | Motivo genérico, parada programada para `PAR` |
| **Subsistema** | `ons` | Divisão físico-operativa do Sistema Interligado Nacional publicada pelo ONS (`SE`, `S`, `NE`, `N`). | Submercado (use só no contexto CCEE), região |
| **Submercado** | `ccee` / `marts` | Divisão comercial de formação de preços da CCEE (`NORTE`, `NORDESTE`, `SUDESTE`, `SUL`), normalizada para `N`, `NE`, `SE` e `S` no cruzamento analítico. | Subsistema (use só no contexto ONS), zona |
| **CEG** | `ons` | Código Único de Empreendimento de Geração atribuído pela ANEEL (`ceg` no ONS); vem vazio ou `'-'` em `92,81%` a `93,85%` das linhas da spike e não é usado em joins na v1. | ID do ativo, código ONS |
| **Conjunto de Usinas** | `ons` | Agrupamento operacional de parques monitorado pelo ONS sob `id_ons`, frequentemente sem `CEG` individualizado. | Usina individual, parque isolado |
| **Ponto de Geração** | `marts` | Entidade analítica identificada por `id_ons` (e `fonte`) que abrange tanto `Conjunto de Usinas` quanto usinas individuais centralizadas (`TIPO I`, `TIPO II-B` e `TIPO II-C`). | Usina (evita omitir Conjuntos) |
| **PLD Horário** | `ccee` / `marts` | Preço de Liquidação das Diferenças publicado em `R$/MWh` por `Submercado` e hora cheia (`HORA` `0..23` em `America/Sao_Paulo`). | Preço da usina, tarifa nodal, PLD semanal |
| **PLD Médio Cortado** | `marts` | Preço médio ponderado pelo volume cortado em cada hora (`SUM(C_h * P_h) / NULLIF(SUM(C_h), 0)`), distinto da média simples do PLD no período. | PLD médio simples, tarifa média |
| **Covariância Populacional (`COVAR_POP`)** | `marts` | Medida estatística populacional entre corte horário (`C_h`) e preço horário (`P_h`) calculada sobre todas as `N` horas do recorte, incluindo horas com `C_h = 0`. | `COVAR_SAMP`, covariância amostral |
| **Erro de Perfil Horário (`eps_perfil_rs`)** | `marts` | Diferença entre a valoração uniforme pelo PLD médio e a valoração horária real (`V_unif - V_real = -N * COVAR_POP(C, P)`). | Erro de arredondamento, spread médio |
| **Exposição Marginal ao PLD (`valor_estimado_rs`)** | `marts` | Valor bruto em `R$` calculado multiplicando a energia cortada horária pelo `PLD Horário` do `Submercado`, sempre segmentado por `cod_razaorestricao`. | Ressarcimento `ESS`, prejuízo contábil oficial |
| **Janela Dual-Source** | `marts` | Período consolidado a partir de `2024-04-01` com disponibilidade simultânea de eólica e solar, segregado do contexto apenas eólico (`2021-10-01` a `2024-03-31`). | Histórico total misturado |
| **Manifest** | `ingestion` | Registro append-only (`manifest.jsonl`) com URL, gatilho remoto (`ETag`/`LastModified`), `SHA-256` local, contagem de linhas, schema e status de cada coleta. | Cache, log solto |
| **Revisão Retroativa** | `ingestion` / `marts` | Alteração de conteúdo publicada pelo ONS ou CCEE em competência já coletada, detectada via divergência de `SHA-256` e registrada em `audit_revisions.jsonl`. | Erro de download, duplicata |
| **Quarentena** | `ingestion` | Diretório isolado (`data/quarantine/`) para arquivos baixados que falharam na validação, preservando a última publicação íntegra. | Lixo, erro temporário |
| **Snapshot Analítico** | `release` | Publicação imutável da camada Gold em Parquet via GitHub Release datada (`data-vYYYY-MM-DD`) com `manifest.jsonl` e `SHA256SUMS.txt`. | Dump bruto, backup manual |

## Referência Regulatória Mínima

Base verificada em normas oficiais públicas e na spike [2026-12-28-ons-ccee-profiling.md](./spikes/2026-12-28-ons-ccee-profiling.md).

### Códigos `RO-AO.BR.13` (Submódulo 5.13 ONS)

- **`ENE`:** excesso de oferta frente à carga do sistema ou gargalo energético regional.
- **`CNF`:** confiabilidade elétrica e estabilidade eletromecânica do SIN.
- **`REL`:** indisponibilidade externa (falhas, manutenções ou paradas programadas e forçadas em Rede Básica e DITs).
- **`PAR`:** restrição indicada no Parecer de Acesso *(não é parada programada; ausente nas 5 amostras da spike, mantida no domínio)*.
- **`OUT`:** demais classificações previstas pelo ONS *(ausente nas 5 amostras, mantida no domínio)*.
- **Tolerância e escopo (`RO-AO.BR.13` Rev. 09):** tolerância diária de `5%` ou `5 MW` (o que for menor). Em `2025-08`, as bases principais cobriram `99,6%` da eólica centralizada (`Conjuntos`, `TIPO I`, `TIPO II-B`, `TIPO II-C`) e `99,3%` da solar centralizada (`Conjuntos`, `TIPO II-B`), deixando fora `Tipo III` e `MMGD`.

### Regimes de Ressarcimento (Contexto — Fora da v1)

| Regime | Norma | Regra Principal | Status |
| --- | --- | --- | --- |
| **Regime 1 (Ordinário)** | `REN ANEEL nº 1.030/2022` e `nº 1.073/2023` | `REL` acima de `78 h` (`4.680 min`) EOL e `30 h 30 min` (`1.830 min`) UFV/ano via `ESS`. | Fora da v1 (`num_minutos_*` prontos para `v1.1`). |
| **Regime 2 (Retroativo)** | `Lei nº 15.269/2025` e `Portaria MME nº 140/2026` | `01/09/2023`–`25/11/2025`, `REL` + `CNF` (exclui `ENE`), adesão voluntária. | Fora da v1. |
| **Regime 3 (Prospectivo)** | `NT nº 183/2026-SGM/ANEEL` | Barra infinita vs barra real para isolar restrição de rede de sobreoferta. | Fora da v1. |

> **`valor_estimado_rs` não equivale a `ESS`:** representa exposição marginal bruta no MCP ao `PLD Horário` do `Submercado`, sem franquias, contratos bilaterais (`PPA`/`ECONT`) nem medições do `SMF`.

### Limites Regulatórios do PLD (`ANEEL` — Seed Versionado na v1)

| Ano | Ato Oficial | PLD Mín. (`R$/MWh`) | PLD Máx. Estrutural (`R$/MWh`) | PLD Máx. Horário (`R$/MWh`) | Observado na Spike (CCEE) |
| --- | --- | ---: | ---: | ---: | --- |
| `2024` | `Resolução Homologatória ANEEL nº 3.304/2023` *(DOU `22/12/2023`, Proc. `48500.006275/2023-47`)* | `61,07` | `716,80` | `1.470,57` | `61,07` a `1.470,57` |
| `2025` | `Despacho ANEEL nº 3.625/2024` *(Proc. `48500.003545/2024-49`)* | `58,60` | `751,73` | `1.542,23` | `58,60` a `1.421,87` |
| `2026` | `Despacho ANEEL nº 3.850/2025` | `57,31` | `785,27` | `1.611,04` | `57,31` a `1.611,04` |

## Regras de Manutenção

- Use o **mesmo termo** em Issues, specs, tabelas, modelos `dbt`, testes e código.
- **Colisões explícitas:** `Subsistema` pertence ao contexto operativo (`ONS`) enquanto `Submercado` pertence ao contexto comercial (`CCEE`); `Usina` não cobre `Conjunto de Usinas` (use **Ponto de Geração**); `NULL` em `val_geracaolimitada` indica operação normal, enquanto `0.0` indica corte total; `NULL` em `GNRaf` durante intervalo restrito indica **Lacuna de Telemetria**, nunca corte zero.
- Antes de encerrar uma fatia, revise se algum termo novo apareceu ou mudou de sentido.
