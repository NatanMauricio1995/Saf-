from app.core.search import buscar
from app.config import MotorConfig

def dijkstra(grafo,origem,destinos,veiculo,clima,passada=1,config=None,historico=()):
    return buscar(grafo,origem,set(destinos),veiculo,clima,config or MotorConfig(),passada,"Dijkstra",historico)
