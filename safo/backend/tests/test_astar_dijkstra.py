import random
from math import inf
import pytest
from app.config import MotorConfig
from app.core.astar import astar
from app.core.dijkstra import dijkstra
from app.core.routing import calcular_rota,buscar_ponto_seguro
from app.core.turn_restrictions import compilar_restricao
from app.models.schemas import RestricaoConversao,TipoRestricao,PontoSeguro,TipoPonto,GrauRisco,Pavimento
from app.services.vehicle_profiles import Veiculo,Uso
from app.services.weather_service import ContextoClima,Nivel,CacheClima,Leitura,Fonte
from app.models.microcopy import TEXTOS
from datetime import datetime,timezone,timedelta

S=ContextoClima.simples()
R=ContextoClima.simulacao(Nivel.FORTE)

@pytest.mark.parametrize("busca",[astar,dijkstra])
def test_estado_aresta_chegada_nao_perde_caminho_valido_CT02(edge,graph,busca):
    # Chegar a B pela aresta mais barata invalida a próxima conversão.
    es=[edge("ab","A","B",comprimento_m=10),edge("ac","A","C",comprimento_m=20),
        edge("cb","C","B",comprimento_m=20),edge("bd","B","D",comprimento_m=10)]
    r=RestricaoConversao("r",("ab","bd"),TipoRestricao.PROIBIDA)
    g=graph(es,restricoes=[r])
    destino="D" if busca==astar else {"D"}
    assert busca(g,"A",destino,Veiculo(2),S).arestas==("ac","cb","bd")

@pytest.mark.parametrize("busca",[astar,dijkstra])
def test_via_way_sequencia_necessita_memoria_alem_da_ultima_aresta(edge,graph,busca):
    es=[edge("ab","A","B",comprimento_m=10),edge("ax","A","X",comprimento_m=20),
        edge("xb","X","B",comprimento_m=20),edge("bc","B","C",comprimento_m=10),edge("cd","C","D",comprimento_m=10)]
    r=RestricaoConversao("r",("ab","bc","cd"),TipoRestricao.PROIBIDA)
    g=graph(es,restricoes=[r])
    assert busca(g,"A","D" if busca==astar else {"D"},Veiculo(2),S).arestas==("ax","xb","bc","cd")

@pytest.mark.parametrize("busca",[astar,dijkstra])
def test_conversao_obrigatoria_inclusive_via_way(edge,graph,busca):
    es=[edge("ab","A","B"),edge("bc","B","C"),edge("cd","C","D"),
        edge("bx","B","X"),edge("cx","C","X"),edge("dx","D","X")]
    r=RestricaoConversao("r",("ab","bc","cd"),TipoRestricao.OBRIGATORIA)
    g=graph(es,restricoes=[r])
    assert busca(g,"A","X" if busca==astar else {"X"},Veiculo(2),S).arestas==("ab","bc","cd","dx")

def test_recalculo_respeita_historico_da_conversao(edge,graph):
    es=[edge("ab","A","B"),edge("bc","B","C"),edge("cd","C","D")]
    g=graph(es,restricoes=[RestricaoConversao("r",("ab","bc","cd"),TipoRestricao.PROIBIDA)])
    assert astar(g,"C","D",Veiculo(2),S,2,historico=("ab","bc")) is None
    assert astar(g,"C","D",Veiculo(2),S).arestas==("cd",)

