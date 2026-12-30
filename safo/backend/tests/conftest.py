"""Fábrica de grafo TESTE: coordenadas sintéticas fora de Petrópolis."""
import pytest
from dataclasses import replace
from math import inf
from app.models.schemas import NoViario,TrechoViario,ZonaRisco,IntersecaoRisco,GrauRisco
from app.core.graph_loader import Grafo

@pytest.fixture
def edge():
    def f(id="ab",origem="A",destino="B",**kwargs):
        defaults=dict(comprimento_m=100.,inclinacao_subida_pct=0.,inclinacao_descida_pct=0.,
                      velocidade_max_kmh=36.,raio_curvatura_min_m=inf,
                      largura_max_m=3.,altura_max_m=5.,peso_max_t=50.,comprimento_max_m=20.,
                      perfil_altitude_m=(100.,100.))
        defaults.update(kwargs)
        return TrechoViario(id,origem,destino,**defaults)
    return f

@pytest.fixture
def graph():
    def f(edges,zonas=(),restricoes=(),pontos=(),extra=(),coords=None):
        ids={n for e in edges for n in (e.no_origem_id,e.no_destino_id)}|set(extra)
        coords=coords or {}
        return Grafo([NoViario(n,*coords.get(n,(0.,0.))) for n in sorted(ids)],list(edges),
                     list(zonas),list(restricoes),list(pontos))
    return f

@pytest.fixture
def risk():
    def f(id="Z",grau=GrauRisco.ALTO,regiao="TESTE"):
        return ZonaRisco(id,grau,regiao),IntersecaoRisco(id,100.)
    return f
