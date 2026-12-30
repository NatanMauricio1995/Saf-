# Safô — Rotas Seguras · Petrópolis
## Entrega acadêmica — Etapa 1: motor de roteamento (TESTE)

Motor próprio A* e Dijkstra, em Python, sem API de roteamento e sem dependência
de OSM, DFC ou clima em tempo real. Todo grafo usado aqui é fictício, identificado
como TESTE. **Não é um produto de navegação utilizável nem uma orientação de direção.**

### Requisitos e execução

Validado com Python 3.12.16 e pytest 9.2.0 (versão confirmada no PyPI em 30/12/2026).
O motor usa exclusivamente a biblioteca padrão (Python >= 3.11, por causa de StrEnum).
Nenhuma biblioteca de geoprocessamento, FastAPI ou Flutter é usada nesta etapa.

Extraia o ZIP, abra o terminal na pasta `safo/backend` e execute:

**Windows (PowerShell, sem necessidade de ativar o ambiente):**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m examples.demo_teste
```

**Linux/macOS:**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m examples.demo_teste
```

Para obter o nome de cada caso, execute `python -m pytest -v` com o Python do ambiente.
A demonstração não abre servidor, não envia dados e imprime somente identificadores
sintéticos, estados climáticos, avisos e telefones oficiais de emergência.
Não registra coordenadas nem endereços. Não há APK, endpoint ou conexão externa.

### Organização

```
safo/
├── README.md
├── .gitignore
├── docs/
│   ├── documentacao_safo.md         # documento fornecido; nota de revisão + microcopy
│   ├── decisoes_etapa_1.md         # decisões aprovadas e limites da execução
│   └── verificacao_etapa_1.md      # vínculo com as regras e testes
└── backend/
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── pytest.ini
    ├── app/
    │   ├── config.py
    │   ├── models/                 # entidades e microcopy PT/EN
    │   ├── services/               # perfis, clima e associação estação/zona TESTE
    │   └── core/                   # grafo, geometria, custo, restrições e buscas
    ├── examples/demo_teste.py
    ├── tests/                      # pytest: unidade e integração em memória
    └── resultados/                 # saídas reais pytest e demonstração
```

### Interface do motor (Python, não HTTP)

- `Grafo`: recebe nós, arestas direcionadas, zonas, conversões e Pontos Seguros,
  todos em memória. Verifica referências, geometria e comprimentos.
- `Veiculo(categoria, carregado, uso)`: seis perfis experimentais. Uso opcional
  nos perfis mistos; quando não informado, adota a união conservadora das
  restrições possíveis. Não altera o fluxo mobile sem aprovação posterior.
- `CacheClima`: registrar leituras válidas por região/fonte; adaptadores
  `atualizar_cemaden` / `atualizar_open_meteo` recebem dados já obtidos
  (não fazem requisição); `marcar_falha` registra indisponibilidade;
  `resolver` conserva alertas e expõe idade em minutos.
- `ContextoClima.automatico(cache, regioes, agora)`: snapshot para cálculo completo;
  `simulacao(nivel, nevoeiro)`: cenário manual. `simples()`: somente se escolhido
  deliberadamente ou usado internamente como comparação.
- `calcular_rota(grafo, origem, destino, veiculo, clima, config, historico)`:
  A* duas passadas. Resultado inclui ETA, custo, inclinações, zonas, trechos críticos,
  avisos por aresta, frescor e comparação.
- `buscar_ponto_seguro(grafo, origem, veiculo, clima, config, historico)`:
  Dijkstra duas passadas, com ponto elegível ou estado sem ponto + telefones.
- `compilar_restricao(osm_id, sequencia, tags)`: interpreta tags de conversão já
  resolvidas em arestas; o ETL real fará a associação OSM. Suporta no_*, only_*,
  except, hgv, bus e sequências via-way.

### Próximas etapas (não iniciadas)

ETL e validação de campo (CT15), API FastAPI e HTTPS, Flutter e APK.
Providenciar fontes oficiais, licenças, acesso PED/CEMADEN e dados DFC/SIG.
O motor exporta e restaura checkpoints JSON do clima ambiental sem rejuvenecer
leituras. A persistência confiável e restauração automática no backend devem
ser integradas antes da operação real; não é histórico de localização.
Os dados de clima e risco gerados nesta etapa são apenas TESTE.
Não publicar grafo real antes da revisão de licenças.

Créditos previstos na integração: OpenStreetMap contributors, OpenMapTiles,
Open-Meteo, FABDEM/Copernicus, CEMADEN, DFC Petrópolis.
Nenhum desses conjuntos de dados é distribuído nesta entrega.
