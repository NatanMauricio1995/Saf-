# Documentação de Especificação de Software — Safô

> Cópia da especificação fornecida. Para as decisões aprovadas em 30/12/2026 que têm precedência nesta etapa, consulte [decisoes_etapa_1.md](decisoes_etapa_1.md). A microcopy crítica foi atualizada. ETL real de diagnóstico implementado na Etapa 2; consulte o registro [decisoes_etapa_2.md](decisoes_etapa_2.md). Nenhuma API/mobile foi implementada.

**Subtítulo (PT-BR):** Safô — Rotas Seguras · Petrópolis

**Subtítulo (EN-US):** Safô — Safe Routes · Petrópolis

**Natureza do Projeto:** Projeto Acadêmico · Orçamento Zero (Open-Source / Free Tier)

**Abrangência Geográfica (MVP):** Município de Petrópolis/RJ

## 1. Visão Geral e Escopo do Projeto

### 1.1 Objetivo

Desenvolver um aplicativo de navegação veicular sensível ao relevo, ao porte do veículo e às condições climáticas hiperlocais de **Petrópolis/RJ**. O **Safô** atua como ferramenta de apoio à decisão para mitigar riscos típicos da região serrana — como enchentes, deslizamentos, ladeiras extremas, vias estreitas, paralelepípedo molhado e nevoeiro denso — utilizando infraestrutura gratuita e fontes de dados abertas.

### 1.2 Escopo do MVP (Fase 1)

* **Acesso aberto (sem login):** Uso imediato sem cadastro de dados pessoais. O histórico de localização não é persistido no servidor (ver Seção 4 sobre IPs e logs transitórios).

* **6 perfis de veículos:** Regras explícitas de bloqueio, dimensões físicas e penalidade por porte, tração, inclinação e carga.

* **3 modos de operação:** `Automático` (clima observado + previsão em tempo real), `Rota simples` (ignora clima) e `Simulação` (clima configurado manualmente).

* **Motor de roteamento próprio:** Arquitetura híbrida combinando **A\*** (origem–destino, recálculos e segunda passada de menor exposição) e **Dijkstra** (busca um-para-muitos de Ponto Seguro).

* **Map matching local:** Projeção e validação de desvio executadas no próprio dispositivo para funcionar mesmo em áreas de sombra na serra.

* **Bilinguismo nativo:** Interface e síntese de voz (TTS) em **Português (pt-BR)** e **Inglês (en-US)**.

* **Plataforma inicial:** Aplicativo **Android** distribuído via **APK** *(recomenda-se abrir conta de distribuição limitada do Google para até 50 aparelhos, dispensando taxa e documento oficial diante da checagem prevista a partir de janeiro de 2027)*.

### 1.3 Evolução Prevista (Fase 2 — Fora do MVP)

* Versão **Desktop** (Windows, Linux e macOS) utilizando o pacote **`maplibre`** (compatível com desktop) e a mesma base Flutter.

* Sistema de **login e autenticação** para sincronizar veículos cadastrados e endereços favoritos na nuvem.

* Integração opcional com **telemetria de rios** (estações fluviométricas INEA/ANA) e portabilidade opcional do motor A\*/Dijkstra para **Dart** (execução 100% offline no aparelho).

## 2. Público-Alvo

* **Moradores e motoristas diários de Petrópolis:** Buscam desvios seguros durante chuvas fortes, nevoeiro na serra ou risco de alagamento/deslizamento.

* **Motoristas profissionais (entregas, vans, caminhões e ônibus):** Necessitam evitar ruas estreitas, curvas fechadas, conversões proibidas, restrições de altura/peso e ladeiras incompatíveis com o veículo carregado.

* **Turistas nacionais e estrangeiros:** Desconhecem a topografia acidentada e os pontos críticos da cidade, beneficiando-se da interface bilíngue (PT/EN) e dos alertas preventivos.

## 3. Requisitos Funcionais (MVP)

* **RF01 — Definição de origem e destino:** Permitir informar destino e origem (via GPS atual, busca de endereço baseada em OSM + **CNEFE 2022/IBGE** ou toque no mapa), validados dentro dos limites de Petrópolis/RJ.

* **RF02 — Seleção de categoria de veículo:** Permitir escolher entre 6 perfis (Motocicleta, Carro de passeio, 4x4, Utilitário/Van, Caminhão rígido/Ônibus urbano e Ônibus de viagem/Carreta).

* **RF03 — Modos de operação da rota:** Permitir escolher entre `Automático`, `Rota simples` e `Simulação`.

* **RF04 — Consulta climática hiperlocal (Observado + Previsão):** Consultar automaticamente a chuva **observada** nos pluviômetros do **CEMADEN (via plataforma PED)** (1 h, 24 h e 96 h) e a **previsão / nevoeiro / visibilidade** no **Open-Meteo** no modo `Automático`.

* **RF05 — Cálculo de rota segura:** Traçar o trajeto ótimo considerando distância, tempo, inclinação (separada em subida/descida, pré-calculada no ETL a partir do **FABDEM 30 m**, ver 8.2.1), pavimentação, curvatura, conversões proibidas, restrições do veículo, nevoeiro e áreas de risco ativas.

* **RF06 — Exibição condicional de áreas de risco:** Exibir polígonos hachurados de enchente e deslizamento (**Defesa Civil / DFC Petrópolis**) apenas quando o risco climático estiver ativo (Nível 1+) ou no modo `Simulação`.

* **RF07 — Navegação guiada passo a passo (inclusive em segundo plano):** Orientar o motorista em tempo real com mapa em perspectiva, banner de manobra, instruções por voz (TTS) e manutenção da orientação por voz/GPS com a tela apagada ou app em segundo plano.

* **RF08 — Recálculo automático:** Recalcular a rota automaticamente quando o *map matching* local detectar afastamento consistente do trajeto planejado.

* **RF09 — Rota para Ponto Seguro e recomendação "Não saia agora":** Em `Chuva Forte` ou quando não houver alternativa 100% segura, oferecer atalho em um toque até a **Ilha de Segurança / Ponto Seguro** mais próximo fora de áreas críticas, além da recomendação preventiva **"Não saia agora"** diante de risco de deslizamento.

* **RF10 — Simulação climática manual:** Permitir configurar manualmente a faixa de chuva (`Firme`, `Chuva Fraca`, `Chuva Média`, `Chuva Forte`) e `Nevoeiro` (combinável) no modo `Simulação`.

* **RF11 — Comparação justa com Rota simples:** Exibir comparativo de tempo, distância e áreas de risco evitadas em relação à rota convencional, **calculando ambas sob a mesma condição climática** (para que o acréscimo de tempo reflita apenas o desvio, e não o efeito isolado do nevoeiro).

* **RF12 — Perfil de elevação e inclinação:** Apresentar gráfico compacto de altitude e as inclinações máximas de **subida (%) e descida (%)** do trajeto na pré-visualização, usando as altitudes gravadas no grafo (sem API de elevação).

