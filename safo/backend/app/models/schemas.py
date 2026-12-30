"""Modelo de domínio da Etapa 1. Sem persistência ou interface HTTP."""
from dataclasses import dataclass, field
from enum import StrEnum, IntEnum
from math import isfinite, inf
from app.services.vehicle_profiles import Uso, PERFIS

class GrauRisco(IntEnum):
    BAIXO = 0
    MEDIO = 1
    ALTO = 2
    MUITO_ALTO = 3

class Pavimento(StrEnum):
    ASFALTO = "asfalto"
    PARALELEPIPEDO = "paralelepipedo"
    SEM_ASFALTO = "sem_asfalto"
    DESCONHECIDO = "desconhecido"

class TipoPonto(StrEnum):
    ILHA = "ilha_seguranca"
    APOIO = "ponto_apoio"
    SAUDE = "saude"
    ESCOLA = "escola"

@dataclass(frozen=True)
class NoViario:
    id: str
    latitude: float
    longitude: float
    elevacao_m: float | None = None
    def __post_init__(self):
        if not -90 <= self.latitude <= 90 or not -180 <= self.longitude <= 180:
            raise ValueError("Geometria inválida (nó)")
        if self.elevacao_m is not None and not isfinite(self.elevacao_m):
            raise ValueError("Elevação inválida")

@dataclass(frozen=True)
class ZonaRisco:
    id: str
    grau: GrauRisco
    regiao: str
    tipo: str = "TESTE"
    fonte: str = "TESTE"

@dataclass(frozen=True)
class IntersecaoRisco:
    zona_id: str
    percentual_intersecao: float
    def __post_init__(self):
        if not 0 < self.percentual_intersecao <= 100:
            raise ValueError("Interseção inválida")

@dataclass(frozen=True)
class TrechoViario:
    id: str
    no_origem_id: str
    no_destino_id: str
    comprimento_m: float
    inclinacao_subida_pct: float | None
    inclinacao_descida_pct: float | None
    regiao: str = "TESTE"
    nome_via: str = "TESTE"
    tipo_via: str = "residential"
    pavimento: Pavimento = Pavimento.ASFALTO
    velocidade_max_kmh: float | None = None
    # inf representa trecho reto comprovado; None = geometria desconhecida.
    raio_curvatura_min_m: float | None = None
    altura_max_m: float | None = None
    largura_max_m: float | None = None
    peso_max_t: float | None = None
    comprimento_max_m: float | None = None
    intersecoes: tuple[IntersecaoRisco,...] = ()
    acesso_permitido: bool = True
    perfil_altitude_m: tuple[float,...] = ()
    fonte_relevo: str = "TESTE"
    osm_way_id: str | None = None
    usos_permitidos: frozenset[Uso] | None = None
    avisos_etl: tuple[str,...] = ()
    def __post_init__(self):
        if self.usos_permitidos is not None and not self.usos_permitidos <= frozenset(Uso):
            raise ValueError("Uso da via inválido")
        if not isfinite(self.comprimento_m) or self.comprimento_m <= 0:
            raise ValueError("Comprimento inválido")
        for v in (self.inclinacao_subida_pct,self.inclinacao_descida_pct):
            if v is not None and (not isfinite(v) or v < 0):
                raise ValueError("Inclinação inválida")
        for v in (self.velocidade_max_kmh,self.altura_max_m,self.largura_max_m,
                  self.peso_max_t,self.comprimento_max_m):
            if v is not None and (not isfinite(v) or v <= 0):
                raise ValueError("Restrição/velocidade inválida")
        r = self.raio_curvatura_min_m
        if r is not None and not (r > 0 and (isfinite(r) or r == inf)):
            raise ValueError("Raio inválido")
        if any(not isfinite(v) for v in self.perfil_altitude_m):
            raise ValueError("Perfil altimétrico inválido")

class TipoRestricao(StrEnum):
    PROIBIDA = "proibida"
    OBRIGATORIA = "obrigatoria"

@dataclass(frozen=True)
class RestricaoConversao:
    id: str
    # from, zero ou mais arestas via, to. Já transformadas pelo futuro ETL.
    sequencia: tuple[str,...]
    tipo: TipoRestricao
    usos: frozenset[Uso] = field(default_factory=lambda:frozenset(Uso))
    categorias: frozenset[int] = field(init=False)
    def __post_init__(self):
        if len(self.sequencia) < 2:
            raise ValueError("Restrição precisa de ao menos entrada e saída")
        if not self.usos <= frozenset(Uso):
            raise ValueError("Uso inválido")
        object.__setattr__(self,"categorias",frozenset(i for i,p in PERFIS.items() if p.usos & self.usos))

@dataclass(frozen=True)
class PontoSeguro:
    id: str
    nome: str
    tipo: TipoPonto
    no_viario_proximo_id: str
    status_confirmado: bool = False
    zona_ids: tuple[str,...] = ()
    fonte: str = "TESTE"

    @property
    def elegivel_abertura(self) -> bool:
        return self.tipo == TipoPonto.ILHA or self.status_confirmado
