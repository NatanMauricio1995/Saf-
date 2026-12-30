"""Demonstração offline. Tudo em TESTE, inclusive pontos de apoio; sem coordenadas nos relatórios."""
import json
from datetime import datetime,timedelta,timezone
from math import inf
from app.models.schemas import NoViario,TrechoViario,ZonaRisco,IntersecaoRisco,GrauRisco,PontoSeguro,TipoPonto
from app.core.graph_loader import Grafo
from app.core.routing import calcular_rota,buscar_ponto_seguro
from app.services.weather_service import CacheClima,Leitura,Fonte,Nivel,ContextoClima
from app.services.vehicle_profiles import Veiculo

def edge(id,origem,destino,distancia,risco=(),**campos):
    return TrechoViario(id,origem,destino,distancia,0,0,velocidade_max_kmh=36,
        raio_curvatura_min_m=inf,intersecoes=risco,**campos)

def main():
    # Coordenadas integralmente sintéticas, não correspondem a Petrópolis.
    nos=[NoViario(n,0.,i*.00001) for i,n in enumerate(("A","B","C"))]
    zona=ZonaRisco("TESTE-RISCO",GrauRisco.ALTO,"TESTE")
    z=(IntersecaoRisco(zona.id,100),)
    e=[edge("TESTE-AB","A","B",20,z),edge("TESTE-AC","A","C",24000),
       edge("TESTE-CB","C","B",2,z)]
    grafo=Grafo(nos,e,[zona],pontos=[PontoSeguro("TESTE-ILHA","TESTE: ilha fictícia",TipoPonto.ILHA,"B",
                                              zona_ids=(zona.id,))])
    c=CacheClima()
    t=datetime(2026,12,30,12,tzinfo=timezone.utc)
    agora=t+timedelta(hours=4)
    c.registrar("TESTE",Leitura.cemaden(t,25,100,180),t)
    c.marcar_falha("TESTE",Fonte.CEMADEN)
    c.registrar("TESTE",Leitura.open_meteo(agora,0,0,1500),agora)
    clima=ContextoClima.automatico(c,grafo.regioes,agora)
    r=calcular_rota(grafo,"A","B",Veiculo(6),clima).rota
    p=buscar_ponto_seguro(grafo,"A",Veiculo(6),clima)
    cond=clima.condicao("TESTE")
    print(json.dumps({
        "ambiente":"TESTE — grafo, zonas e ponto fictícios; telefones oficiais",
        "nivel_retido":int(cond.nivel),
        "idade_cemaden_min":cond.frescor[0].idade_min,
        "estado_cemaden":cond.frescor[0].estado,
        "segunda_passada":r.passada,
        "arestas_TESTE":r.arestas,
        "custo_ponderado_s":r.custo_s,
        "ETA_s":r.eta_s,
        "exige_ciencia":r.exige_ciencia,
        "nao_saia_agora":r.nao_saia_agora,
        "avisos_dimensoes":r.avisos_por_trecho,
        "ponto_seguro":p.status,
        "telefones_emergencia":dict(p.telefones)
    },ensure_ascii=False,indent=2))

if __name__=="__main__": main()