* **RF13 — Controle de áudio em 3 estados:** Permitir alternar durante a navegação entre `Voz completa`, `Só alertas` e `Mudo`.

* **RF14 — Modificador "Veículo carregado":** Permitir sinalizar que o veículo está carregado, reduzindo o limite máximo de inclinação aceito no cálculo.

* **RF15 — Preferências locais e bilinguismo:** Salvar localmente idioma (`pt-BR` / `en-US`), aparência (`Claro` / `Escuro` / `Automático`), modo de áudio, última categoria de veículo e aceite do aviso legal.

* **RF16 — Velocímetro e limite de velocidade:** Exibir a velocidade atual do veículo via GPS e o limite aplicável da via (ajustado visualmente sob alerta de nevoeiro).

* **RF17 — Seletor de camadas do mapa:** Permitir ligar/desligar a visualização de manchas de chuva, zonas de risco (DFC) e Pontos Seguros / Ilhas de Segurança no mapa.

* **RF18 — Mapa base pré-baixado (Offline parcial):** Permitir o pré-carregamento do recorte de Petrópolis (OpenFreeMap permite blocos de até 3.000 tiles / 50 MB) para garantir leitura visual do mapa em áreas de sombra.

## 4. Requisitos Não Funcionais

* **Plataforma / Compatibilidade:**

  * **Fase 1 (MVP):** Aplicativo mobile Android distribuído via **APK** (com recomendação de conta de distribuição limitada Google para até 50 aparelhos).

  * **Evolução prevista:** Versão Desktop (Windows/Linux/macOS) usando o pacote `maplibre`.

  * Acesso obrigatório a **geolocalização (GPS)** (com permissão de segundo plano/serviço em primeiro plano durante navegação) e **síntese de voz (TTS)**.

* **Desempenho:**

  * **Tempo de resposta:** Cálculo inicial em até **3 a 5 segundos** e recálculo em movimento em até **2 a 3 segundos** em conexão 4G. *(Nota de hospedagem: no plano grátis do Render, o servidor hiberna após 15 min de inatividade e leva ~60 s para acordar na primeira requisição — ver Seção 8.1).*

  * **Mapa e GPS:** Renderização vetorial fluida (OpenFreeMap) e atualização de posição a cada **1 s**.

  * **Otimização de APIs:** Cache centralizado de dados climáticos por **10 min** para respeitar limites gratuitos (`< 10.000 chamadas/dia` no Open-Meteo).

* **Segurança e Privacidade (LGPD):**

  * Tráfego criptografado via **HTTPS / TLS** em todas as comunicações.

  * **Transparência sobre dados enviados:** No MVP sem login, não há cadastro pessoal nem gravação de histórico de rotas. Entretanto, **as coordenadas de origem e destino são enviadas ao servidor** para cálculo da rota (e provedores de hospedagem tendem a registrar o endereço **IP** de conexão). O backend **não grava coordenadas em logs** nem em banco de dados.

* **Usabilidade, Acessibilidade e Idiomas:**

  * **Idiomas:** **Português (Brasil)** e **Inglês (en-US)** estruturados via **i18n**.

  * **Direção segura:** Área de toque mínima de `48×48 dp` em todos os controles móveis, leitura em `0,5–1,5 s`, comandos objetivos por voz e aviso recomendando configurar a rota com o veículo parado.

  * **Inclusão visual:** Contraste **WCAG AA/AAA**, temas **Claro / Escuro / Automático** (sem *halation*) e sinalização combinando **Forma + Cor + Texto** (acessível para daltonismo).

* **Disponibilidade e Tolerância a Falhas:**

  * **Resiliência a áreas de sombra na serra:** Mapa base pré-baixado (RF18), rota visível em memória e *map matching* local (RN10) mantêm a navegação funcionando em quedas breves de sinal 4G/5G.

  * **Contingência de APIs (Fallback):** Em falha do Open-Meteo, segue a cadeia `Cache válido (≤ 30 min) → CEMADEN observado → Nível conservador preventivo (Nível 1)`.

## 5. Regras de Negócio

* **RN01 — Limite geográfico (Petrópolis/RJ):** Origem e destino devem estar contidos dentro dos limites territoriais de Petrópolis/RJ; pontos fora da área bloqueiam o cálculo com aviso explicativo.

* **RN02 — Faixas pluviométricas e nevoeiro (Modo Automático):** O sistema cruza a chuva **observada (CEMADEN/PED)** nas janelas de **1 h, 24 h e 96 h** *(alinhada aos critérios de alerta de sirenes da Defesa Civil de Petrópolis)* com a **previsão de 3 h (Open-Meteo)**. A classificação adota o **maior nível** entre os indicadores, sem sobreposição de limites:

| Nível | Rótulo no App | Chuva 1 h (mm/h) | Acum. 24 h (mm) | Acum. 96 h (mm) | Previsão 3 h (mm) | Efeito na Rota | 
| ----- | ----- | ----- | ----- | ----- | ----- | ----- | 
| **Nível 0** | **Firme** | `< 2,5` | `< 30` | `< 80` | `< 5` | Sem risco. Áreas DFC ocultas e sem penalidade. | 
| **Nível 1** | **Chuva Fraca** | `≥ 2,5 e < 10` | `≥ 30 e < 60` | `≥ 80 e < 120` | `≥ 5 e < 15` | Exibe áreas DFC; penalidade moderada em risco alto/muito alto. | 
| **Nível 2** | **Chuva Média** | `≥ 10 e < 25` | `≥ 60 e < 100` | `≥ 120 e < 180` | `≥ 15 e < 30` | Penalidade elevada em risco médio (se existir) e bloqueio/forte penalidade em alto/muito alto. | 
| **Nível 3** | **Chuva Forte** | `≥ 25` | `≥ 100` | `≥ 180` | `≥ 30` | Bloqueio rigoroso de risco médio/alto/muito alto; habilita sugestão proativa de **Ponto Seguro** e aviso **"Não saia agora"**. | 

* **Nota sobre dados oficiais (PMRR 2017 / SGB):** Caso os polígonos importados da Defesa Civil/SGB contenham apenas os graus *alto* e *muito alto*, a regra de *risco médio* não gera polígonos vazios nem erro — simplesmente não se aplica até eventual inclusão da camada.

* **Regra de Nevoeiro:** Ao detectar nevoeiro/neblina *(WMO 45 ou 48, ou visibilidade < 500 m)*, reduz a velocidade máxima considerada da via em **30%** no cálculo do ETA e exibe alerta visual/sonoro (independentemente de estar chovendo). Como a redução uniforme não altera a ordem das rotas no modo Simulação, **a comparação com a Rota simples (RF11) é calculada sob o mesmo nevoeiro**.

