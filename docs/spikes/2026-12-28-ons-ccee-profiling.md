# Spike S3/CKAN — Relatório de Profiling Real

## 1. Inventário S3 `ons-aws-prod-opendata` (Parquet & LastModified)

- `dataset/restricao_coff_eolica_tm/`: 192 objetos totais, **63 parquet** (210.1 MB), multipart ETag: **6/63**, primeiro=`RESTRICAO_COFF_EOLICA_2021_10.parquet`, último=`RESTRICAO_COFF_EOLICA_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-12-23 (61), 2026-12-28 (2)
- `dataset/restricao_coff_fotovoltaica_tm/`: 102 objetos totais, **33 parquet** (38.0 MB), multipart ETag: **0/33**, primeiro=`RESTRICAO_COFF_FOTOVOLTAICA_2024_04.parquet`, último=`RESTRICAO_COFF_FOTOVOLTAICA_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-12-23 (31), 2026-12-28 (2)
- `dataset/restricao_coff_eolica_intrasemihora/`: 192 objetos totais, **63 parquet** (23.0 MB), multipart ETag: **0/63**, primeiro=`COFF_USI_EOLICAS_INTRASEMIHORA_2021_10.parquet`, último=`COFF_USI_EOLICAS_INTRASEMIHORA_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-09-08 (7), 2026-09-10 (4), 2026-09-11 (20), 2026-09-15 (27), 2026-09-30 (1), 2026-10-31 (1), 2026-11-30 (1), 2026-12-28 (2)
- `dataset/restricao_coff_fotovoltaica_intrasemihora/`: 102 objetos totais, **33 parquet** (5.8 MB), multipart ETag: **0/33**, primeiro=`COFF_USI_FOTOVOLTAICA_INTRASEMIHORA_2024_04.parquet`, último=`COFF_USI_FOTOVOLTAICA_INTRASEMIHORA_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-09-08 (7), 2026-09-10 (4), 2026-09-11 (17), 2026-09-30 (1), 2026-10-31 (1), 2026-11-30 (1), 2026-12-28 (2)
- `dataset/restricao_coff_eolica_detail_tm/`: 192 objetos totais, **63 parquet** (720.6 MB), multipart ETag: **63/63**, primeiro=`RESTRICAO_COFF_EOLICA_DETAIL_2021_10.parquet`, último=`RESTRICAO_COFF_EOLICA_DETAIL_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-12-23 (61), 2026-12-28 (2)
- `dataset/restricao_coff_fotovoltaica_detail_tm/`: 102 objetos totais, **33 parquet** (167.7 MB), multipart ETag: **17/33**, primeiro=`RESTRICAO_COFF_FOTOVOLTAICA_DETAIL_2024_04.parquet`, último=`RESTRICAO_COFF_FOTOVOLTAICA_DETAIL_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-12-23 (31), 2026-12-28 (2)
- `dataset/geracao_usina_2_ho/`: 249 objetos totais, **82 parquet** (709.8 MB), multipart ETag: **20/82**, primeiro=`GERACAO_USINA-2_2000.parquet`, último=`GERACAO_USINA-2_2026_12.parquet`
  - Últimas datas `LastModified` (parquet): 2026-03-31 (1), 2026-04-30 (1), 2026-05-31 (1), 2026-06-30 (1), 2026-07-31 (1), 2026-08-31 (1), 2026-09-30 (1), 2026-10-31 (1), 2026-11-30 (1), 2026-12-28 (2)

### Checagem da suposta revisão retroativa de `2026-12-23`

- **EOL** (`<=2026-09`): {'2026-12-23': 60}
- **EOL** (`>=2026-10`): {'2026-12-23': 1, '2026-12-28': 2}
- **UFV** (`<=2026-09`): {'2026-12-23': 30}
- **UFV** (`>=2026-10`): {'2026-12-23': 1, '2026-12-28': 2}

