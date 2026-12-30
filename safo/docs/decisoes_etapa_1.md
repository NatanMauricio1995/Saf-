# Registro de decisões — Etapa 1
Data: 30/12/2026. Documento complementar ao original. Em caso de conflito,
as cinco correções explicitamente aprovadas têm precedência.

## 1. Contingência climática (RN02/RN09, CT07)
Cada região mantém separadamente as leituras de CEMADEN e Open-Meteo.
Nível = maior entre as fontes (inclusive alertas expirados). Fonte ausente,
falha ou dado vencido: no mínimo Nível 1 para essa fonte, sem descartar o
último nível conhecido. A idade é calculada a partir do timestamp da leitura,
e não da tentativa de atualização. Cache: fresco até 10 min, cache até 30 min,
vencido acima de 30 min. Falha explícita é marcada mesmo dentro dos 30 min.
Nova leitura válida, não duplicada, da própria fonte pode reduzir o nível.
Uma leitura atrasada (acima de 30 min) pode elevar, mas não baixar alerta.
Leituras parcialmente inválidas não substituem o estado válido anterior.
Nevoeiro ausente = desconhecido; mantém alerta anterior quando necessário e
informa frescor/desatualização. Falha nunca alterna para Rota simples.

O motor permite exportar/restaurar checkpoint JSON climático com os timestamps
originais, testado em nova instância. Não grava o checkpoint automaticamente:
persistência confiável e recuperação no boot do backend serão integradas na
Etapa 3, sem histórico de localização.

## 2. Custo e segunda passada (RN07/RN08/RN13, CT05/CT06)
g(e) = tempo estimado × (1 + P_inclinação + P_pavimento + P_risco).
Nível 2 com risco alto/muito alto e Nível 3 com risco médio/alto/muito alto:
bloqueio na primeira passada; na segunda, substituir exclusivamente esse
bloqueio por P_risco = 50. Penalidades sobrepostas usam o máximo.
Não se aplica minimização lexicográfica da exposição. O custo 50 é multiplicador
aditivo (tempo × 51 se os demais termos forem zero), não 50 segundos.
A segunda passada continua obedecendo dimensões, peso, comprimento, inclinação,
curvatura, conversões, acesso, proibição de pavimento e sentido de circulação.
Segunda passada destaca arestas críticas, exige ciência e recomenda não sair.
Texto crítico PT/EN revisado: exposição reduzida / reduced-exposure.
Não implica segurança garantida nem mínimo absoluto de exposição medida.
Custo ponderado e ETA são distintos. Rota simples é selecionada sem clima,
mas o ETA da comparação é calculado com o mesmo nevoeiro por aresta.

## 3. Limites de veículo desconhecidos (RN05/RN06, CT02)
Altura, largura, peso e comprimento sem informação não bloqueiam por si só.
Categorias 4, 5 e 6: cada campo desconhecido gera aviso por aresta para
a futura pré-visualização. Categoria 1–3 não recebem esses quatro avisos.
Se limite conhecido for inferior ao veículo, bloqueio rígido.
Carga reduz em 25% ambas as rampas máximas; não inventa alteração de massa.

## 4. Pontos Seguros (RN08, CT06)
Ilhas de Segurança não exigem confirmação de abertura; demais pontos de apoio
(inclusive saúde/escola) exigem. São excluídos candidatos dentro de zona ativa
média/alta/muito alta. Primeiro procurar qualquer candidato alcançável sem
relaxamento do risco. Somente se nenhum for alcançável, aplicar +50 em Dijkstra.
Selecionar menor custo ponderado entre elegíveis; em empate no mesmo nó,
preferir ilha. Se nenhum elegível alcançável: 199 Defesa Civil e 193 Bombeiros.
Nenhum local real foi utilizado. Os telefones foram verificados em fonte
institucional: https://www.cbmerj.rj.gov.br/wp-content/uploads/2022/03/cartilha-bombeirinhos-em-acao-final.pdf

## 5. Conversões (RN05/RN13, CT02)
Estado (nó, aresta de chegada, contexto de prefixos de restrições).
Contexto via-way preserva o histórico necessário à restrição, sem guardar
o trajeto integral no estado. Suporta proibições e obrigações no_*/only_*.
Cada restrição contém usos de veículo e categorias aplicáveis.
A categoria 5 ou 6 contém caminhão e ônibus; a categoria 4 contém automóvel
e transporte de mercadorias. Sem subtipo explícito, usar todas as possibilidades
conservadoramente: se qualquer uso proibir a conversão, não permitir.
O motor permite subtipo opcional para testes; a decisão de como expor isso
na interface (ou não) fica para a etapa mobile. Não inventar categoria extra.
Interpretação: except exclui usos da restrição; restriction:hgv / :bus
atingem somente o uso correspondente. Regra específica substitui a genérica
para aquele uso na mesma relação. Contradições identificadas são rejeitadas
ou bloqueadas. Condicionais por horário e outros modos não modelados geram
erro explícito no compilador da etapa; exigem tratamento antes de rota real.
Referência: https://wiki.openstreetmap.org/wiki/Relation:restriction

## Parâmetros experimentais aprovados
- Inclinação: 0,5 × max(subida/limite_subida, descida/limite_descida)^2;
  acima do limite, bloqueio (não apenas penalidade).
- Raios para teste: 12,5 m no tipo 5, 15 m no tipo 6; não especificações reais.
- Velocidades estimadas para teste por classe OSM: 20/30/40/50/60/80/80 km/h
  (service/residential/tertiary/secondary/primary/trunk/motorway).
  Não são limites legais nem recomendações.
- Pedra molhada a partir de Nível 1 nos modos sensíveis ao clima:
  bloqueio da categoria 6 nunca relaxado. Rota simples ignora clima por definição.
- Estação mais próxima: função geométrica experimental com opção de raio máximo,
  sem integração PED. Associação deve ser estável; uma falha momentânea não
  dispara troca de estação capaz de baixar nível anterior.

## Decisões provisórias sem validação real — para confirmação antes do ETL
- Falta de inclinação bloqueia; raio desconhecido bloqueia tipos 5 e 6;
  pavimento desconhecido bloqueia tipos 5 e 6 (que não aceitam via sem asfalto).
  Nenhum valor foi inferido como seguro. Política provisória, não validada
  com cobertura OSM real.
- Classe sem velocidade explícita nem estimativa configurada bloqueia o cálculo;
  a tabela experimental será revista com dados reais.
- Pontos dentro de risco ativo médio/alto/muito alto ficam inelegíveis mesmo que
  sejam ilhas; confirmação de abertura nunca é exigida para ilhas, conforme aprovado.
- Restrições condicionais e acessos específicos devem ser tratados no ETL;
  não transformar restrição não compreendida em permissão.
- Parametrizar precisão geográfica, acessos, continuidade e limiar de associação
  de pluviômetros durante o ETL; validar rampas em campo antes da utilização.