* **RN03 — Exibição condicional de áreas de risco:** Zonas de enchente e deslizamento (**DFC — Defesa Civil de Petrópolis**) só são exibidas no mapa a partir de **Nível 1 (`Chuva Fraca`)** no modo `Automático` ou quando selecionadas no modo `Simulação`.

* **RN04 — Comportamento dos 3 modos de operação:**

  * **Automático (padrão):** Aplica automaticamente os níveis da RN02 (CEMADEN + Open-Meteo).

  * **Rota simples:** Ignora totalmente restrições climáticas (chuva, áreas de risco e nevoeiro), considerando apenas veículo, inclinação e via.

  * **Simulação:** Permite ao usuário escolher manualmente a condição (`Firme`, `Chuva Fraca`, `Chuva Média` ou `Chuva Forte`) e ativar/combinar `Nevoeiro`.

* **RN05 — Restrições e penalidades por categoria de veículo (valores fixos para teste):**

| ID | Categoria | Largura (m) | Altura (m) | Comp. (m) | Peso (t) | Rampa Máx. Subida (%) | Rampa Máx. Descida (%) | Paralelepípedo Molhado | Via sem Asfalto | 
| ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- | 
| **1** | **Motocicleta** | `0,9` | `1,5` | `2,2` | `0,3` | `22%` | `20%` | Penalidade alta (`+1,5`) | Aceita (`+0,3`) | 
| **2** | **Carro de passeio** | `2,0` | `1,8` | `4,5` | `2,0` | `18%` | `18%` | Penalidade leve (`+0,2`) | Penalidade média (`+0,6`) | 
| **3** | **4x4** | `2,1` | `2,1` | `4,8` | `3,0` | `25%` | `22%` | Sem penalidade (`0,0`) | Aceita (`+0,1`) | 
| **4** | **Utilitário / Van** | `2,3` | `2,6` | `6,0` | `3,5` | `15%` | `14%` | Penalidade média (`+0,4`) | Penalidade alta (`+1,2`) | 
| **5** | **Caminhão rígido / Ônibus urbano** | `2,6` | `3,6` | `12,0` | `16,0` | `11%` | `10%` | Penalidade alta (`+1,0`) | Bloqueado (`∞`) | 
| **6** | **Ônibus de viagem / Carreta** | `2,6` | `4,2` | `18,6` | `45,0` | `8%` | `7%` | Bloqueado (`∞`) | Bloqueado (`∞`) | 

* **Regras adicionais do grafo:** Conversões proibidas (`restriction=*`), curvatura/raio de giro mínimo para veículos com comprimento `≥ 10 m` (Tipos 5 e 6) e restrições explícitas de altura/largura/peso do OSM geram bloqueio rígido ($g(e) = \infty$).

* **RN06 — Modificador "Veículo carregado":** Reduz em **25%** o limite máximo de inclinação de subida e descida da categoria escolhida (ex.: Carro de passeio cai de `18%` para `13,5%`; Carreta cai de `8%`/`7%` para `6%`/`5,25%`).

* **RN07 — Prioridade de desvio proporcional à chuva:** Penalidades sobre áreas do DFC só incidem a partir do **Nível 1** da RN02, escalando com pesos fixos na função de custo $g(e)$:

  * **Nível 1 (`Chuva Fraca`):** Risco alto/muito alto = `+2,0`.

  * **Nível 2 (`Chuva Média`):** Risco médio = `+2,0`; risco alto/muito alto = `+8,0` (ou bloqueio na 1ª passada).

  * **Nível 3 (`Chuva Forte`):** Risco médio/alto/muito alto = bloqueio rígido ($\infty$) na 1ª passada.

* **RN08 — Destino sem alternativa segura, Ponto Seguro e "Não saia agora":**

  * Quando **nenhuma rota 100% segura existir** (1ª passada retorna vazio por bloqueio $\infty$), o motor executa uma **2ª passada com penalidade finita alta (`+50,0`)** para gerar o **caminho de menor exposição possível**, destaca o trecho crítico, exige ciência explícita do motorista e exibe a recomendação **"Não saia agora"** (especialmente em risco de deslizamento).

  * O botão **"Ir para Ponto Seguro"** fica disponível em `Chuva Forte` (RF09) e em trechos inevitáveis, priorizando **Ilhas de Segurança** (enchentes) e **pontos de apoio abertos/confirmados**.

* **RN09 — Contingência de API climática (Fallback):** Sem uso do OpenWeather no escopo atual, a cadeia oficial de contingência no modo `Automático` é: **`Open-Meteo → Cache válido (≤ 30 min) → CEMADEN observado → Nível conservador preventivo (Nível 1)`**. Em caso de falha total, o app **nunca** sugere mudar para `Rota simples` (pois ela ignora o risco); mantém o último nível conhecido com aviso claro ou assume o **Nível 1 preventivo**.

* **RN10 — Critério de recálculo automático (Map Matching local):** Executado **no aplicativo** (funciona em áreas de sombra). O recálculo é acionado somente quando o GPS indicar afastamento **superior a `40 m`** da aresta planejada por **`4 s` consecutivos** (descartando leituras com precisão horizontal pior que `25 m`).

* **RN11 — Aviso de responsabilidade e aceite:** O sistema atua estritamente como apoio à decisão e não substitui sinalização viária, fechamentos manuais da Defesa Civil/CPTrans (não depender do estado automático das cancelas) ou avaliação visual do motorista. O aceite é exibido **uma única vez na primeira abertura** (logo após o Splash) e pode ser revisto em `Opções`.

* **RN12 — Seleção automática de idioma:** Adota `pt-BR` se o idioma do aparelho for português; **para qualquer outro idioma, adota `en-US`** (melhor atendimento a turistas internacionais), com troca manual livre em `Opções`.

* **RN13 — Algoritmo híbrido em duas passadas (A\* + Dijkstra):**

  * **A\* (**$f(n) = g(n) + h(n)$**):** Usado no roteamento `Origem → Destino` e recálculos com heurística admissível $h(n) = \frac{\text{Haversine}(n, \text{destino})}{v_{\text{global\_max}}}$. Se a **1ª passada** (com bloqueios $\infty$ por clima) não encontrar caminho, executa a **2ª passada** com penalidade finita alta (`+50,0`) para retornar a rota de menor exposição.

  * **Dijkstra (**$h(n) = 0$**):** Usado em buscas **um-para-muitos** a partir da posição do veículo até o primeiro **Ponto Seguro / Ilha de Segurança** disponível (RN08).

## 6. Fluxo de Uso (Jornada do Usuário)

### 6.1 Inicialização e Tela Inicial

1. **Iniciação:** Usuário abre o aplicativo.

2. **Tela Splash:** Exibe a marca **Safô** enquanto carrega o mapa base, idioma (RN12) e preferências locais.

3. **Aviso de Responsabilidade (apenas no 1º acesso):** Se `aviso_legal_aceito == false`, exibe o modal de ciência (RN11) antes de liberar a Tela Inicial.