### HEAD probe ONS (`dataset/restricao_coff_eolica_tm/RESTRICAO_COFF_EOLICA_2025_08.parquet`)
- {'status': '200', 'content_type': 'binary/octet-stream', 'content_length': '5694972', 'etag': 'bb0dcd901387e3ce2dec26dc0855816f-2', 'is_multipart': 'yes', 'last_modified': 'Wed, 23 Dec 2026 13:33:33 GMT', 'accept_ranges': 'bytes', 'if_none_match_status': '304'}


## 2. Evolução de Schema (Parquets reais ONS)

- **EOL 2021_10** (`RESTRICAO_COFF_EOLICA_2021_10.parquet`, 188,976 linhas, 2.05 MB, LM=2026-12-23, ETag=539aeff7e820754dd7335eead7f0d32f, sha256=ff461bee5cde...)
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **EOL 2024_04** (`RESTRICAO_COFF_EOLICA_2024_04.parquet`, 228,960 linhas, 2.74 MB, LM=2026-12-23, ETag=348477295dccdb73cf082a4f479e9fb8, sha256=41e64899ffc7...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **EOL 2025_08** (`RESTRICAO_COFF_EOLICA_2025_08.parquet`, 229,152 linhas, 5.69 MB, LM=2026-12-23, ETag=bb0dcd901387e3ce2dec26dc0855816f-2, sha256=7ab1ae2219ed...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **EOL 2026_08** (`RESTRICAO_COFF_EOLICA_2026_08.parquet`, 227,664 linhas, 5.66 MB, LM=2026-12-23, ETag=22dc2a4d9feef6fef1a26380aa747c88-2, sha256=5565237b57a7...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **EOL 2026_10** (`RESTRICAO_COFF_EOLICA_2026_10.parquet`, 226,128 linhas, 5.13 MB, LM=2026-12-23, ETag=a782c387ae03e0779b8a5d7b7a4c546a, sha256=4d0fb32142ed...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **EOL 2026_12** (`RESTRICAO_COFF_EOLICA_2026_12.parquet`, 198,288 linhas, 4.36 MB, LM=2026-12-28, ETag=ef52cd8dd2bcb77f95530557b609107f, sha256=da7a46684fad...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **UFV 2024_04** (`RESTRICAO_COFF_FOTOVOLTAICA_2024_04.parquet`, 79,776 linhas, 0.58 MB, LM=2026-12-23, ETag=61d6441ee1ae45ecec4e107a0f7e779b, sha256=33a5b7ce9ffb...)
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **UFV 2025_08** (`RESTRICAO_COFF_FOTOVOLTAICA_2025_08.parquet`, 96,720 linhas, 1.31 MB, LM=2026-12-23, ETag=e51ac008d595bed2acd0b0405f8bed6c, sha256=68de6c136818...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **UFV 2026_08** (`RESTRICAO_COFF_FOTOVOLTAICA_2026_08.parquet`, 121,536 linhas, 1.68 MB, LM=2026-12-23, ETag=41446a4880d6493dd44103010553ad82, sha256=3f1f28811b37...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **UFV 2026_10** (`RESTRICAO_COFF_FOTOVOLTAICA_2026_10.parquet`, 124,992 linhas, 1.93 MB, LM=2026-12-23, ETag=10c79f87b8929934033bf5140e793d51, sha256=6e9be04e193e...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`
- **UFV 2026_12** (`RESTRICAO_COFF_FOTOVOLTAICA_2026_12.parquet`, 110,208 linhas, 1.66 MB, LM=2026-12-28, ETag=657aae9bf489f101f3e929c96eec0714, sha256=74a046a614f9...) | +[] -[]
  - Colunas: `[('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('din_instante', 'TIMESTAMP'), ('val_geracao', 'DOUBLE'), ('val_geracaolimitada', 'DOUBLE'), ('val_disponibilidade', 'DOUBLE'), ('val_geracaoreferencia', 'DOUBLE'), ('val_geracaoreferenciafinal', 'DOUBLE'), ('cod_razaorestricao', 'VARCHAR'), ('cod_origemrestricao', 'VARCHAR'), ('dsc_restricao', 'VARCHAR'), ('id_pontoconexao', 'VARCHAR'), ('nom_pontoconexao', 'VARCHAR'), ('nom_agenteoperador', 'VARCHAR'), ('val_geracaonaorealizadaapurada', 'DOUBLE'), ('val_geracaonaorealizadaapuradafinal', 'DOUBLE'), ('num_minutos_rel', 'BIGINT'), ('num_minutos_cnf', 'BIGINT'), ('num_minutos_ene', 'BIGINT'), ('num_minutos_restricao', 'BIGINT')]`
  - GNRaf cols: `['val_geracaonaorealizadaapurada', 'val_geracaonaorealizadaapuradafinal']` | Minutos cols: `['num_minutos_rel', 'num_minutos_cnf', 'num_minutos_ene', 'num_minutos_restricao']`

## 3. Matriz 2×2, `PAR`, `GNRaf`, `num_minutos_*`, `CEG` e Cobertura

### Amostra `EOL_2025_08`
- Matriz 2×2 `(lim_null, raz_null, n)`: `[(False, False, 129328), (True, True, 99824)]`
- Por `cod_razaorestricao` `(razao, n, lim_zero, lim_null, ref_final_null, gnraf_nn, gnraf_mwh, fallback_mwh)`:
  - `('<NULL>', 99824, 0, 99824, 99824, 0, 0.0, 0.0)`
  - `('ENE', 62580, 4813, 0, 3426, 59154, 1312427.01, 1312427.01)`
  - `('CNF', 61815, 1638, 0, 3754, 58061, 926557.75, 926557.75)`
  - `('REL', 4933, 781, 0, 272, 4661, 141245.25, 141245.25)`
- `num_minutos_*` cols=`['num_minutos_cnf', 'num_minutos_ene', 'num_minutos_rel', 'num_minutos_restricao']` stats=`(0, 30, 129328, 0, 30, 129328, 0, 30, 129328, 1, 30, 129328, 0)`
- PK/CEG/Tempo `(n, uniq_id_ts, n_ativos, n_dias, ceg_empty, min_ts, max_ts, bad_min, total_ver_mwh)`: `(229152, 229152, 154, 31, 212784, datetime.datetime(2025, 8, 1, 0, 0), datetime.datetime(2025, 8, 31, 23, 30), 0, 11263428.33)`
- Cobertura `(ativo_dias, com_48_pat, ativos_sem_corte_no_mes, total_ativos)`: `(4774, 4774, 0, 154)`
- `id_subsistema`: `['N', 'NE', 'S', 'SE']`

### Amostra `EOL_2026_08`
- Matriz 2×2 `(lim_null, raz_null, n)`: `[(False, False, 119604), (True, True, 108060)]`
- Por `cod_razaorestricao` `(razao, n, lim_zero, lim_null, ref_final_null, gnraf_nn, gnraf_mwh, fallback_mwh)`:
  - `('<NULL>', 108060, 0, 108060, 108060, 0, 0.0, 0.0)`
  - `('ENE', 71607, 5173, 0, 1936, 69671, 1762745.7, 1762745.7)`
  - `('CNF', 41009, 128, 0, 447, 40562, 1055173.64, 1055173.64)`
  - `('REL', 6988, 4118, 0, 1257, 5731, 190937.35, 190937.35)`
- `num_minutos_*` cols=`['num_minutos_cnf', 'num_minutos_ene', 'num_minutos_rel', 'num_minutos_restricao']` stats=`(0, 30, 119604, 0, 30, 119604, 0, 30, 119604, 1, 30, 119604, 0)`
- PK/CEG/Tempo `(n, uniq_id_ts, n_ativos, n_dias, ceg_empty, min_ts, max_ts, bad_min, total_ver_mwh)`: `(227664, 227664, 153, 31, 211296, datetime.datetime(2026, 8, 1, 0, 0), datetime.datetime(2026, 8, 31, 23, 30), 0, 11041488.16)`
- Cobertura `(ativo_dias, com_48_pat, ativos_sem_corte_no_mes, total_ativos)`: `(4743, 4743, 0, 153)`
- `id_subsistema`: `['N', 'NE', 'S', 'SE']`

### Amostra `EOL_2026_12`
- Matriz 2×2 `(lim_null, raz_null, n)`: `[(False, False, 81206), (True, True, 117082)]`
- Por `cod_razaorestricao` `(razao, n, lim_zero, lim_null, ref_final_null, gnraf_nn, gnraf_mwh, fallback_mwh)`:
  - `('<NULL>', 117082, 0, 117082, 117082, 0, 0.0, 0.0)`
  - `('ENE', 63842, 2086, 0, 1204, 62638, 1194446.34, 1194446.34)`
  - `('CNF', 14344, 13, 0, 61, 14283, 152927.12, 152927.12)`
  - `('REL', 3020, 35, 0, 15, 3005, 40911.19, 40911.19)`
- `num_minutos_*` cols=`['num_minutos_cnf', 'num_minutos_ene', 'num_minutos_rel', 'num_minutos_restricao']` stats=`(0, 30, 81206, 0, 30, 81206, 0, 30, 81206, 1, 30, 81206, 0)`
- PK/CEG/Tempo `(n, uniq_id_ts, n_ativos, n_dias, ceg_empty, min_ts, max_ts, bad_min, total_ver_mwh)`: `(198288, 198288, 153, 27, 184032, datetime.datetime(2026, 12, 1, 0, 0), datetime.datetime(2026, 12, 27, 23, 30), 0, 8814584.05)`
- Cobertura `(ativo_dias, com_48_pat, ativos_sem_corte_no_mes, total_ativos)`: `(4131, 4131, 0, 153)`
- `id_subsistema`: `['N', 'NE', 'S', 'SE']`

### Amostra `UFV_2025_08`
- Matriz 2×2 `(lim_null, raz_null, n)`: `[(False, False, 35863), (True, True, 60857)]`
- Por `cod_razaorestricao` `(razao, n, lim_zero, lim_null, ref_final_null, gnraf_nn, gnraf_mwh, fallback_mwh)`:
  - `('<NULL>', 60857, 0, 60857, 60857, 0, 0.0, 0.0)`
  - `('ENE', 21720, 996, 0, 4500, 17220, 405572.75, 405572.75)`
  - `('CNF', 13171, 548, 0, 2849, 10322, 210451.61, 210451.61)`
  - `('REL', 972, 192, 0, 167, 805, 23008.63, 23008.63)`
- `num_minutos_*` cols=`['num_minutos_cnf', 'num_minutos_ene', 'num_minutos_rel', 'num_minutos_restricao']` stats=`(0, 30, 35863, 0, 30, 35863, 0, 30, 35863, 1, 30, 35863, 0)`
- PK/CEG/Tempo `(n, uniq_id_ts, n_ativos, n_dias, ceg_empty, min_ts, max_ts, bad_min, total_ver_mwh)`: `(96720, 96720, 65, 31, 90768, datetime.datetime(2025, 8, 1, 0, 0), datetime.datetime(2025, 8, 31, 23, 30), 0, 2400182.9)`
- Cobertura `(ativo_dias, com_48_pat, ativos_sem_corte_no_mes, total_ativos)`: `(2015, 2015, 0, 65)`
- `id_subsistema`: `['NE', 'SE']`

### Amostra `UFV_2026_12`
- Matriz 2×2 `(lim_null, raz_null, n)`: `[(False, False, 33315), (True, True, 76893)]`
- Por `cod_razaorestricao` `(razao, n, lim_zero, lim_null, ref_final_null, gnraf_nn, gnraf_mwh, fallback_mwh)`:
  - `('<NULL>', 76893, 0, 76893, 76893, 0, 0.0, 0.0)`
  - `('ENE', 31455, 464, 0, 1610, 29845, 819497.54, 819497.54)`
  - `('CNF', 1132, 5, 0, 9, 1123, 13519.58, 13519.58)`
  - `('REL', 728, 10, 0, 27, 701, 31556.36, 31556.36)`
- `num_minutos_*` cols=`['num_minutos_cnf', 'num_minutos_ene', 'num_minutos_rel', 'num_minutos_restricao']` stats=`(0, 30, 33315, 0, 30, 33315, 0, 30, 33315, 1, 30, 33315, 0)`
- PK/CEG/Tempo `(n, uniq_id_ts, n_ativos, n_dias, ceg_empty, min_ts, max_ts, bad_min, total_ver_mwh)`: `(110208, 110208, 86, 27, 102912, datetime.datetime(2026, 12, 1, 0, 0), datetime.datetime(2026, 12, 27, 23, 30), 0, 3711897.66)`
- Cobertura `(ativo_dias, com_48_pat, ativos_sem_corte_no_mes, total_ativos)`: `(2296, 2296, 0, 86)`
- `id_subsistema`: `['NE', 'SE']`

## 4. Comparação com `geracao_usina_2_ho` (2025-08)
- Colunas: `[('din_instante', 'TIMESTAMP'), ('id_subsistema', 'VARCHAR'), ('nom_subsistema', 'VARCHAR'), ('id_estado', 'VARCHAR'), ('nom_estado', 'VARCHAR'), ('cod_modalidadeoperacao', 'VARCHAR'), ('nom_tipousina', 'VARCHAR'), ('nom_tipocombustivel', 'VARCHAR'), ('nom_usina', 'VARCHAR'), ('id_ons', 'VARCHAR'), ('ceg', 'VARCHAR'), ('val_geracao', 'VARCHAR')]`
- `('EOLIELÉTRICA', 'Conjunto de Usinas', 143, 11165881.77)`
- `('EOLIELÉTRICA', 'Pequenas Usinas (Tipo III)', 14, 374605.52)`
- `('EOLIELÉTRICA', 'TIPO I', 7, 72050.39)`
- `('EOLIELÉTRICA', 'TIPO II-B', 4, 36341.39)`
- `('EOLIELÉTRICA', 'TIPO II-C', 3, 39113.16)`
- `('FOTOVOLTAICA', 'Conjunto de Usinas', 62, 2401832.34)`
- `('FOTOVOLTAICA', 'Pequenas Usinas (MMGD)', 38, 4842840.39)`
- `('FOTOVOLTAICA', 'Pequenas Usinas (Tipo III)', 11, 37056.89)`
- `('FOTOVOLTAICA', 'TIPO II-B', 4, 15831.19)`

## 5. CCEE `pld_horario` (CKAN)

- Sucesso API: `True`, total recursos: **7**
  - `pld_historico_semanal_2001_2020` | fmt=`CSV` | ds=`True` | LM=`2025-07-14T14:34:19` | `https://pda-download.ccee.org.br/lmj9cIypRAe_AOjGlxi61g/content`
  - `pld_horario_2021` | fmt=`CSV` | ds=`True` | LM=`2025-07-14T14:18:33` | `https://pda-download.ccee.org.br/SMpDR_R7SCOOj6pMbk1BJg/content`
  - `pld_horario_2022` | fmt=`CSV` | ds=`True` | LM=`2025-07-14T14:19:17` | `https://pda-download.ccee.org.br/0YTnGY1jRb-tarnKnSNT9g/content`
  - `pld_horario_2023` | fmt=`CSV` | ds=`True` | LM=`2025-07-14T14:19:48` | `https://pda-download.ccee.org.br/HH4Xegm7R56M_H4qPNOvaw/content`
  - `pld_horario_2024` | fmt=`CSV` | ds=`True` | LM=`2025-07-14T14:20:12` | `https://pda-download.ccee.org.br/rMsBwN6TT-WUW2_LbGUvkw/content`
  - `pld_horario_2025` | fmt=`CSV` | ds=`True` | LM=`2025-12-30T18:38:55` | `https://pda-download.ccee.org.br/korJMXwpSLGyVlpRMQWduA/content`
  - `pld_horario_2026` | fmt=`CSV` | ds=`True` | LM=`2026-06-09T16:37:15` | `https://pda-download.ccee.org.br/6A5wq97KTCWv_bvs3CqsQQ/content`

### HEAD probe CCEE (`pld_horario_2026`)
- {'status': '405', 'content_type': 'application/json;charset=UTF-8', 'content_length': '0', 'etag': '', 'is_multipart': 'no', 'last_modified': '', 'accept_ranges': '', 'if_none_match_status': 'n/a'}

- **`pld_horario_2021`**: 35,040 linhas, 1.31 MB, enc=`utf-8`, sep=`;`, cols=`['MES_REFERENCIA', 'SUBMERCADO', 'PERIODO_COMERCIALIZACAO', 'DIA', 'HORA', 'PLD_HORA']`
  - Exemplo: `[('202101', 'NORDESTE', '1', '01', '00', '204.36'), ('202101', 'NORTE', '1', '01', '00', '204.37')]`
  - `SUBMERCADO`: `['NORDESTE', 'NORTE', 'SUDESTE', 'SUL']` | `(minH, maxH, minPC, maxPC, minPLD, maxPLD, minMes, maxMes)`: `(0, 23, 1, 744, 49.77, 1128.72, '202101', '202112')`
- **`pld_horario_2024`**: 35,136 linhas, 1.29 MB, enc=`utf-8`, sep=`;`, cols=`['MES_REFERENCIA', 'SUBMERCADO', 'PERIODO_COMERCIALIZACAO', 'DIA', 'HORA', 'PLD_HORA']`
  - Exemplo: `[('202401', 'NORDESTE', '1', '01', '00', '61.07'), ('202401', 'NORTE', '1', '01', '00', '61.07')]`
  - `SUBMERCADO`: `['NORDESTE', 'NORTE', 'SUDESTE', 'SUL']` | `(minH, maxH, minPC, maxPC, minPLD, maxPLD, minMes, maxMes)`: `(0, 23, 1, 744, 61.07, 1470.57, '202401', '202412')`
- **`pld_horario_2025`**: 35,040 linhas, 1.02 MB, enc=`utf-8`, sep=`;`, cols=`['MES_REFERENCIA', 'SUBMERCADO', 'PERIODO_COMERCIALIZACAO', 'DIA', 'HORA', 'PLD_HORA']`
  - Exemplo: `[('202512', 'NORDESTE', '721', '31', '0', '205.25'), ('202512', 'NORTE', '721', '31', '0', '205.26')]`
  - `SUBMERCADO`: `['NORDESTE', 'NORTE', 'SUDESTE', 'SUL']` | `(minH, maxH, minPC, maxPC, minPLD, maxPLD, minMes, maxMes)`: `(0, 23, 1, 744, 58.6, 1421.87, '202501', '202512')`
- **`pld_horario_2026`**: 34,848 linhas, 1.02 MB, enc=`utf-8`, sep=`;`, cols=`['MES_REFERENCIA', 'SUBMERCADO', 'PERIODO_COMERCIALIZACAO', 'DIA', 'HORA', 'PLD_HORA']`
  - Exemplo: `[('202612', 'NORDESTE', '673', '29', '0', '57.31'), ('202612', 'NORTE', '673', '29', '0', '57.31')]`
  - `SUBMERCADO`: `['NORDESTE', 'NORTE', 'SUDESTE', 'SUL']` | `(minH, maxH, minPC, maxPC, minPLD, maxPLD, minMes, maxMes)`: `(0, 23, 1, 744, 57.31, 1611.04, '202601', '202612')`
