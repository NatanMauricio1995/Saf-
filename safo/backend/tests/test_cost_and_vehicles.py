import pytest
from math import inf
from app.services.vehicle_profiles import PERFIS,Veiculo
from app.services.weather_service import ContextoClima,Nivel
from app.core.cost_function import custo_aresta
from app.models.schemas import Pavimento,GrauRisco
from app.config import MotorConfig
CFG=MotorConfig()

@pytest.mark.parametrize("categoria,sub,des,width,height,length,weight",[
(1,22,20,.9,1.5,2.2,.3),(2,18,18,2,1.8,4.5,2),(3,25,22,2.1,2.1,4.8,3),
(4,15,14,2.3,2.6,6,3.5),(5,11,10,2.6,3.6,12,16),(6,8,7,2.6,4.2,18.6,45)])
def test_seis_perfis_CT02(categoria,sub,des,width,height,length,weight):
    p=PERFIS[categoria]
    assert (p.largura_m,p.altura_m,p.comprimento_m,p.peso_t)==(width,height,length,weight)
    assert Veiculo(categoria).limites_rampa==(sub,des)
    assert Veiculo(categoria,True).limites_rampa==(sub*.75,des*.75)

@pytest.mark.parametrize("campo,valor",[("altura_max_m",4.1),("largura_max_m",2.5),("peso_max_t",44.9),
    ("comprimento_max_m",18.5),("inclinacao_subida_pct",8.01),("inclinacao_descida_pct",7.01),
    ("raio_curvatura_min_m",14.9),("acesso_permitido",False)])
@pytest.mark.parametrize("passada",[1,2])
def test_bloqueios_rigidos_carretas_CT02(edge,graph,campo,valor,passada):
    e=edge(**{campo:valor})
    assert not custo_aresta(graph([e]),e,Veiculo(6),ContextoClima.simulacao(Nivel.FORTE),CFG,passada).permitido

@pytest.mark.parametrize("categoria",[1,2,3,4,5,6])
def test_inclinacao_limite_carregado_e_sinal(edge,graph,categoria):
    v=Veiculo(categoria,True)
    s,d=v.limites_rampa
    aceito=edge(inclinacao_subida_pct=s,inclinacao_descida_pct=d)
    assert custo_aresta(graph([aceito]),aceito,v,ContextoClima.simples(),CFG).permitido
    for chave,limite in (("inclinacao_subida_pct",s),("inclinacao_descida_pct",d)):
        bloqueado=edge(**{chave:limite+.001})
        assert not custo_aresta(graph([bloqueado]),bloqueado,v,ContextoClima.simples(),CFG,2).permitido

@pytest.mark.parametrize("categoria,molhado,terra",[(1,1.5,.3),(2,.2,.6),(3,0,.1),(4,.4,1.2),(5,1,inf),(6,inf,inf)])
def test_pavimento_CT02(edge,graph,categoria,molhado,terra):
    v=Veiculo(categoria)
    for pav,esperado in ((Pavimento.PARALELEPIPEDO,molhado),(Pavimento.SEM_ASFALTO,terra)):
        e=edge(pavimento=pav)
        for passada in (1,2):
            c=custo_aresta(graph([e]),e,v,ContextoClima.simulacao(Nivel.FRACA),CFG,passada)
            assert c.permitido==(esperado!=inf)
            if c.permitido: assert c.penalidade_pavimento==esperado

def test_carretas_pedra_seca_nao_bloqueia(edge,graph):
    e=edge(pavimento=Pavimento.PARALELEPIPEDO)
    assert custo_aresta(graph([e]),e,Veiculo(6),ContextoClima.simulacao(Nivel.FIRME),CFG).permitido
    assert custo_aresta(graph([e]),e,Veiculo(6),ContextoClima.simples(),CFG).permitido

@pytest.mark.parametrize("categoria",[1,2,3,4,5,6])
def test_ajuste_3_dimensoes_ausentes_avisa_apenas_4_a_6(edge,graph,categoria):
    e=edge(altura_max_m=None,largura_max_m=None,peso_max_t=None,comprimento_max_m=None)
    c=custo_aresta(graph([e]),e,Veiculo(categoria),ContextoClima.simples(),CFG,2)
    assert c.permitido
    campos=[x for x in c.avisos if x.startswith("limite_desconhecido:")]
    assert len(campos)==(4 if categoria>=4 else 0)

@pytest.mark.parametrize("nivel,grau,pen",[(Nivel.FIRME,GrauRisco.MUITO_ALTO,0),(Nivel.FRACA,GrauRisco.ALTO,2),
    (Nivel.FRACA,GrauRisco.MEDIO,0),(Nivel.MEDIA,GrauRisco.MEDIO,2),(Nivel.MEDIA,GrauRisco.ALTO,inf),
    (Nivel.FORTE,GrauRisco.MEDIO,inf),(Nivel.FORTE,GrauRisco.MUITO_ALTO,inf),(Nivel.FORTE,GrauRisco.BAIXO,0)])
def test_matriz_risco_CT03_CT05(edge,graph,risk,nivel,grau,pen):
    z,i=risk(grau=grau)
    e=edge(intersecoes=(i,))
    g=graph([e],zonas=[z])
    c=custo_aresta(g,e,Veiculo(2),ContextoClima.simulacao(nivel),CFG,1)
    d=custo_aresta(g,e,Veiculo(2),ContextoClima.simulacao(nivel),CFG,2)
    assert c.permitido==(pen!=inf)
    assert d.penalidade_climatica==(50 if pen==inf else pen)
    assert bool(d.criticas)==(pen==inf)

def test_sobreposicao_aplica_maximo(edge,graph,risk):
    a,i=risk("a",GrauRisco.MEDIO)
    b,j=risk("b",GrauRisco.ALTO)
    e=edge(intersecoes=(i,j))
    c=custo_aresta(graph([e],zonas=[a,b]),e,Veiculo(2),ContextoClima.simulacao(Nivel.FORTE),CFG,2)
    assert c.penalidade_climatica==50 and set(c.criticas)=={"a","b"}

def test_custo_nao_e_eta_CT04(edge,graph):
    e=edge(inclinacao_subida_pct=9)
    c=custo_aresta(graph([e]),e,Veiculo(2),ContextoClima.simulacao(Nivel.FIRME,True),CFG)
    assert c.eta_s==pytest.approx(10/.7)
    assert c.penalidade_inclinacao==pytest.approx(.125)
    assert c.custo_s==pytest.approx(c.eta_s*1.125)

def test_velocidade_ausente_conhecida_usa_estimativa(edge,graph):
    e=edge(velocidade_max_kmh=None,tipo_via="residential")
    c=custo_aresta(graph([e]),e,Veiculo(2),ContextoClima.simples(),CFG)
    assert c.eta_s==pytest.approx(12)
    assert "velocidade_estimada_nao_legal" in c.avisos

def test_informacao_fisica_nao_validada_nao_inventada(edge,graph):
    for kwargs in ({"inclinacao_subida_pct":None},{"raio_curvatura_min_m":None},{"pavimento":Pavimento.DESCONHECIDO}):
        e=edge(**kwargs)
        assert not custo_aresta(graph([e]),e,Veiculo(6),ContextoClima.simples(),CFG,2).permitido
