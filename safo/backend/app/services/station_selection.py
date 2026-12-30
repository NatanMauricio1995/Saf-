"""Auxiliar geométrico TESTE para futura associação estável célula-estação."""
from dataclasses import dataclass
from app.models.schemas import NoViario
from app.core.geometry import haversine

@dataclass(frozen=True)
class Estacao:
    id: str
    posicao: NoViario
    disponivel: bool = True

def estacao_mais_proxima(zona: NoViario,estacoes: tuple[Estacao,...],raio_max_m: float|None=None) -> Estacao|None:
    """Não busca endpoint. O raio, se necessário, deve ser validado na etapa de dados.
    Disponível significa cadastrada/validada, não que uma nova leitura chegou.
    A indisponibilidade momentânea da fonte não deve provocar troca de estação ou redução de alerta.
    """
    if raio_max_m is not None and raio_max_m<=0: raise ValueError("Raio inválido")
    candidatos=[(haversine(zona,e.posicao),e.id,e) for e in estacoes if e.disponivel]
    if not candidatos: return None
    dist,_,estacao=min(candidatos,key=lambda x:(x[0],x[1]))
    return estacao if raio_max_m is None or dist<=raio_max_m else None