4. **Tela Inicial:** Mapa centrado em Petrópolis com acesso a **Criar rota**, **Opções**, **Camadas** e **Recentralizar GPS**.

### 6.2 Fluxo de Opções da Interface

* **Aparência da tela:** `Claro` | `Escuro` | `Automático`.

* **Idioma e voz:** `Português (Brasil)` | `Inglês (US)`.

* Acesso a **Mapa offline (pré-download)**, **Fontes e transparência** e **Aviso de responsabilidade** (RN11).

### 6.3 Fluxo Principal (Criação e Navegação)

`Iniciação → Tela Splash → [1º acesso: Aviso Legal] → Tela Inicial → Criar rota → Destino → Tipo de veículo (1 a 6 + Veículo carregado) → Origem (Localização atual ou Localização dada) → Tipo de Rota (Automático | Rota simples | Simulação) → [se Simulação: Tipo de Clima] → Exibir rota → Navegação guiada (incluindo segundo plano)`

### 6.4 Fluxos Alternativos e Exceções

* **Fora de Petrópolis:** Bloqueia avanço na etapa de endereço com aviso claro.

* **GPS desativado/negado:** Solicita permissão ou redireciona para `Localização dada`.

* **Falha climática:** Segue a cadeia `Cache (≤ 30 min) → CEMADEN → Nível 1 conservador`, mantendo aviso honesto na tela (nunca sugerindo `Rota simples`).

* **Trecho crítico / Chuva Forte:** Exibe recomendação **"Não saia agora"**, exige ciência na 2ª passada e oferece botão **Ir para Ponto Seguro** (Dijkstra).

* **Desvio de rota / Queda breve de sinal:** *Map matching* local detecta desvio real (`> 40 m` por `4 s`); em queda de 4G/5G, mantém mapa pré-baixado, rota e voz ativos.

## 7. Layout e Design de Interface (UI / Design System)

### 7.1 Identidade Visual e Logotipo Oficial

* **Marca:** **Safô** (subtítulos *Rotas Seguras · Petrópolis* / *Safe Routes · Petrópolis*).

* **Estilo:** Interface limpa, leitura rápida (`0,5–1,5 s`), mapa protagonista, bordas de `8–12 px` e silêncio visual durante a direção.

* **Logotipo e Símbolo Reduzido:** Tipografia **`Safô`** com seta de navegação em duas faces (azul e verde-esmeralda) no circunflexo do **`ô`**. Versões reduzidas **`ô` azul** (fundos claros) e **`ô` branco** (fundos escuros, Splash e ícone do app).

### 7.2 Paleta de Cores e Tokens (60–30–10 · WCAG AA/AAA)

Contrastes **recalculados** sobre os cards `#162032` no modo escuro (todos aprovados em **WCAG AA**):

| Função | Modo Claro (Hex) | Modo Escuro (Hex) | Uso e Contraste Verificado | 
| ----- | ----- | ----- | ----- | 
| **Cards e painéis** | `#FFFFFF` | `#162032` | *Bottom sheets*, banner de manobra, modais e barra de ETA | 
| **Borda / Divisor** | `#E2E8F0` | `#243247` | Divisores sutis sem sombras pesadas | 
| **Texto principal** | `#0F172A` (\~17,8:1) | `#F1F5F9` (\~14,9:1) | Manobras, distância, velocidade e inclinação | 
| **Texto secundário** | `#475569` (\~7,5:1) | `#94A3B8` (\~6,4:1) | Bairros, frescor dos dados, legendas e atribuições | 
| **Primária / Rota ativa** | `#10539C` (\~7,7:1) | `#60A5FA` (\~6,4:1) | Rota segura ativa e botões principais | 
| **Seguro / Ponto de Apoio** | `#0F766E` (\~5,5:1) | `#34D399` (**\~8,5:1**) | Trechos livres e Pontos Seguros / Ilhas de Segurança | 
| **Atenção / Moderado** | `#B45309` (\~5,0:1) | `#FBBF24` (**\~9,8:1**) | Nevoeiro, chuva fraca/média e aviso preventivo | 
| **Crítico / Risco** | `#B91C1C` (\~6,5:1) | `#F87171` (**\~5,9:1**) | Alagamento, deslizamento, chuva forte e trecho inevitável | 

**Tokens do Mapa Vetorial (OpenFreeMap / MapLibre GL)**

| Camada do Mapa | Modo Claro (Hex) | Modo Escuro (Hex) | Regra no Estilo JSON | 
| ----- | ----- | ----- | ----- | 
| **Fundo do mapa** | `#F2F4F7` | `#0B1220` | Base neutra | 
| **Vias principais** | `#FFFFFF` | `#243247` | Contorno `#CBD5E1` (claro) / `#162032` (escuro) | 
| **Vias locais** | `#E5E7EB` | `#1A263B` | Baixa saturação | 
| **Áreas verdes / Serra** | `#DCE7E1` | `#132329` | Dessaturado | 
| **Rios / Hidrografia** | `#BBD6EC` | `#16304A` | Discreto em tempo firme | 
| **Texto de rua + halo** | `#334155` / `#F2F4F7` | `#CBD5E1` / `#0B1220` | Halo fino na cor do fundo | 
| **Chuva (CEMADEN / Open-Meteo)** | `#2563EB` (20%) | `#38BDF8` (25%) | Mancha translúcida (Nível 1+) | 
| **Zona de risco (DFC)** | `#B91C1C` (12% + hachura) | `#F87171` (18% + hachura) | Borda tracejada e hachura diagonal | 

### 7.3 Tipografia e Escala Consolidada

* **Interface, rotas e mapa:** **Inter** (Google Fonts) + **Plus Jakarta Sans** (700/800) apenas na marca.

* **Números tabulares obrigatórios:** `font-variant-numeric: tabular-nums` em velocidade, ETA, distância, inclinação (%) e precipitação (mm/h).

| Papel | Fonte e Peso | Mobile (`sp`) | Desktop (`px`) | 
| ----- | ----- | ----- | ----- | 
| **Distância da manobra / Velocidade (H3)** | Inter `700 Bold` | `28 – 36 sp` | `30 – 34 px` | 
| **Instrução principal de manobra (H3)** | Inter `600 SemiBold` | `20 – 24 sp` | `20 – 22 px` | 
| **Título (H2) / ETA (F2) / Métrica** | Inter `700 Bold` / `600 SemiBold` | `18 – 20 sp` | `18 – 20 px` | 
| **Marca (Splash / Header)** | Plus Jakarta Sans `700/800` | `18 sp` (H1) / `32 sp` (Splash) | `20 px` (Sidebar) / `36 px` (Splash) | 
| **Botões primários / Cards / Inputs** | Inter `600 SemiBold` | `15 – 16 sp` | `14 – 15 px` | 
| **Texto de apoio / Ruas / Badges** | Inter `500 Medium` | `13 – 14 sp` | `13 – 14 px` | 
| **Metadados / Créditos** | Inter `400 Regular` | `11 – 12 sp` | `11 – 12 px` | 