@pytest.mark.parametrize("tags,cat,uso,bloqueado",[
    ({"restriction:hgv":"no_right_turn"},2,None,False),
    ({"restriction:hgv":"no_right_turn"},5,Uso.CAMINHAO,True),
    ({"restriction:hgv":"no_right_turn"},5,Uso.ONIBUS,False),
    ({"restriction:hgv":"no_right_turn"},6,None,True),
    ({"restriction:bus":"no_right_turn"},5,Uso.CAMINHAO,False),
    ({"restriction:bus":"no_right_turn"},5,Uso.ONIBUS,True),
    ({"restriction:bus":"no_right_turn"},6,None,True),
    ({"restriction":"no_right_turn","except":"bus"},5,Uso.ONIBUS,False),
    ({"restriction":"no_right_turn","except":"bus"},5,Uso.CAMINHAO,True),
    ({"restriction":"no_right_turn","except":"bus"},6,None,True),
    ({"restriction":"no_right_turn","except":"hgv;bus"},6,None,False),
    ({"restriction":"no_right_turn","except":"motorcar"},2,None,False),
    ({"restriction":"no_right_turn","except":"motorcar"},1,None,True),
])
def test_ajuste_5_aplicabilidade_categorias_modos(tags,cat,uso,bloqueado,edge,graph):
    regras=compilar_restricao("TESTE",("ab","bc"),tags)
    g=graph([edge("ab","A","B"),edge("bc","B","C")],restricoes=regras)
    v=Veiculo(cat,uso=uso)
    for passada in (1,2):
        assert (astar(g,"A","C",v,R,passada) is None)==bloqueado
        assert (dijkstra(g,"A",{"C"},v,R,passada) is None)==bloqueado

def test_ajuste_5_categorias_armazenadas_e_modo_especifico():
    hgv=compilar_restricao("hgv",("ab","bc"),{"restriction:hgv":"no_right_turn"})[0]
    assert hgv.categorias==frozenset({5,6})
    assert hgv.usos==frozenset({Uso.CAMINHAO})
    bus=compilar_restricao("bus",("ab","bc"),{"restriction:bus":"no_right_turn"})[0]
    assert bus.categorias==frozenset({5,6}) and bus.usos==frozenset({Uso.ONIBUS})
    exc=compilar_restricao("exc",("ab","bc"),{"restriction":"no_right_turn","except":"bus;hgv"})[0]
    assert exc.categorias==frozenset({1,2,3,4})
    with pytest.raises(ValueError): compilar_restricao("x",("a","b"),{"restriction:conditional":"no_right_turn @ (Mo-Fr)"})

def test_regra_especifica_substitui_generica_no_mesmo_modo(edge,graph):
    regras=compilar_restricao("TESTE",("ab","bc"),{"restriction":"no_right_turn","restriction:bus":"only_right_turn"})
    g=graph([edge("ab","A","B"),edge("bc","B","C"),edge("bd","B","D")],restricoes=regras)
    assert astar(g,"A","C",Veiculo(5,uso=Uso.ONIBUS),S)
    assert astar(g,"A","D",Veiculo(5,uso=Uso.ONIBUS),S) is None
    assert astar(g,"A","C",Veiculo(5,uso=Uso.CAMINHAO),S) is None

def test_bloqueio_total_fisico_nunca_relaxa(edge,graph,risk):
    z,i=risk()
    g=graph([edge(intersecoes=(i,),altura_max_m=1.0)],zonas=[z])
    assert calcular_rota(g,"A","B",Veiculo(6),R).rota is None
    assert astar(g,"A","B",Veiculo(6),R,2) is None

def test_molhado_carretas_nao_relaxa_nem_dijkstra(edge,graph,risk):
    z,i=risk()
    g=graph([edge(intersecoes=(i,),pavimento=Pavimento.PARALELEPIPEDO)],zonas=[z],
            pontos=[PontoSeguro("P","TESTE",TipoPonto.ILHA,"B")])
    assert calcular_rota(g,"A","B",Veiculo(6),R).rota is None
    assert buscar_ponto_seguro(g,"A",Veiculo(6),R).rota is None

def test_CT06_prim_passada_evitar_risco_antes_da_penalidade(edge,graph,risk):
    z,i=risk()
    g=graph([edge("ab","A","B",intersecoes=(i,)),edge("ac","A","C",comprimento_m=4000),
             edge("cb","C","B",comprimento_m=4000)],zonas=[z])
    r=calcular_rota(g,"A","B",Veiculo(2),R).rota
    assert r.passada==1 and r.arestas==("ac","cb") and not r.exige_ciencia
    assert r.nao_saia_agora and r.oferecer_ponto_seguro
    assert r.comparacao.arestas_simples==("ab",)
    assert r.comparacao.zonas_evitadas==("Z",)

