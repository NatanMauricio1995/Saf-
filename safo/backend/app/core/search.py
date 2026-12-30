"""Busca em estados expandidos. A* e Dijkstra compartilham o mesmo relaxamento."""
from dataclasses import dataclass
from itertools import count
from heapq import heappop,heappush
from math import inf
from app.core.cost_function import Custo,custo_aresta,velocidade
from app.core.geometry import haversine
from app.core.graph_loader import Grafo
from app.core.turn_restrictions import Estado,RegrasConversao
from app.services.vehicle_profiles import Veiculo
from app.services.weather_service import ContextoClima
from app.config import MotorConfig

@dataclass(frozen=True)
class Caminho:
    destino_id: str
    arestas: tuple[str,...]
    custos: tuple[Custo,...]
    custo_s: float
    expandiu: int

def buscar(grafo:Grafo,origem:str,destinos:set[str],veiculo:Veiculo,ctx:ContextoClima,
           config:MotorConfig,passada:int,algoritmo:str,
           historico:tuple[str,...]=()) -> Caminho | None:
    if origem not in grafo.nos or not destinos or not destinos <= set(grafo.nos):
        raise ValueError("Origem/destino inválido")
    if algoritmo not in {"A*","Dijkstra"} or (algoritmo=="A*" and len(destinos)!=1):
        raise ValueError("Algoritmo/destinos inválidos")
    if passada not in (1,2): raise ValueError("Passada inválida")
    if historico:
        if any(e not in grafo.trechos for e in historico):
            raise ValueError("Histórico inválido")
        if any(grafo.trechos[a].no_destino_id != grafo.trechos[b].no_origem_id for a,b in zip(historico,historico[1:])):
            raise ValueError("Histórico descontínuo")
        if grafo.trechos[historico[-1]].no_destino_id != origem: raise ValueError("Histórico não termina na origem")
    regras=RegrasConversao(grafo.restricoes,veiculo)
    inicial=Estado(origem,historico[-1] if historico else None,regras.contexto(historico))
    vmax=max((velocidade(e,config) or 0 for e in grafo.trechos.values()),default=0)
    destino=grafo.nos[next(iter(destinos))] if algoritmo=="A*" else None
    def h(no):
        return haversine(grafo.nos[no],destino)/(vmax/3.6) if destino is not None and vmax>0 else 0.
    seq=count()
    heap=[(h(origem),next(seq),0.,inicial)]
    melhor={inicial:0.}
    anterior={}
    cache={}
    expandiu=0
    while heap:
        _,_,g,estado=heappop(heap)
        if g!=melhor.get(estado): continue
        expandiu+=1
        if estado.no_id in destinos:
            caminho=[]
            custos=[]
            atual=estado
            while atual!=inicial:
                pai,e,c=anterior[atual]
                caminho.append(e)
                custos.append(c)
                atual=pai
            return Caminho(estado.no_id,tuple(reversed(caminho)),tuple(reversed(custos)),g,expandiu)
        for e in grafo.saidas.get(estado.no_id,()):
            if not regras.permite(estado,e.id): continue
            if e.id not in cache:
                cache[e.id]=custo_aresta(grafo,e,veiculo,ctx,config,passada)
            c=cache[e.id]
            if not c.permitido: continue
            novo=regras.transicao(estado,e.no_destino_id,e.id)
            ng=g+c.custo_s
            if ng<melhor.get(novo,inf):
                melhor[novo]=ng
                anterior[novo]=(estado,e.id,c)
                heappush(heap,(ng+h(novo.no_id),next(seq),ng,novo))
    return None
