# Safô — Etapa 2: ETL de Petrópolis/RJ

O projeto mantém a Etapa 1 e adiciona um pipeline Python offline. O grafo
foi construído com dados reais do OSM, IBGE e FABDEM, **para diagnóstico acadêmico**.
Os dados de risco e os Pontos Seguros da Defesa Civil não estão disponíveis
como arquivos autorizados; não foi criado nenhum objeto fictício para preencher a lacuna.
O grafo não é liberado para navegação, mesmo se alguém editar o manifesto.

## Instalação e reprodução

Extrair o ZIP. Abrir PowerShell na pasta `safo` (raiz que contém backend e etl).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r etl/requirements.txt
.\.venv\Scripts\python.exe -m etl.download
.\.venv\Scripts\python.exe -m etl.pipeline
.\.venv\Scripts\python.exe -m etl.verify_real
```

Linux/macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r etl/requirements.txt
.venv/bin/python -m etl.download
.venv/bin/python -m etl.pipeline
.venv/bin/python -m etl.verify_real
```

O download usa fontes HTTPS oficiais; extrai os dois tiles do ZIP FABDEM por
HTTP Range, em vez de baixar o pacote de 1,1 GB. Não baixa arquivos privados,
não solicita credenciais e não consulta clima. O arquivo Geofabrik Sudeste é
grande (aprox. 830 MiB no snapshot testado). Reservar alguns GB livres, memória
suficiente para a indexação de localização do PBF, e tempo de download/processamento.
O programa pula arquivos que já existem; use `--force` apenas para renovar fontes.
O conteúdo de latest pode mudar; o manifesto registra hash e timestamp efetivos.

### Executar por etapas

Os módulos a seguir são chamados por `python -m etl.scripts.<nome>` a partir da raiz;
também pode executar `python -m etl.pipeline --step 01` (até 06).

| Script | Saída |
|---|---|
| 01_recortar_osm | 01_recorte.json: vias, nós, tags relevantes, relações de conversão e hash de origem |
| 02_extrair_overpass | 02_topologia.json: normalização, segmentação e bloqueios; usa diretamente o PBF, não endpoint Overpass |
| 03_enriquecer_fabdem | 03_relevo.json: altitudes, rampas direcionais e qualidade estimada |
| 04_cruzar_zonas_risco | 04_risco.json: interseções métricas e candidatos a Pontos Seguros, quando fornecidos |
| 05_indexar_cnefe | enderecos.sqlite e 05_indice_audit.json |
| 06_gerar_grafo_e_pontos | grafo.json.gz e 06_auditoria.json |

As etapas verificam compatibilidade com o hash das fontes anteriores. Se a fonte mudar,
repetir a etapa pertinente. O diretório `etl/data/raw` e `etl/data/processed`
não fazem parte do ZIP nem do controle de versão. A saída real desta execução foi
gravada no ambiente de trabalho, e poderá ser regenerada com os comandos.
Os artefatos de auditoria (contagens, hashes e testes) estão em `etl/resultados`.

### Testes

```powershell
$env:PYTHONPATH = ".;backend"
.\.venv\Scripts\python.exe -m pytest -q backend/tests etl/tests
```

```bash
PYTHONPATH=.:backend .venv/bin/python -m pytest -q backend/tests etl/tests
```

O arquivo `etl/resultados/pytest_etapa_2.txt` contém saída resumida real, e
`pytest_etapa_2_completo.txt` a saída nominal. A função `etl.verify_real`
é uma verificação distinta, realizada sobre os arquivos reais já serializados.

## Fontes oficiais e atribuições

- OSM/Geofabrik: https://download.geofabrik.de/south-america/brazil/sudeste.html —
  © OpenStreetMap contributors — ODbL: https://www.openstreetmap.org/copyright
- Limite municipal: IBGE, API de malhas, código 3303906 —
  https://servicodados.ibge.gov.br/api/v3/malhas/municipios/3303906?formato=application/vnd.geo%2Bjson
- CNEFE 2022, IBGE, CSV municipal:
  https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/Municipio/33_RJ/
- FABDEM V1-2, Neal e colaboradores, University of Bristol, DOI 10.5523/bris.s5hqmjcdj8yo2ibzi9b4ew3sn —
  https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/ — CC BY-NC-SA 4.0.
  O recorte de Petrópolis cruza longitude -43°, logo os tiles S23W044 e S23W043 são necessários.
- SIG municipal/Defesa Civil:
  https://sig.petropolis.rj.gov.br/sig3812/index.php/view/map?project=base_dc_rotas_de_fuga&repository=publico —
  visualização pública encontrada; exportação vetorial atualizada e licença ainda a confirmar.

Não distribuir o grafo derivado que combina ODbL com FABDEM CC BY-NC-SA 4.0
sem análise expressa de compatibilidade/redistribuição. CNEFE e DFC requerem
conferência dos termos aplicáveis. Por essa razão, a entrega contém código,
instruções e **auditoria agregada**, não os dados nem o grafo processado.

## Modelo ETL e ressalvas