def test_ajuste_2_peso_50_sem_prioridade_lexicografica(edge,graph,risk):
    z,i=risk()
    g=graph([edge("ab","A","B",comprimento_m=20,intersecoes=(i,)),
             edge("ac","A","C",comprimento_m=24000),
             edge("cb","C","B",comprimento_m=1,intersecoes=(i,))],zonas=[z])
    r=calcular_rota(g,"A","B",Veiculo(2),R).rota
    assert r.passada==2 and r.arestas==("ab",)
    assert r.custo_s==pytest.approx(2*51)
    assert r.eta_s==2 and r.exige_ciencia and r.nao_saia_agora
    assert r.trechos_criticos==("ab",)
    assert "exposição reduzida" in TEXTOS["pt-BR"]["critical_no_safe_body"]
    assert "reduced-exposure" in TEXTOS["en-US"]["critical_no_safe_body"]
    assert "menor exposição" not in TEXTOS["pt-BR"]["critical_no_safe_body"]

def test_CT04_CT05_comparacao_mesmo_nevoeiro_e_risco(edge,graph,risk):
    z,i=risk()
    g=graph([edge("ab","A","B",intersecoes=(i,)),edge("ac","A","C"),edge("cb","C","B")],zonas=[z])
    r=calcular_rota(g,"A","B",Veiculo(2),ContextoClima.simulacao(Nivel.FORTE,True)).rota
    assert r.arestas==("ac","cb") and r.eta_s==pytest.approx(20/.7)
    assert r.comparacao.eta_simples_mesmo_nevoeiro_s==pytest.approx(10/.7)
    assert r.comparacao.diferenca_eta_s==pytest.approx(10/.7)
    assert r.comparacao.apenas_comparacao
    assert "nevoeiro" in r.avisos_por_trecho["ac"]

def test_nevoeiro_hiperlocal_usa_mesma_condicao_por_aresta(edge,graph,risk):
    from app.services.weather_service import Condicao,Modo
    z,i=risk(regiao="X")
    g=graph([edge("ab","A","B",regiao="X",intersecoes=(i,)),edge("ac","A","C",regiao="Y"),
             edge("cb","C","B",regiao="X")],zonas=[z])
    clima=ContextoClima(Modo.AUTOMATICO,{"X":Condicao(Nivel.FORTE,True),"Y":Condicao(Nivel.FIRME,False)})
    r=calcular_rota(g,"A","B",Veiculo(2),clima).rota
    assert r.eta_s==pytest.approx(10+10/.7)
    assert r.comparacao.eta_simples_mesmo_nevoeiro_s==pytest.approx(10/.7)

def test_ajuste_3_previsualizacao_entrega_limites_ausentes(edge,graph):
    g=graph([edge(largura_max_m=None,peso_max_t=None)])
    r=calcular_rota(g,"A","B",Veiculo(6),S).rota
    assert set(r.avisos_por_trecho["ab"])=={"limite_desconhecido:largura","limite_desconhecido:peso"}

def test_CT07_clima_retido_realmente_altera_rota(edge,graph,risk):
    z,i=risk()
    g=graph([edge("ab","A","B",intersecoes=(i,)),edge("ac","A","C"),edge("cb","C","B")],zonas=[z])
    cache=CacheClima()
    t=datetime(2026,12,30,tzinfo=timezone.utc)
    cache.registrar("TESTE",Leitura(Fonte.CEMADEN,t,Nivel.FORTE),t)
    cache.marcar_falha("TESTE",Fonte.CEMADEN)
    atual=t+timedelta(hours=8)
    cache.registrar("TESTE",Leitura(Fonte.OPEN_METEO,atual,Nivel.FIRME,False),atual)
    r=calcular_rota(g,"A","B",Veiculo(2),ContextoClima.automatico(cache,g.regioes,atual)).rota
    assert r.arestas==("ac","cb")
    assert r.clima_por_regiao["TESTE"].frescor[0].idade_min==480
    assert "clima_contingencia" in r.avisos_por_trecho["ac"]

