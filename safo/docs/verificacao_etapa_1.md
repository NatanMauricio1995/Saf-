# Matriz de verificação da Etapa 1

| Teste oficial | Validação nesta entrega | Evidência |
|---|---|---|
| CT01 | Pendente. Validação territorial/endereço requer ETL/API. | Futuro |
| CT02 | Perfis, carga, dimensões, peso, comprimento, raio, sentido, acesso, pavimento, turnos e exceções em grafo TESTE. | test_cost_and_vehicles.py; test_astar_dijkstra.py |
| CT03 | Fronteiras dos 4 indicadores (36 combinações), maior nível e matriz de risco. Polígonos visuais não testados. | test_weather_rules.py; test_cost_and_vehicles.py |
| CT04 | Nevoeiro (WMO, visibilidade), redução no ETA, comparação sob mesmo nevoeiro por trecho. | test_weather_rules.py; test_astar_dijkstra.py |
| CT05 | Bloqueios climáticos e ETA na simulação forte+nevoeiro; UI ainda não feita. | test_astar_dijkstra.py |
| CT06 | Segunda passada +50, custo ponderado, alertas e busca de ponto; escolha e abertura, emergência. | test_astar_dijkstra.py |
| CT07 | Fontes independentes; falha parcial/total; nível retido após 30 min e por horas, idade; recuperação somente por nova leitura; sem Rota simples automática. | test_weather_rules.py; test_astar_dijkstra.py |
| CT08 | Pendente: map matching e reconexão mobile. | Futuro |
| CT09 | Pendente: GPS/TTS em segundo plano. | Futuro |
| CT10 | Parcial: perfil de elevação e inclinações por sentido em grafo TESTE; não FABDEM e UI. | test_astar_dijkstra.py |
| CT11 | Pendente: permissões GPS. | Futuro |
| CT12 | Pendente: layout, tema, idiomas e créditos. Desktop fora do MVP. | Futuro |
| CT13 | Pendente: preferências, HTTPS e logs HTTP. Motor offline não tem servidor, nem persistência de localização. | Futuro |
| CT14 | Pendente: mapa offline. | Futuro |
| CT15 | Pendente: validação do relevo em campo. | Futuro |

## Cinco ajustes aprovados
1. `test_CT07_nivel_3_nao_cai_depois_de_vencer_cache`, `test_CT07_previsao_retida_se_falha_so_open_meteo`,
   `test_recuperacao_exige_leitura_nova_da_fonte_que_falhou`, `test_leitura_parcial_invalida_nao_baixa_nivel`,
   `test_sem_rota_tambem_retorna_idade_climatica`, além de outros testes de frescor.
2. `test_ajuste_2_peso_50_sem_prioridade_lexicografica`, `test_peso_50_com_oraculo_exaustivo_independente`.
3. `test_ajuste_3_dimensoes_ausentes_avisa_apenas_4_a_6`, `test_ajuste_3_previsualizacao_entrega_limites_ausentes`.
4. `test_ajuste_4_ilha_nao_precisa_abertura_apoio_sim`, `test_ajuste_4_dijkstra_prioriza_ponto_sem_bloqueio_antes_segunda_passada`,
   `test_ajuste_4_ponto_critico_excluido_e_telefones`.
5. `test_ajuste_5_aplicabilidade_categorias_modos`, `test_ajuste_5_categorias_armazenadas_e_modo_especifico`,
   `test_via_way_sequencia_necessita_memoria_alem_da_ultima_aresta`,
   `test_conversao_obrigatoria_inclusive_via_way`.

O resultado de aprovação de testes Pytest não equivale à segurança real de
um trajeto nem ao aceite final dos CT01–CT15. Os tempos de execução dos
testes não são benchmark de latência de uma API ou de um grafo de Petrópolis.

### Saídas auditáveis
Na pasta `backend/resultados/`: saída integral de pytest -v, saída resumida
de pytest -q, versões de execução e saída da demonstração. Esses arquivos
são gerados pelos comandos, não fabricados.
