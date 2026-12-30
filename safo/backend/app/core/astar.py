from app.core.search import buscar
from app.config import MotorConfig

def astar(grafo,origem,destino,veiculo,clima,passada=1,config=None,historico=()):
    return buscar(grafo,origem,{destino},veiculo,clima,config or MotorConfig(),passada,"A*",historico)