def test_ajuste_4_ilha_nao_precisa_abertura_apoio_sim(edge,graph):
    es=[edge("ab","A","B",comprimento_m=10),edge("ac","A","C",comprimento_m=20)]
    pontos=[PontoSeguro("apoio","TESTE APOIO",TipoPonto.APOIO,"B",False),
            PontoSeguro("ilha","TESTE ILHA",TipoPonto.ILHA,"C",False)]
    g=graph(es,pontos=pontos)
    r=buscar_ponto_seguro(g,"A",Veiculo(2),R)
    assert r.ponto.id=="ilha" and r.rota.algoritmo=="Dijkstra"
    pontos[0]=PontoSeguro("apoio","TESTE APOIO",TipoPonto.APOIO,"B",True)
    assert buscar_ponto_seguro(graph(es,pontos=pontos),"A",Veiculo(2),R).ponto.id=="apoio"

def test_ajuste_4_dijkstra_prioriza_ponto_sem_bloqueio_antes_segunda_passada(edge,graph,risk):
    z,i=risk()
    es=[edge("ab","A","B",intersecoes=(i,),comprimento_m=20),edge("ac","A","C",comprimento_m=30000)]
    pontos=[PontoSeguro("ilha","TESTE ILHA",TipoPonto.ILHA,"B"),
            PontoSeguro("apoio","TESTE APOIO",TipoPonto.APOIO,"C",True)]
    g=graph(es,pontos=pontos,zonas=[z])
    r=buscar_ponto_seguro(g,"A",Veiculo(2),R)
    assert r.ponto.id=="apoio" and r.rota.passada==1
    g=graph(es,pontos=pontos[:1],zonas=[z])
    r=buscar_ponto_seguro(g,"A",Veiculo(2),R)
    assert r.ponto.id=="ilha" and r.rota.passada==2 and r.rota.exige_ciencia
    assert r.rota.custo_s==pytest.approx(2*51)

def test_ajuste_4_ponto_critico_excluido_e_telefones(edge,graph,risk):
    z,i=risk()
    g=graph([edge("ab","A","B")],zonas=[z],pontos=[PontoSeguro("ilha","TESTE",TipoPonto.ILHA,"B",zona_ids=("Z",))])
    r=buscar_ponto_seguro(g,"A",Veiculo(2),R)
    assert r.status=="nenhum_ponto_alcancavel" and r.rota is None
    assert dict(r.telefones)=={"Defesa Civil":"199","Bombeiros":"193"}
    assert buscar_ponto_seguro(graph([edge()]),"A",Veiculo(2),R).telefones==r.telefones
    with pytest.raises(ValueError): buscar_ponto_seguro(g,"A",Veiculo(2),S)

def test_ponto_confirmado_mas_restricao_fisica_impede_acesso(edge,graph):
    g=graph([edge(altura_max_m=2)],pontos=[PontoSeguro("P","TESTE",TipoPonto.APOIO,"B",True)])
    assert buscar_ponto_seguro(g,"A",Veiculo(6),R).status=="nenhum_ponto_alcancavel"

def test_direcionalidade_e_inclinacao_CT10(edge,graph):
    g=graph([edge(inclinacao_subida_pct=7,inclinacao_descida_pct=2,perfil_altitude_m=(100.,102.,101.)),
             edge("ba","B","A",inclinacao_subida_pct=2,inclinacao_descida_pct=7,perfil_altitude_m=(101.,102.,100.))])
    ida=calcular_rota(g,"A","B",Veiculo(2),S).rota
    volta=calcular_rota(g,"B","A",Veiculo(2),S).rota
    assert (ida.subida_max_pct,ida.descida_max_pct)==(7,2)
    assert (volta.subida_max_pct,volta.descida_max_pct)==(2,7)
    assert volta.perfil_elevacao_m==(101.,102.,100.)

