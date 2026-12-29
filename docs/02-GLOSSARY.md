# Glossário do Domínio (Linguagem Ubíqua)

- **Status:** `Rascunho` <!-- Revisar e alinhar após aprovação do Gate 1 e resultados do spike. -->

| Termo | Contexto / Módulo | Definição Clara (1 frase) | Termos a Evitar (Sinônimos / Ambiguidades) |
| --- | --- | --- | --- |
| **Portal** | `ingestion` | Instância pública CKAN de um órgão do setor elétrico brasileiro (`ons`, `ccee` ou `aneel`). | Site, órgão, API |
| **Pacote** | `ingestion` | Conjunto lógico de dados publicado em um Portal, resolvido dinamicamente pelo slug no endpoint `package_show`. | Produto, base, tabela |
| **Recurso** | `ingestion` | Arquivo específico (Parquet ou CSV) pertencente a um Pacote, identificado em tempo de execução por `resource_id` e URL. | Endpoint, dump, dataset |
| **Competência** | `ingestion` / `marts` | Período de referência energética de uma partição (`YYYY-MM` no ONS, `YYYY` na CCEE ou `latest` no SIGA). | Data, mês, referência |
| **Curtailment (`Constrained-off`)** | `dominio` / `marts` | Energia potencial renovável (eólica ou solar) não injetada na rede por restrição operativa comandada pelo ONS em intervalo ativo. | Perda genérica, apagão, corte financeiro |
| **Geração Verificada** | `ons` / `staging` | Potência média efetivamente medida e injetada na rede pelo ativo durante o intervalo, em `MWmed` (`val_geracao`). | Produção bruta, estimativa |
| **Geração Limitada** | `ons` / `staging` | Teto máximo de geração imposto em tempo real pelo ONS (`val_geracaolimitada`); quando nulo, não houve limitação ativa. | Meta, capacidade |
| **Geração de Referência** | `ons` / `staging` | Estimativa contrafactual bruta de potência que o ativo geraria sem corte, baseada em vento ou irradiância (`val_geracaoreferencia`). | Previsão, referência final |
| **Geração de Referência Final** | `ons` / `staging` | Referência ajustada pelo ONS após critérios de disponibilidade eletromecânica e tolerâncias regulatórias (`val_geracaoreferenciafinal`). | Geração verificada, referência bruta |
| **Razão de Restrição** | `ons` / `marts` | Código que classifica a causa do corte (`REL`: indisponibilidade externa, incluindo paradas na transmissão; `CNF`: confiabilidade; `ENE`: energética; `PAR`: restrição indicada no Parecer de Acesso; `OUT`: outros). | Motivo genérico, tipo de erro, parada programada para `PAR` |
| **Subsistema** | `ons` | Divisão físico-operativa do Sistema Interligado Nacional publicada pelo ONS (`SE`, `S`, `NE`, `N`). | Submercado (use só no contexto CCEE), região |
| **Submercado** | `ccee` / `marts` | Divisão comercial de formação de preços utilizada pela CCEE para apurar o `PLD Horário` (`SE`, `S`, `NE`, `N`). | Subsistema (use só no contexto ONS), zona |
| **CEG** | `aneel` / `ons` | Código Único de Empreendimento de Geração atribuído pela ANEEL (`CodCEG` no `SIGA` e `ceg` no ONS); pode vir nulo ou `'-'` em agregações. | ID do ativo, código ONS |
| **Conjunto de Usinas** | `ons` | Agrupamento operacional de parques monitorado pelo ONS sob `id_ons`, frequentemente sem `CEG` individualizado. | Usina individual, parque isolado |
| **Ponto de Geração** | `marts` | Entidade conformada (`dim_ponto_geracao`) identificada por `sk_ponto_geracao` que representa tanto uma usina individual quanto um Conjunto de Usinas. | Usina (evita omitir Conjuntos) |
| **PLD Horário** | `ccee` / `marts` | Preço de Liquidação das Diferenças publicado em `R$/MWh` por Submercado e por hora cheia desde 2021. | Preço da usina, tarifa nodal, PLD semanal |
| **Manifest** | `ingestion` | Registro append-only (`manifest.jsonl`) contendo metadados, `SHA-256` local, contagem de linhas, hash de schema e status de cada coleta. | Cache, log solto |
| **Quarentena** | `ingestion` | Diretório isolado (`data/quarantine/`) para arquivos baixados que falharam na validação, preservando a última publicação íntegra. | Lixo, erro temporário |
| **Snapshot Prospectivo** | `dbt` / `marts` | Histórico `SCD Tipo 2` construído sobre coletas diárias futuras do `SIGA` a partir de `T0`, sem reconstruir passado anterior. | Backfill histórico do SIGA |

## Regras de Manutenção

- Use o **mesmo termo** em Issues, specs, tabelas, modelos `dbt`, testes e código.
- **Colisões explícitas:** `Subsistema` pertence ao contexto operativo (`ONS`) enquanto `Submercado` pertence ao contexto comercial (`CCEE`); `Usina` não cobre `Conjunto de Usinas` — em joins analíticos use **Ponto de Geração**.
- Antes de encerrar uma fatia, revise se algum termo novo apareceu ou mudou de sentido.
