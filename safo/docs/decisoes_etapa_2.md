# Etapa 2 — registro de decisões e validação
30/12/2026. Complemento da especificação. A autorização recebida foi para ETL e grafo real, não para liberar navegação.

## Dados obtidos e utilizados

- Geofabrik Sudeste, OpenStreetMap (metadados do PBF: 2026-12-29T21:22:51Z)
- IBGE, malha municipal de Petrópolis/RJ, código 3303906
- FABDEM V1-2: S23W044 e S23W043. A segunda cena foi necessária porque o município cruza -43° de longitude; não foi trocada a fonte topográfica.
- CNEFE 2022/IBGE: CSV municipal 3303906_PETROPOLIS.
- DFC/SIG: portal de visualização encontrado; licença, cobertura e arquivo vetorial atualizados não confirmados. Não criar áreas de risco nem pontos fictícios no grafo real.

Os hashes e tamanhos das cinco fontes usadas estão no manifesto em etl/resultados/fontes_downloads.json.
Todos os dados processados ficam no ambiente de trabalho e não são versionados/redistribuídos.

## Processamento

O grafo real usa segmentos entre nós OSM e direção de tráfego, validado pelo motor da Etapa 1.
Foram acrescentados apenas campos opcionais de usos permitidos por aresta e avisos ETL,
com testes de regressão. A etapa 02 interpretou as tags do PBF, em vez de consultar Overpass
redundantemente (mesma fonte OSM, snapshot único). Não houve substituição do motor por serviço
externo. Barreira ou restrição não interpretável não se torna uma autorização de passagem.

O recorte usa polígono do IBGE sem criar nós fictícios na fronteira; arestas que atravessam
o limite são descartadas. Pode gerar componentes separados. A resolução do polígono da API
e a precisão de CNEFE podem divergir; 197 registros foram excluídos por posição fora do limite,
não classificados como dados errados do IBGE.

## Resultado real

| Medida | Contagem |
|---|---:|
| Nós do grafo | 107.951 |
| Arestas direcionadas | 211.261 |
| Vias/ways OSM distintas | 7.508 |
| Comprimento somado de arestas direcionadas (conta ambos sentidos quando presentes) | 3.995,768 km |
| Relações de conversão compiladas | 104 |
| Arestas com acesso habilitado antes dos filtros dinâmicos | 206.084 |
| Arestas com rampa estimada | 208.402 (98,65%) |
| Arestas com rampa ausente/indefinida | 2.859 |
| Arestas de pontes/túneis interpoladas | 742 |
| Arestas com pavimento desconhecido | 185.062 (87,60%) |
| Arestas com pelo menos um limite dimensional desconhecido | 211.261 (100%) |
| Arestas com raio desconhecido | 2.806 |
| Registros CNEFE lidos | 159.371 |
| Endereços mínimos distintos indexados | 121.919 |
| Duplicatas removidas pela chave de campos mínimos | 37.255 |
| Vias OSM nomeadas indexadas (ways, não nomes únicos) | 3.204 |
| Polígonos DFC importados | 0 — fonte ausente, não ausência de risco |
| Pontos Seguros oficiais importados | 0 — fonte ausente, não inexistência |

O custo A* e Dijkstra em busca técnica de modo simples no mesmo par real foi idêntico,
29,09031 segundos ponderados em 15 arestas; isso não representa orientação de deslocamento.
A recarga confirmou SHA-256 e referências; SQLite PRAGMA quick_check foi ok, e a consulta
FTS genérica retornou resultados (somente contagem foi publicada).

## Testes e aceite

206 testes automatizados aprovados, inclusive os 173 da Etapa 1 (33 adicionais).
Os testes sintéticos de risco e pontos não foram misturados ao grafo real.
CT01 ganhou validação de limite geográfico no ETL/índice; a interface de endereço continua
pendente. CT02 ganhou compilação de regras OSM e condições de acesso reais para diagnóstico.
CT10 ganhou relevo real estimado, sem validação de campo; CT15 continua pendente.
Os demais fluxos dependentes de API, GPS, interface e APK continuam fora desta entrega.

## Decisões experimentais para revisão antes da operação real

- Células climáticas opacas em grade de 2 km (não uma afirmação de precisão meteorológica).
- Candidatos DFC ligados ao nó próximo em até 50 m, sem certificar conexão pedonal/veicular.
- Curvas estimadas de três vértices não certificam capacidade real de giro em cruzamentos.
- Segmentos com pavimento ausente permanecem desconhecidos (a política provisória do motor
  bloqueia categorias 5/6 nesses trechos); por isso cobertura para veículos grandes será
  limitada até validação de pavimento, curvatura, inclinação e tags legais.
- Tubos de drenagem/áreas sujeitas a risco não são inferidos de relevo. Interseções pontuais
  sem comprimento não receberam porcentagem falsa; definição de buffer de risco pendente.
- Licenças: ODbL/OSM, CC BY-NC-SA 4.0/FABDEM, termos do IBGE e DFC. Grafo combinado não
  redistribuído até confirmar compatibilidade. A liberação operacional requer CT15, dados DFC
  atualizados, revisão das limitações, cobertura climática e autorização.

A etapa 3 está bloqueada até aprovação/decisão do usuário; nenhuma API foi criada.