def test_grafo_direcionado_sem_retorno(edge,graph):
    g=graph([edge()])
    assert calcular_rota(g,"B","A",Veiculo(2),S).rota is None

@pytest.mark.parametrize("categoria",list(range(1,7)))
@pytest.mark.parametrize("passada",[1,2])
def test_astar_dijkstra_mesmo_custo_com_heuristica_nao_nula(edge,graph,risk,categoria,passada):
    z,i=risk()
    rng=random.Random(123)
    coords={str(k):(0,k*.0001) for k in range(6)}
    es=[]
    for j in range(6):
        for k in range(6):
            if k!=j and (abs(k-j)==1 or rng.random()<.3):
                es.append(edge(f"{j}-{k}",str(j),str(k),comprimento_m=rng.uniform(100,300),
                               velocidade_max_kmh=rng.choice([20,36,60]),
                               intersecoes=(i,) if rng.random()<.25 else ()))
    g=graph(es,zonas=[z],coords=coords)
    clima=ContextoClima.simulacao(Nivel.MEDIA,True)
    a=astar(g,"0","5",Veiculo(categoria),clima,passada)
    d=dijkstra(g,"0",{"5"},Veiculo(categoria),clima,passada)
    assert (a is None)==(d is None)
    if a: assert a.custo_s==pytest.approx(d.custo_s)

def test_rejeita_comprimento_inconsistente_heuristica(edge,graph):
    with pytest.raises(ValueError): graph([edge(comprimento_m=1)],coords={"A":(0,0),"B":(0,.1)})

def test_obrigacoes_contraditorias_nao_abrem_conversoes(edge,graph):
    es=[edge("ab","A","B"),edge("bc","B","C"),edge("bd","B","D")]
    regras=[RestricaoConversao("1",("ab","bc"),TipoRestricao.OBRIGATORIA),
            RestricaoConversao("2",("ab","bd"),TipoRestricao.OBRIGATORIA)]
    g=graph(es,restricoes=regras)
    assert astar(g,"A","C",Veiculo(2),S) is None
    assert dijkstra(g,"A",{"C","D"},Veiculo(2),R,2) is None

def test_restricao_especifica_e_excecao_contraditorias_rejeitadas():
    with pytest.raises(ValueError):
        compilar_restricao("x",("a","b"),{"restriction:bus":"no_right_turn","except":"bus"})

def test_sem_rota_tambem_retorna_idade_climatica(edge,graph):
    g=graph([edge(altura_max_m=1)])
    t=datetime(2026,12,30,tzinfo=timezone.utc)
    c=CacheClima()
    c.registrar("TESTE",Leitura(Fonte.CEMADEN,t,Nivel.FORTE),t)
    clima=ContextoClima.automatico(c,g.regioes,t+timedelta(hours=2))
    r=calcular_rota(g,"A","B",Veiculo(6),clima)
    assert not r.rota and r.clima_por_regiao["TESTE"].frescor[0].idade_min==120
    p=buscar_ponto_seguro(g,"A",Veiculo(6),clima)
    assert p.clima_por_regiao["TESTE"].frescor[0].idade_min==120

def test_peso_50_com_oraculo_exaustivo_independente(edge,graph,risk):
    # DAG com três rotas possíveis; custos calculados manualmente.
    z,i=risk()
    es=[edge("ab","A","B",comprimento_m=20,intersecoes=(i,)),
        edge("ac","A","C",comprimento_m=30),edge("cb","C","B",comprimento_m=30,intersecoes=(i,)),
        edge("ad","A","D",comprimento_m=450),edge("db","D","B",comprimento_m=10,intersecoes=(i,))]
    g=graph(es,zonas=[z])
    custos={("ab",):2*51,("ac","cb"):3+3*51,("ad","db"):45+1*51}
    melhor=min(custos,key=custos.get)
    for busca in (astar,dijkstra):
        r=busca(g,"A","B" if busca==astar else {"B"},Veiculo(2),R,2)
        assert r.arestas==melhor and r.custo_s==custos[melhor]
