# Spec de Fatia — Ingestao Idempotente

<!-- Gate 4 em revisão (Fase 1). Perguntas bloqueantes P-01..P-05 devem ser respondidas pelo spike real na Fase 2 antes de codificar. -->

## Objetivo da Fatia

- **Issue:** _a criar após aprovação da Fase 1_
- **Resumo:** coletar de forma segura, idempotente e auditável os 4 conjuntos de dados abertos (`Restricoes_coff_eolicas`, `Restricoes_coff_fotovoltaica`, `geracao_usina_2_ho`, `PLD_HORARIO` e `SIGA`) em `data/raw/`, registrando `SHA-256` local e metadados em `manifest.jsonl` sem dependências de `pandas`, `polars` ou `pyarrow` no núcleo.
- **Glossário afetado:** `Portal`, `Pacote`, `Recurso`, `Competência`, `Manifest`, `Quarentena` (ver [02-GLOSSARY.md](../02-GLOSSARY.md)).

## Regras de Negócio (EARS)

- **BR-01 (Sempre):** O módulo `src/ingestion/` deve resolver URLs de Recursos dinamicamente via endpoint CKAN `package_show`, sem fixar UUIDs de recurso em código.
- **BR-02 (Sempre):** O cliente HTTP deve aceitar apenas esquema `https`, hosts listados na allowlist do `DatasetSpec` e endereços IP públicos globais em toda requisição inicial e em todo redirecionamento.
- **BR-03 (Quando — evento):** Quando um Recurso existir tanto em Parquet quanto em CSV para a mesma Competência, o seletor deve priorizar o Recurso em Parquet.
- **BR-04 (Se... então — exceção):** Se a resposta HTTP retornar código `200` com `Content-Type` HTML ou assinatura inicial HTML, então o cliente deve rejeitar o payload como inválido e impedir a sobrescrita do arquivo local.
- **BR-05 (Se... então — exceção):** Se a transferência exceder `max_bytes` do `DatasetSpec`, então o cliente deve interromper o stream e remover o arquivo `.tmp` parcial.
- **BR-06 (Se... então — exceção):** Se o arquivo baixado falhar na validação de estrutura ou tiver zero linhas, então o armazenamento deve movê-lo para `data/quarantine/`, preservar a última versão íntegra e gravar `status = "quarantined"` no `Manifest`.
- **BR-07 (Quando — evento):** Quando um novo download íntegro produzir exatamente o mesmo `SHA-256` local do último registro `status = "ok"` (sem `--force-refresh`), o armazenamento deve descartar o `.tmp`, registrar `status = "skipped"` e não reescrever o arquivo final — mesmo que o `ETag` remoto tenha mudado.

## Exemplos Concretos (Gherkin)

```gherkin
# language: pt
Funcionalidade: Ingestão idempotente e resiliente dos portais ONS, CCEE e ANEEL

  Regra: BR-07 — Idempotência por SHA-256 local ignorando ETag multipart

    Cenário: Reexecução de recurso do ONS com ETag alterado mas conteúdo idêntico
      Dado que a competência "2025-01" de "ons_coff_eolica" já possui registro "ok" no manifest com o mesmo SHA-256
      Quando a sincronização for executada sem "--force-refresh" recebendo ETag "xyz-3" diferente de "abc-2"
      Então o sistema descarta o arquivo temporário
      E registra "status = skipped" no manifest sem sobrescrever o arquivo final

  Regra: BR-04 e BR-06 — Proteção contra HTML 200 e preservação da última versão boa

    Cenário: Portal da CCEE retorna página HTML de manutenção com HTTP 200
      Dado que existe um arquivo CSV válido anterior para "ccee_pld_horario"
      Quando a sincronização recebe HTTP 200 com corpo "<html>Erro</html>"
      Então o payload é rejeitado e isolado em quarentena ou erro registrado
      E o arquivo CSV válido anterior permanece intacto

  Regra: BR-02 — Bloqueio de SSRF em redirecionamento HTTP

    Cenário: Redirecionamento aponta para IP interno de metadados
      Dado uma resposta HTTP 302 com Location "http://169.254.169.254/latest/meta-data/"
      Quando o cliente HTTP avaliar o próximo hop
      Então a requisição ao destino é bloqueada com SecurityValidationError
```

## Mudança / Delta *(não aplicável — especificação inicial)*

- **Comportamento anterior:** N/A.
- **Novo comportamento:** N/A.
- **Compatibilidade / migração:** N/A.

## Perguntas em Aberto (bloqueantes antes da Fase 2.2)

- [ ] **P-01:** Como `HEAD`, `If-None-Match`, `ETag` (multipart `-N`), `Last-Modified` e `Content-Length` se comportam de fato em `ons-aws-prod-opendata`, `pda-download.ccee.org.br` e `dadosabertos.aneel.gov.br`? *(Validar no spike — Fase 2.1.)*
- [ ] **P-02:** `Restricoes_coff_eolicas` e `Restricoes_coff_fotovoltaica` são estritamente semi-horários (30 min)? Qual a taxa de nulos em `val_geracaoreferenciafinal`, `val_geracaolimitada` e `cod_razaorestricao`? *(Validar no spike — Fase 2.1.)*
- [ ] **P-03:** Qual o percentual real de `ceg` nulo ou `'-'` em `geracao_usina_2_ho` e qual chave candidata é única? *(Validar no spike — Fase 2.1.)*
- [ ] **P-04:** No `PLD_HORARIO` (2021 a 2026), quais são os valores exatos de `SUBMERCADO`, a faixa de `HORA` (`1..24` vs `0..23`), o delimitador, o separador decimal e o encoding? *(Validar no spike — Fase 2.1.)*
- [ ] **P-05:** No `SIGA`, qual o encoding real (`latin1` ou `utf-8`), o delimitador, a coluna de data de geração (`DatGeracaoConjuntoDados`) e a unicidade de `CodCEG`? *(Validar no spike — Fase 2.1.)*

## Contrato de Interface

- **Entrada:** CLI `argparse` (`list`, `inspect`, `sync --dataset --competencia --data-dir --force-refresh`) + variáveis `CURTAILMENT_DATA_DIR`, `CURTAILMENT_TIMEOUT_S`, `CURTAILMENT_MAX_RETRIES`.
- **Saída esperada:** arquivos em `data/raw/<dataset>/<competencia>/`, linha JSON append-only em `manifest.jsonl`, mensagens operacionais em `stdout` e exit code `0`.
- **Erros previstos:** `SecurityValidationError`, `InvalidPayloadError`, `PortalUnavailableError`, `LookupError` (saída em `stderr`, exit code `1`; uso inválido da CLI retorna `2`).
- **Link de contrato:** [data-contract-template.yaml](../data/_templates/data-contract-template.yaml) *(substituído pelos 4 contratos `*.odcs.yaml` reais após responder `P-01..P-05`).*

<!-- Gate 4: ../../checklists/quality-gates.md#gate-4--especificação-e-contratos -->