- Recorte por polígono municipal oficial: arestas cruzando limite sem estar
  integralmente cobertas são descartadas, sem inventar nós de fronteira.
  Isso pode cortar caminhos entre municípios e gerar componentes desconectados.
  O limite usado foi o retornado pela API, não levantamento cadastral de divisa.
- Preserva IDs OSM por nó (não conecta pontes/túneis por mero cruzamento de linhas);
  arestas de cada par de nós são direcionadas com oneway, roundabout e -1.
- Restrições de acesso, pavimento, dimensões, peso e comprimento por sentido,
  incluindo tags nos nós, e conversão no_/only_/except/hgv/bus.
  Restrições condicionais/físicas não interpretáveis são colocadas em quarentena;
  não são silenciosamente liberadas. A categoria com dois usos possíveis exige
  ambos permitidos. O modelo não resolve calendário, sinalizações alteradas ou
  interdições de emergência em tempo real (nenhuma API foi conectada).
- `02_extrair_overpass`: os dados estáticos relevantes já estão no PBF.
  Optou-se por não repetir consulta Overpass, garantindo um snapshot consistente.
  Overpass continua opcional para checagem pontual posterior.
- FABDEM: duas cenas WGS84; amostragem bilinear a ~15 m, cálculo métrico em UTM 23S,
  suavização e janelas de ~50 m. Se a via completa tiver menos de 30 m ou dados
  ausentes, não estima rampa. Pontes/túneis: interpolação aproximada por cabeceiras;
  a altitude é estimativa de terreno, não observação da pista.
- Curvatura por raio circunscrito em três vértices consecutivos; aproximação em
  metros. Não certifica raio efetivo de giro em cruzamentos nem espaço de manobra.
  O desconhecido é preservado. Necessária confirmação da política e validação
  independente para veículos longos antes de qualquer navegação.
- Pavimento ausente fica desconhecido. Categorização de pedras é conservadora.
  A informação de dimensões ausentes permanece nula e o motor emite avisos nas
  categorias 4–6 conforme aprovado. Nada inventa limites ou acessibilidade.
- Para associar clima, ID de grade UTM de 2 km experimental: não representa
  resolução meteorológica nem substitui pluviômetro. O vínculo de cada célula a
  estação válida precisa dos dados CEMADEN/PED e validação de raio máximo.
- CNEFE: campos mínimos públicos (logradouro, número, localidade, CEP, latitude,
  longitude); sem complemento ou nome de estabelecimento, sem histórico de
  consulta. Deduplicação de tuplas mínimas, não contagem de domicílios. Busca
  FTS5 parametrizada e sem registo de termos; índice separado de vias nomeadas
  OSM, sem inventar numeração. Endereços fora do limite foram excluídos.
- O grafo serializado usa JSON compactado (gzip). `etl.graph_io.load(...,
  diagnostico=True)` abre apenas para análise; chamada normal recusa uso.
  Dados brutos e processados permanecem locais. Não há interface HTTP/aplicativo.

## Entrada futura DFC/SIG

Fornecer arquivos vetoriais oficiais (SHP com todos os componentes e CRS, GPKG,
ou GeoJSON). Converter no QGIS para GeoJSON EPSG:4326 (longitude/latitude).
Confirmar data, autorização/licença e cobertura das áreas. O adaptador de
GeoJSON espera os campos abaixo **normalizados de acordo com a camada oficial**,
nunca preenchidos por inferência de geometria ou aparência visual.

- Risco: `id`, `fonte`, `licenca_ref`, `data_importacao`, `tipo_risco`,
  `grau_risco` (baixo, médio, alto, muito alto); Polygon/MultiPolygon válido.
- Ponto: `id`, `nome`, `fonte`, `licenca_ref`, `data_importacao`,
  `tipo` (ilha_seguranca, ponto_apoio, saude, escola), `status_confirmado`
  (booleano); geometria Point válida. Ilhas não dependem da abertura;
  demais pontos requerem confirmação. Candidatos são vinculados ao nó
  utilizável mais próximo (limiar experimental de 50 m), sem certificar o
  acesso físico do último trecho. Interseções puramente pontuais de zonas
  são contadas, não tratadas como comprimento positivo; regra de margem/toque
  ainda precisa ser validada para uso operacional.
- Não usar escola/saúde como Ponto Seguro sem fonte e confirmação oficiais.

Com os arquivos normalizados, repetir 04 a 06, sempre passando os mesmos caminhos:

```powershell
.\.venv\Scripts\python.exe -m etl.pipeline --step 04 --riscos dados/riscos.geojson --pontos dados/pontos.geojson
.\.venv\Scripts\python.exe -m etl.pipeline --step 05 --riscos dados/riscos.geojson --pontos dados/pontos.geojson
.\.venv\Scripts\python.exe -m etl.pipeline --step 06 --riscos dados/riscos.geojson --pontos dados/pontos.geojson
```

O manifesto ainda marca uso diagnóstico; o simples fornecimento de camadas
não constitui aceite de segurança. A Etapa 3 não foi iniciada.
