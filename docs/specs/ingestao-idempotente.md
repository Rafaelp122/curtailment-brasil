# Spec de Fatia — Ingestao Idempotente

- **Status:** `Aprovado` <!-- Gate 3/4 aprovado em 2026-12-29 (P-01..P-05 respondidas pela spike de 2026-12-28). -->

## Objetivo da Fatia

- **Issue:** [#1](https://github.com/Rafaelp122/curtailment-brasil/issues/1)
- **Resumo:** coletar de forma segura, idempotente e auditável os 2 portais públicos da v1 (`ONS S3`: `restricao_coff_eolica_tm` e `restricao_coff_fotovoltaica_tm`; `CCEE CKAN`: `pld_horario`), registrando `SHA-256` local em `manifest.jsonl` e revisões retroativas em `audit_revisions`, usando apenas `httpx` e `tenacity` em `src/ingestion/` (validação estrutural via `DuckDB`).
- **Glossário afetado:** `Portal`, `Pacote`, `Recurso`, `Competência`, `Manifest`, `Revisão Retroativa`, `Quarentena` (ver [02-GLOSSARY.md](../02-GLOSSARY.md)).

## Regras de Negócio (EARS)

- **BR-01 (Sempre):** O cliente HTTP deve aceitar apenas esquema `https`, hosts listados na allowlist (`ons-aws-prod-opendata.s3.amazonaws.com`, `dadosabertos.ccee.org.br`, `pda-download.ccee.org.br`) e endereços IP públicos globais em toda requisição inicial e em todo redirecionamento.
- **BR-02 (Quando — evento):** Quando coletar o **ONS S3**, o módulo `src/ingestion/sources.py` deve listar os Parquets via prefixo S3 e enviar `HEAD` antes do `GET`, pulando o download quando `ETag` e `LastModified` coincidirem com o último registro `status ∈ {"ok", "revised"}` do `Manifest` (sem `--force-refresh`).
- **BR-03 (Quando — evento):** Quando coletar a **CCEE**, o módulo `src/ingestion/sources.py` deve resolver as URLs CSV via `package_show` sem fixar UUIDs, **ignorar `HEAD` (HTTP `405`) e `last_modified` do CKAN** e executar `GET` direto dos CSVs anuais.
- **BR-04 (Se... então — exceção):** Se a resposta HTTP retornar código `200` com `Content-Type` HTML ou assinatura inicial HTML, então o cliente deve rejeitar o payload como inválido e impedir a sobrescrita do arquivo local.
- **BR-05 (Se... então — exceção):** Se a transferência exceder `max_bytes` (`50 MB` padrão na v1), então o cliente deve interromper o stream e remover o arquivo `.tmp` parcial.
- **BR-06 (Se... então — exceção):** Se o arquivo baixado falhar na validação de estrutura via `DuckDB`, tiver zero linhas ou divergir da allowlist explícita (`25` colunas ONS, `6` colunas CCEE), então o armazenamento deve movê-lo para `data/quarantine/`, preservar a última versão íntegra e gravar `status = "quarantined"` no `Manifest`.
- **BR-07 (Quando — evento):** Quando um download íntegro produzir exatamente o mesmo `SHA-256` local do último registro `status ∈ {"ok", "revised"}` (sem `--force-refresh`), o armazenamento deve descartar o `.tmp` (se o arquivo íntegro já existir localmente), registrar `status = "skipped"` e não gravar revisão — mesmo que o `ETag` multipart tenha mudado.
- **BR-08 (Quando — evento):** Quando um download íntegro produzir `SHA-256` local diferente do último registro `status ∈ {"ok", "revised"}` para a mesma `(source, competencia)`, o armazenamento deve substituir o arquivo atomicamente (`.tmp` + `os.replace`), registrar `status = "revised"` no `Manifest` e acrescentar linha em `audit_revisions.jsonl` com hash anterior e novo.

## Exemplos Concretos (Gherkin)

```gherkin
# language: pt
Funcionalidade: Ingestão idempotente e auditoria de revisões de ONS e CCEE

  Regra: BR-07 — Idempotência por SHA-256 local ignorando ETag multipart

    Cenário: Reexecução de recurso do ONS com ETag alterado mas conteúdo idêntico
      Dado que a competência "2025-08" de "ons_eol" já possui registro "ok" no manifest com o mesmo SHA-256
      Quando a sincronização recebe ETag "xyz-3" diferente de "bb0dcd901387e3ce2dec26dc0855816f-2" mas baixa os mesmos bytes
      Então o sistema descarta o arquivo temporário
      E registra "status = skipped" no manifest sem gravar revisão em audit_revisions.jsonl

  Regra: BR-03 e BR-08 — Detecção de revisão na CCEE sem depender de HEAD nem last_modified

    Cenário: CSV de 2026 da CCEE recebe novos dias mantendo last_modified antigo no CKAN
      Dado que "pld_horario_2026" no CKAN ainda reporta "2026-06-09T16:37:15"
      Quando a sincronização executa GET direto sem enviar HEAD
      E o novo CSV válido gera SHA-256 diferente do manifest anterior
      Então o arquivo é substituído atomicamente
      E o sistema registra "status = revised" no manifest e uma linha em audit_revisions.jsonl

  Regra: BR-04 e BR-06 — Proteção contra HTML 200 e preservação da última versão boa

    Cenário: Portal da CCEE retorna página HTML de manutenção com HTTP 200
      Dado que existe um arquivo CSV válido anterior para "ccee_pld"
      Quando a sincronização recebe HTTP 200 com corpo "<html>Erro</html>"
      Então o payload é rejeitado e isolado em data/quarantine/
      E o arquivo CSV válido anterior permanece intacto

  Regra: BR-01 — Bloqueio de SSRF em redirecionamento HTTP

    Cenário: Redirecionamento aponta para IP interno de metadados
      Dado uma resposta HTTP 302 com Location "http://169.254.169.254/latest/meta-data/"
      Quando o cliente HTTP avaliar o próximo hop
      Então a requisição ao destino é bloqueada com SecurityValidationError
```

## Mudança / Delta *(pós-spike de 2026-12-28)*

- **Comportamento anterior:** spec original cobria 4 fontes (`ONS` + `geracao_usina_2_ho` + `CCEE` + `SIGA/ANEEL`) via CKAN genérico.
- **Novo comportamento:** v1 enxugada para `ONS S3` (`HEAD`/`ETag` gatilho) + `CCEE CKAN` (`GET` direto sem `HEAD`), allowlist `25`/`6` e trilha `audit_revisions`.
- **Compatibilidade / migração:** N/A (pré-implementação).

## Perguntas Respondidas pela Spike ([2026-12-28-ons-ccee-profiling.md](../spikes/2026-12-28-ons-ccee-profiling.md))

- [x] **P-01:** ONS S3 responde `HEAD 200`, `If-None-Match 304`, `6/63` `ETag` multipart `-2` em EOL e `LastModified = 2026-12-23` em `60/60` EOL e `30/30` UFV até `2026-09`. CCEE `pda-download` responde **`HEAD 405`** e `last_modified` do CKAN está defasado (`2026-06-09` com dados até `2026-12-29`).
- [x] **P-02:** `restricao_coff_*_tm` são estritamente semi-horários (`48/48` patamares, `bad_min = 0`), `25` colunas uniformes desde `2021_10` com `GNRaf` e `num_minutos_*`, matriz `2×2` sem linhas unilaterais e `0,43%` a `21,63%` de nulos em `G_Ref_Final`/`GNRaf` por motivo (exigindo `has_telemetry_gap`).
- [x] **P-03:** Cobertura de `restricao_coff_*_tm` vs `geracao_usina_2_ho` (`2025-08`) é `99,6%` (EOL) e `99,3%` (UFV) sobre geração centralizada (`geracao_usina_2_ho` removida da v1); `ceg` vazio/`'-'` em `92,81%–93,85%` das linhas.
- [x] **P-04:** `pld_horario` (`2021–2026`) é CSV `utf-8`, `;`, decimal ponto (`.`), `SUBMERCADO` por extenso (`NORTE`, `NORDESTE`, `SUDESTE`, `SUL`) e `HORA` `0..23` (`'00'` em `2021`/`2024`, `'0'` em `2025`/`2026`).
- [x] **P-05:** `SIGA/ANEEL` removida da v1; limites anuais do `PLD` entram como seed versionado no Git (`dbt seed`).

## Contrato de Interface

- **Entrada:** CLI `argparse` (`sync --source ons_eol|ons_ufv|ccee_pld|all --competencia YYYY-MM|YYYY --data-dir PATH --force-refresh`) + variáveis `CURTAILMENT_DATA_DIR`, `CURTAILMENT_RAW_DIR`, `CURTAILMENT_TIMEOUT_S`, `CURTAILMENT_MAX_RETRIES`, `CURTAILMENT_MAX_BYTES`.
- **Saída esperada:** arquivos em `data/raw/<source>/<competencia>/`, linha JSON append-only em `manifest.jsonl` (`run_id` com `GITHUB_RUN_ID` e `GITHUB_RUN_ATTEMPT` no Actions), linha em `audit_revisions.jsonl` quando `status == "revised"`, mensagens operacionais em `stdout` e exit code `0`.
- **Erros previstos:** `SecurityValidationError`, `InvalidPayloadError`, `PortalUnavailableError` (saída em `stderr`, exit code `1`; uso inválido da CLI retorna `2`).
- **Link de contrato:** [bronze-manifest.odcs.yaml](../data/contracts/bronze-manifest.odcs.yaml), [sttm-bronze-manifest.csv](../data/sttm-bronze-manifest.csv), [audit-revisions.odcs.yaml](../data/contracts/audit-revisions.odcs.yaml) e [sttm-audit-revisions.csv](../data/sttm-audit-revisions.csv).

<!-- Gate 4: ../../checklists/quality-gates.md#gate-4--especificação-e-contratos -->