### 7.4 Sistema de Ícones e Acessibilidade

* **Phosphor Icons** (`24×24 px` UI / `28–32 px` mapa, traço `2 px`) + 2 SVGs customizados (alagamento e deslizamento). Sprites SDF no MapLibre com halo `2 px`.

* **Sem conflito Tema × Clima:** `sun`/`moon` exclusivos de **Clima** (`Fill`); **Aparência da tela** usa `circle-half` (`Regular`).

* **Forma + Cor:** Escudo (Seguro/Oficial), Círculo (Neutro), Losango (Atenção), Triângulo (Crítico).

### 7.5 Padrão de Header e Footer

* **H1 — Header Flutuante (Mapa):** `56 dp` (margem `12–16 dp`, raio `12 dp`, fundo 92%). Logo **Safô** / Voltar · Badge climático · **Opções**.

* **H2 — Header Fixo (Interno / Desktop):** `56 dp` (Mobile) / `64 px` (Desktop). Voltar (`48×48 dp`) + `ô` · Título · Etapa.

* **H3 — Banner de Manobra:** `88–104 dp` fixo no topo (`#10539C` / `#162032`). Seta (`36 dp`) · Distância/Via · Áudio 3 estados *(faixa de nevoeiro `36–40 dp` acoplada abaixo)*.

* **F1 — Footer de Ação / Bottom Sheet:** Adaptável + *safe area*; botão principal largura total (`50–52 dp`) + créditos obrigatórios.

* **F2 — Barra de ETA:** `72 dp` fixo na base. ETA/tempo/km à esquerda; **Botão Encerrar** à direita com **`108 × 48 dp` mínimo** *(respeitando área mínima de toque `48×48 dp`)*.

* **F3 — Footer Institucional:** **`56 dp` fixo** (unificado em 7.5 e 7.6), divisor `1 px`, versão, créditos obrigatórios (`OpenStreetMap`, `OpenMapTiles`, `Open-Meteo`, `FABDEM/Copernicus`, `CEMADEN`, `DFC Petrópolis`) e link para Aviso de Responsabilidade.

### 7.6 Breakpoints (sem sobreposição), Tamanhos e Posições

| Plataforma / Faixa | Tamanho de Referência | Breakpoint (`width`) | Estrutura Principal | 
| ----- | ----- | ----- | ----- | 
| **Mobile (Retrato — MVP)** | `360 × 800 dp` (mín. `360 × 640 dp`) | `< 600 dp` | Mapa tela cheia + Header topo + *Bottom Sheet* / Footer base | 
| **Tablet (Retrato) / Mobile Paisagem** | `768 × 1024 dp` / `800 × 360 dp` | `600 – 1023 dp` | **Tablet retrato:** *Bottom sheet* centralizado (`máx. 520 dp`) · **Paisagem:** painel lateral `320–340 dp` + Mapa | 
| **Desktop Notebook** | `1366 × 768 px` (mín. `1024 × 700 px`) | `1024 – 1439 px` | Barra lateral esquerda fixa **`360 px`** + Mapa fluido à direita | 
| **Desktop Amplo** | `1440 × 900 px` | `≥ 1440 px` | Barra lateral esquerda fixa **`380 px`** + Mapa fluido à direita | 

* **Tokens base:** Grid `8 dp/px`, margem `16 dp` (Mobile) / `20 px` (Sidebar), *gap* `12 dp/px`, raio de botões/cards `10 dp/px`, raio superior de *sheets* `16 dp`, área clicável mínima **`48×48 dp`** (Mobile) / **`40×40 px`** (Desktop).

* **Dimensões principais:** Logo Splash `180–200 dp` (`220–240 px` Desktop); Símbolo `ô` no Header `28×28 dp` (`32×32 px`); Controles de mapa `48×48 dp` (`40×40 px` + Zoom `40×80 px` Desktop); Velocímetro `64×64 dp` (`72×72 px`); Grade 6 veículos `2×3` (`116–128 dp` altura / `108–116 px`); Gráfico elevação `64–76 dp` (`80–96 px`).

## 8. Arquitetura, Fontes de Dados e Tecnologias

### 8.1 Visão Geral e Decisão de Hospedagem

1. **ETL Offline:** Processa `.osm.pbf` (Geofabrik), **CNEFE 2022** (IBGE), **FABDEM 30 m** (altitude e rampas de subida/descida pré-calculadas, ver 8.2.1), pontos críticos (Overpass pontual) e camadas **DFC / SIG Petrópolis**.

2. **Backend / API FastAPI:** Executa **A\*** (2 passadas) + **Dijkstra**, busca de endereços e cache climático (**CEMADEN/PED** + **Open-Meteo**).

   * *Observação de hospedagem (decisão técnica):* Fly.io e Koyeb não oferecem mais franquia gratuita para novas contas; o plano grátis do **Render** hiberna após 15 min de inatividade (\~60 s para acordar). Para a demonstração acadêmica dentro da meta de `3–5 s`, recomenda-se **execução local na máquina da banca** ou **avaliação de portar o motor A\*/Dijkstra para Dart** (rodando 100% no celular, eliminando custo de servidor e área de sombra).

3. **Cliente Flutter:** **MapLibre GL / `maplibre`** + **OpenFreeMap** (pré-baixável até 50 MB / 3.000 tiles), *map matching* local, GPS em segundo plano, TTS e i18n.

### 8.2 Tabela Oficial de Fontes de Dados, Uso e Licenças

| Fonte | Papel no Safô | Como Consumir | Licença / Atribuição / Observação | 
| ----- | ----- | ----- | ----- | 
| **Geofabrik / OSM** | Malha viária, restrições e conversões proibidas | Download offline `.osm.pbf` (ETL) | ODbL — `© OpenStreetMap contributors` | 
| **Overpass API** | Consulta pontual de pontes, túneis e apoio | Somente no ETL (não no app) | Uso pontual respeitando limites | 
| **OpenFreeMap** | Tiles vetoriais do mapa base (+ pré-download) | Cliente MapLibre | Crédito obrigatório: `© OpenMapTiles` e `© OpenStreetMap` | 
| **CNEFE 2022 (IBGE)** | Busca precisa de endereços georreferenciados | Índice local offline (ETL) | Dados públicos IBGE | 
| **FABDEM V1-2 (30 m)** | **Fonte principal** de relevo: terreno sem telhados/árvores, para rampas de subida/descida | Download único no data.bris (Universidade de Bristol); raster usado só no ETL | **CC BY-NC-SA 4.0** (não comercial) — citar FABDEM / Copernicus | 
| **ANADEM v1.0 (30 m)** | Comparação e alternativa de relevo (remove só a vegetação) | Tile MGRS `23K`, pela página do ANADEM ou pelo OpenTopography (ETL) | Gratuito; licença não declarada na página (confirmar) — citar Laipelt et al. (2024) | 
| **CEMADEN (via PED)** | Chuva **observada** nos pluviômetros (1 h / 24 h / 96 h) | API REST com cadastro e token temporário | Dados abertos — citar `CEMADEN` | 
| **Open-Meteo** | Previsão de chuva (3 h), nevoeiro (WMO 45/48) e visibilidade | API REST com cache 10 min | Plano grátis não comercial (`< 10k req/dia`) — **CC BY 4.0** | 
| **DFC Petrópolis** *(PMRR 2017, Ilhas de Segurança, Pontos de Apoio)* | Polígonos de risco e candidatos a Ponto Seguro | Solicitar arquivos via `defesacivil@petropolis.rj.gov.br` / LAI (ETL) | Sem licença pública explícita — confirmar uso e data *(não usar estado das cancelas)* | 
| **SIG Petrópolis** | Escolas, saúde, polícia (apoio a Ponto Seguro) | Exportação/ETL offline | Sem camada de risco própria; confirmar licença municipal | 
| **Clima e Radar** | *Fora do cálculo de rotas* | No máximo link externo *"Ver radar"* | Sem API pública nem termos de reuso | 

#### 8.2.1 Relevo (topografia): decisão e cálculo das rampas

**Decisão:** baixar o modelo de elevação **uma única vez** e pré-calcular altitude e rampas no ETL. O app e o backend **não consultam API de elevação** em tempo de execução.

* **Fonte principal, FABDEM V1-2 (30 m):** parte do Copernicus GLO-30 e remove árvores e edificações. Baixar o pacote `S30W050-S20W040` no repositório data.bris e usar o arquivo `S23W044`, que cobre Petrópolis.

* **Comparação e alternativa, ANADEM v1.0 (30 m):** modelo de terreno para a América do Sul que remove só o viés da vegetação ([tile `23K`](https://metadados.snirh.gov.br/files/anadem_v1_tiles/anadem_v1_23K.tif)). Nos testes dos próprios autores, o FABDEM foi melhor em área urbana. Adotar o ANADEM se ele acertar mais na validação em campo, ou se a restrição não comercial do FABDEM virar impedimento (confirmar antes a licença).

* **Avaliados e não adotados:** MDE IBGE RJ-25 (20 m, mas é modelo de superfície, com erro vertical médio de ±5 m); Open-Elevation (plano gratuito com grade de 250 m e 1.000 pontos/mês); Open Topo Data (consulta ponto a ponto, limitada a 1.000 chamadas/dia).

* **Levantamento a laser (LiDAR):** não foi encontrado um conjunto aberto de Petrópolis; vale perguntar à Defesa Civil/Prefeitura.

**Cálculo no ETL (`03_enriquecer_fabdem.py`):**

1. Recortar o raster pelo limite do município (OSM), com folga de cerca de 500 m.

2. Amostrar a altitude ao longo de cada via a cada 10–20 m (interpolação bilinear).

3. Suavizar o perfil e calcular as rampas em janelas de 50–100 m, separando subida e descida.

4. Em pontes, túneis e viadutos (`bridge=*`, `tunnel=*`), interpolar entre as cabeceiras em vez de ler o raster.

5. Gravar no grafo a altitude dos nós (`elevacao_m`), o perfil do trecho (`perfil_altitude_m`, usado no gráfico da RF12) e as rampas no sentido origem → destino. No sentido contrário, subida e descida se invertem.

**Limitação:** um erro de 3 m em 20 m de rua cria uma rampa falsa de 15%. Os bloqueios por inclinação (RN05/RN06) só são confiáveis depois da validação em campo (**CT15**).

### 8.3 Fluxo de Arquitetura e Modelagem Matemática

```
[ETL Offline: Geofabrik + CNEFE 2022 + FABDEM 30m + DFC/SIG + Overpass]
                                │
                                ▼
        [Grafo Ponderado + Índice de Endereços + Zonas de Risco]
                                │
                                ▼
[Backend FastAPI (A* 2 passadas + Dijkstra)] ◄──► [Cache: CEMADEN/PED + Open-Meteo]
                                │
                             (HTTPS)
                                ▼
  [App Flutter: OpenFreeMap (Offline 50MB) + Map Matching Local + TTS 2º plano]
```

No grafo direcionado $G = (V, E)$, cada aresta $e$ recebe custo dinâmico:

$$
g(e) = t_{\text{base}}(e) \cdot \left(1 + P_{\text{inclinacao}} + P_{\text{pavimento}} + P_{\text{risco\_climatico}}\right)
$$

* **1ª Passada (A\*):** Bloqueio rígido ($g(e) = \infty$) para restrições físicas do veículo, conversões proibidas e zonas de risco conforme RN07.

* **2ª Passada (A\*):** Caso a 1ª não encontre rota, substitui o bloqueio climático por penalidade finita alta (`+50,0`) para retornar o caminho de **menor exposição** (RN08).

* **Dijkstra ($h(n) = 0$):** Localiza a **Ilha de Segurança / Ponto Seguro** mais próximo.

### 8.4 Estrutura de Pastas e Arquivos (`safo/`)

```
safo/
├── README.md                                  # Visão geral, setup, licenças e build APK/limitado
├── .gitignore
├── docs/
│   ├── documentacao_safo.md                   # Especificação completa revisada (Seções 1 a 10 + i18n)
│   ├── manual_de_uso.md                       # Manual do usuário final (PT-BR / EN-US)
│   └── diagramas/
│       └── fluxo_uso.png                      # Fluxograma oficial de telas
├── etl/                                       # Pipeline offline
│   ├── requirements.txt
│   ├── data/raw/ e data/processed/            # Geofabrik, CNEFE 2022, FABDEM 30m (+ ANADEM), DFC/SIG
│   └── scripts/
│       ├── 01_recortar_osm.py                 # Malha + conversões proibidas
│       ├── 02_extrair_overpass.py             # Pontes, túneis e restrições pontuais
│       ├── 03_enriquecer_fabdem.py            # Altitude suavizada e rampas subida/descida (8.2.1)
│       ├── 04_cruzar_zonas_risco.py           # Interseção TrechoViario x ZonaRisco (DFC)
│       ├── 05_indexar_cnefe.py                # Índice local de endereços (CNEFE 2022 + OSM)
│       └── 06_gerar_grafo_e_pontos.py         # Grafo final e Ilhas de Segurança / Pontos Seguros
├── backend/                                   # API FastAPI + Motor A* / Dijkstra
│   ├── requirements.txt e .env.example        # Token PED/CEMADEN e parâmetros de cache
│   ├── app/
│   │   ├── main.py, config.py
│   │   ├── api/routes/                        # routing.py, weather.py, geocode.py, layers.py
│   │   ├── core/                              # graph_loader, cost_function, astar, dijkstra, maneuver_builder
│   │   ├── services/                          # weather_service (CEMADEN+Open-Meteo), vehicle_profiles, bounds_validator
│   │   └── models/schemas.py
│   └── tests/                                 # test_astar_dijkstra, test_cost_and_vehicles, test_weather_rules
└── mobile/                                    # App Flutter (Android MVP + Desktop futuro com `maplibre`)
    ├── pubspec.yaml e l10n.yaml
    ├── assets/map_styles/                     # safo_light.json e safo_dark.json
    ├── assets/icons/                          # logo_safo.webp, logo_o_azul.webp, logo_o_branco.webp, map_sprites/
    └── lib/
        ├── l10n/                              # app_pt.arb e app_en.arb
        ├── theme/                             # safo_colors, safo_typography, safo_dimensions, safo_theme
        ├── models/                            # vehicle_profile, weather_condition, route_result, local_preferences
        ├── services/                          # api_client, location_service (2º plano), map_matching_service, tts_service, offline_map_service, preferences_service
        ├── widgets/                           # headers/ (H1–H3), footers/ (F1–F3), map/, alerts/
        └── screens/                           # splash, legal_notice, home, options, route_wizard/, route_preview, navigation
```

## 9. Estrutura de Dados

### 9.1 Entidades do Backend (MVP)

* **`NoViario`:** `id (PK), latitude, longitude, elevacao_m, geometria (Point)`

* **`TrechoViario`:** `id (PK), osm_way_id, no_origem_id (FK), no_destino_id (FK), nome_via, tipo_via, pavimento, comprimento_m, velocidade_max_kmh, inclinacao_subida_pct, inclinacao_descida_pct, perfil_altitude_m, fonte_relevo, raio_curvatura_min_m, mao_unica, altura_max_m, largura_max_m, peso_max_t, geometria (LineString)`

* **`RestricaoConversao`:** `id (PK), trecho_entrada_id (FK), no_via_id (FK), trecho_saida_id (FK), tipo (proibida | obrigatoria)`

* **`PerfilVeiculo`:** `id (PK, 1..6), nome_pt, nome_en, rampa_subida_max_pct, rampa_descida_max_pct, fator_reducao_carga, altura_m, largura_m, comprimento_m, peso_t, tolera_paralelepipedo_molhado, tolera_via_sem_asfalto`

* **`ZonaRisco`:** `id (PK), tipo_risco, grau_risco, fonte, data_importacao, licenca_ref, geometria (MultiPolygon)`

* **`TrechoZonaRisco`:** `trecho_id (FK), zona_risco_id (FK), percentual_intersecao`

* **`PontoSeguro`:** `id (PK), nome, tipo (ilha_seguranca | ponto_apoio | saude | escola), endereco, latitude, longitude, no_viario_proximo_id (FK), fonte, status_confirmado`

* **`CacheClima`:** `id (PK), regiao_celula, chuva_1h_mm, chuva_24h_mm, chuva_96h_mm, previsao_3h_mm, nivel_pluviometrico (0..3), nevoeiro_ativo, visibilidade_m, codigo_wmo, fonte_utilizada (Open-Meteo | CEMADEN | Cache), atualizado_em`

### 9.2 Dados Transientes e Locais (MVP)

* **`RotaCalculada` (em memória — não gravada em log/banco):** `modo_operacao, passada_utilizada (1 | 2), algoritmo_usado, perfil_veiculo_id, veiculo_carregado, clima_aplicado, distancia_total_m, tempo_estimado_s, inclinacao_subida_max_pct, inclinacao_descida_max_pct, geometria_rota, instrucoes_manobra, perfil_elevacao, alertas_e_desvios, possui_trecho_critico, rota_comparacao_simples, frescor_dados`

* **`PreferenciaLocal` (`SharedPreferences`):** `idioma, tema_exibicao, ultimo_perfil_veiculo_id, modo_audio, aviso_legal_aceito`

## 10. Testes, Critérios de Aceite, Riscos e Cronograma

### 10.1 Critérios para Considerar Pronto (MVP)

* APK Android instalável sem *crashes*, cobrindo todo o fluxo da Seção 6 (incluindo aceite do aviso legal no 1º acesso).

* Motor **A\* (2 passadas) + Dijkstra** validado para as 6 categorias, conversões proibidas, carga, FABDEM (subida/descida), 1h/24h/96h + previsão e nevoeiro.

* Rampas conferidas em campo, em 3–4 ladeiras conhecidas (**CT15**), antes de confiar nos bloqueios por inclinação.

* Latência dentro das metas (`3–5 s` inicial; `2–3 s` recálculo local/API), créditos obrigatórios visíveis (`OpenStreetMap`, `OpenMapTiles`, `CC BY 4.0`, `Copernicus/FABDEM`, `CEMADEN`, `DFC`) e conformidade LGPD (sem gravação de coordenadas em logs).

### 10.2 Cenários Críticos de Validação (CT01–CT15)

| ID | Cenário | Resultado Esperado | 
| ----- | ----- | ----- | 
| **CT01** | Campo vazio ou endereço fora de Petrópolis | Bloqueia avanço com aviso do limite geográfico sem perder demais dados. | 
| **CT02** | Moto vs. Carreta + *Veículo carregado* + conversão proibida | Carreta bloqueada em vias estreitas, curvas fechadas, conversões proibidas e rampas `> 8%/7%`; carga reduz limite em **25%**. | 
| **CT03** | Regras 1 h / 24 h / 96 h + Previsão 3 h (sem sobreposição) | Valores exatos (`10 mm/h`, `60 mm/24h`) caem em **Nível 2** sem ambiguidade; áreas DFC ocultas apenas em **Nível 0**. | 
| **CT04** | Detecção ou simulação de *Nevoeiro* + Comparação justa | Reduz velocidade em **30%** no ETA; `Rota simples` comparada sob o mesmo nevoeiro para isolar o tempo real do desvio. | 
| **CT05** | Simulação combinada (`Chuva Forte` + `Nevoeiro`) | Aplica bloqueios do Nível 3 e reduz velocidade em 30%, exibindo ambos os alertas. | 
| **CT06** | Destino sem alternativa segura (2ª passada) | 1ª passada falha; 2ª passada retorna menor exposição (`+50,0`), exige ciência, exibe **"Não saia agora"** e botão **Ir para Ponto Seguro** (Dijkstra). | 
| **CT07** | Falha climática (sem OpenWeather) | Cadeia `Cache (≤ 30 min) → CEMADEN → Nível 1 conservador`; **nunca** recomenda `Rota simples`. | 
| **CT08** | *Map matching* local em área de sombra | Ignora ruído (`< 40 m` ou `< 4 s` ou precisão `> 25 m`); recalcula ao afastar `> 40 m` por `4 s`. | 
| **CT09** | Navegação com tela apagada / segundo plano (**RF07**) | Continua emitindo alertas e comandos de voz (TTS) sem encerrar o GPS. | 
| **CT10** | Gráfico de elevação subida/descida (**RF12**) | Exibe corretamente rampa máxima de subida e de descida calculadas via FABDEM. | 
| **CT11** | GPS desativado ou negado | Solicita permissão e redireciona para `Localização dada` se recusada. | 
| **CT12** | Responsividade, Tema, Idioma, Encerrar (`≥ 48 dp`) e Créditos | Layout íntegro em `360×640 dp`, `768×1024 dp` (tablet) e Desktop; botão Encerrar `≥ 108×48 dp`; créditos `OpenMapTiles`/`Copernicus`/`CC BY 4.0` visíveis. | 
| **CT13** | Persistência local e tráfego **HTTPS** (LGPD) | Mantém preferências e aceite legal após reiniciar; tráfego exclusivamente **HTTPS**; logs do servidor sem coordenadas. | 
| **CT14** | Mapa pré-baixado (**RF18**) | Bloco de Petrópolis (`≤ 50 MB / 3.000 tiles`) carrega visualmente mesmo em modo avião. | 
| **CT15** | Validação do relevo em 3–4 ladeiras conhecidas (inclinômetro em campo) | Rampa calculada difere da medida em até **3 pontos percentuais** (limite inicial sugerido); acima disso, ajustar a suavização ou comparar com o ANADEM. | 

### 10.3 Riscos do Projeto e Mitigação

* **Indisponibilidade ou falta de licença do DFC/SIG:** Solicitar arquivos oficialmente via `defesacivil@petropolis.rj.gov.br` / LAI no início do cronograma.

* **Hibernação do Render grátis (\~60 s):** Usar execução local durante apresentações ou portar o motor A\*/Dijkstra para Dart.

* **Restrição futura de APKs (jan/2027):** Utilizar conta de distribuição limitada Google (até 50 aparelhos).

* **Rampa imprecisa (pixel de 30 m em ruas de encosta):** Suavizar o perfil, validar em campo (CT15) e comparar com o ANADEM onde houver diferença.

* **Licenças do relevo:** O FABDEM veta uso comercial (CC BY-NC-SA 4.0) e o OSM usa ODbL (compartilha-igual). Conferir a compatibilidade antes de publicar o grafo processado (ex.: no GitHub).

### 10.4 Cronograma Sugerido (12 Semanas)

* **Semanas 1–2:** Solicitação dos arquivos DFC/SIG (e consulta sobre LiDAR), cadastro na PED/CEMADEN e download Geofabrik, CNEFE 2022, FABDEM e ANADEM.

* **Semanas 3–5:** Pipeline ETL (Scripts `01` a `06`), geração do grafo com inclinações subida/descida e conversões proibidas, e primeira validação das rampas em campo (CT15).

* **Semanas 6–7:** Backend FastAPI (`A*` em 2 passadas, `Dijkstra`, cache CEMADEN/Open-Meteo e testes `pytest`).

* **Semanas 8–10:** App Flutter (UI/temas, OpenFreeMap offline, *map matching* local, TTS em 2º plano e i18n PT/EN).

* **Semanas 11–12:** Testes CT01–CT15, ajustes de campo em Petrópolis, documentação final e entrega do APK.

## Apêndice — Textos do Programa e Microcopy (i18n)

Compatível com `app_pt.arb` e `app_en.arb` do Flutter.

### A.1 Header, Footer e Créditos Obrigatórios

| Chave (i18n) | Português (pt-BR) | Inglês (en-US) | 
| ----- | ----- | ----- | 
| `app_name` | Safô | Safô | 
| `app_subtitle` | Rotas Seguras · Petrópolis | Safe Routes · Petrópolis | 
| `header_step_counter` | Etapa {atual} de {total} | Step {atual} of {total} | 
| `footer_attribution_osm` | © OpenStreetMap contributors · © OpenMapTiles | © OpenStreetMap contributors · © OpenMapTiles | 
| `footer_attribution_sources` | Clima: CEMADEN · Open-Meteo (CC BY 4.0) · Terreno: FABDEM / Copernicus · Risco: DFC Petrópolis | Weather: CEMADEN · Open-Meteo (CC BY 4.0) · Terrain: FABDEM / Copernicus · Hazards: DFC Petrópolis | 
| `footer_version_label` | Safô v{versao} · Projeto Acadêmico | Safô v{versao} · Academic Project | 
| `footer_legal_link` | Aviso de responsabilidade | Safety notice | 
| `footer_nav_eta_label` | Chegada {hora} | Arrival {hora} | 
| `footer_nav_remaining` | {min} min · {km} km | {min} min · {km} km | 

### A.2 Alertas, Contingência, "Não saia agora" e Voz (TTS)

| Chave (i18n) | Português (pt-BR) | Inglês (en-US) | 
| ----- | ----- | ----- | 
| `critical_do_not_leave_title` | Recomendação: não saia agora | Recommendation: do not depart now | 
| `critical_do_not_leave_body` | Há risco severo de deslizamento ou alagamento na região. A orientação municipal é evitar dirigir durante o alerta máximo. | Severe landslide or flooding risk in the area. Local guidance advises against driving during peak alerts. | 
| `critical_no_safe_title` | Atenção: trecho crítico inevitável | Warning: unavoidable critical segment | 
| `critical_no_safe_body` | Todos os acessos compatíveis cruzam uma área de risco ativa. Exibimos um caminho de exposição reduzida. Você pode confirmar ou consultar a opção de Ponto Seguro. | All compatible routes cross an active hazard zone. We show a reduced-exposure path. You may acknowledge it or check the Safe Point option. | 
| `err_weather_down_body` | Não foi possível atualizar o clima agora. Por segurança, mantivemos o último nível conhecido (ou o nível preventivo de Chuva Fraca). | Could not refresh weather data right now. For safety, we kept the last known level (or a preventive Light Rain caution level). | 
| `nav_fog_banner` | Nevoeiro no trecho · Reduza a velocidade | Fog ahead · Reduce speed | 
| `preview_max_slope` | Subida máx.: {sub}% · Descida máx.: {des}% | Max climb: {sub}% · Max descent: {des}% | 
| `preview_btn_safe_point` | Ir para Ponto Seguro | Go to Safe Point | 
| `options_offline_map` | Mapa offline de Petrópolis | Offline map of Petrópolis | 
| `link_view_radar` | Ver radar externo (Clima e Radar) | View external radar (Clima e Radar) | 
| `tts_alert_fog` | Atenção: nevoeiro detectado à frente. Reduza a velocidade. | Caution: fog detected ahead. Reduce your speed. | 
| `tts_recalculating` | Rota alterada. Recalculando trajeto seguro. | Off route. Recalculating a safe path. | 
