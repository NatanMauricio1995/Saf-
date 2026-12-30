"""Classificação e contingência offline (sem API, endpoint ou dado real)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum, IntEnum
from math import isfinite
from types import MappingProxyType
from typing import Mapping
from app.config import MotorConfig

class Nivel(IntEnum):
    FIRME = 0
    FRACA = 1
    MEDIA = 2
    FORTE = 3

class Fonte(StrEnum):
    CEMADEN = "CEMADEN"
    OPEN_METEO = "Open-Meteo"

class Modo(StrEnum):
    AUTOMATICO = "automatico"
    SIMPLES = "rota_simples"
    SIMULACAO = "simulacao"

def _numero(v):
    if v is None or isinstance(v, bool) or not isfinite(v) or v < 0:
        raise ValueError("Leitura numérica inválida")

def _faixa(v: float, limites: tuple[float, float, float]) -> Nivel:
    _numero(v)
    return Nivel(sum(v >= limite for limite in limites))

def nivel_observado(chuva_1h_mm: float, chuva_24h_mm: float, chuva_96h_mm: float) -> Nivel:
    return max(_faixa(chuva_1h_mm,(2.5,10,25)),_faixa(chuva_24h_mm,(30,60,100)),
               _faixa(chuva_96h_mm,(80,120,180)))

def nivel_previsao(previsao_3h_mm: float) -> Nivel:
    return _faixa(previsao_3h_mm,(5,15,30))

def nivel_pluviometrico(chuva_1h_mm: float, chuva_24h_mm: float, chuva_96h_mm: float,
                         previsao_3h_mm: float) -> Nivel:
    return max(nivel_observado(chuva_1h_mm,chuva_24h_mm,chuva_96h_mm),nivel_previsao(previsao_3h_mm))

def detectar_nevoeiro(codigo_wmo: int | None, visibilidade_m: float | None) -> bool | None:
    if visibilidade_m is not None: _numero(visibilidade_m)
    if codigo_wmo in (45,48) or (visibilidade_m is not None and visibilidade_m < 500):
        return True
    # Não confundir falta de informação com ausência de nevoeiro.
    if codigo_wmo is None or visibilidade_m is None:
        return None
    return False

def _utc(data: datetime) -> datetime:
    if data.tzinfo is None or data.utcoffset() is None:
        raise ValueError("Data deve incluir fuso horário")
    return data.astimezone(timezone.utc)

@dataclass(frozen=True)
class Leitura:
    fonte: Fonte
    atualizado_em: datetime
    nivel: Nivel
    nevoeiro: bool | None = None

    def __post_init__(self):
        _utc(self.atualizado_em)
        if not isinstance(self.fonte,Fonte) or not isinstance(self.nivel,Nivel):
            raise ValueError("Fonte/nível inválido")
        if self.nevoeiro not in (None,True,False):
            raise ValueError("Nevoeiro inválido")

    @classmethod
    def cemaden(cls, data, chuva_1h_mm, chuva_24h_mm, chuva_96h_mm):
        return cls(Fonte.CEMADEN,data,nivel_observado(chuva_1h_mm,chuva_24h_mm,chuva_96h_mm))

    @classmethod
    def open_meteo(cls, data, previsao_3h_mm, codigo_wmo=None, visibilidade_m=None):
        return cls(Fonte.OPEN_METEO,data,nivel_previsao(previsao_3h_mm),detectar_nevoeiro(codigo_wmo,visibilidade_m))

@dataclass(frozen=True)
class Frescor:
    fonte: Fonte
    atualizado_em: datetime | None
    idade_min: float | None
    estado: str
    falhou: bool
    nivel_retido: Nivel
    nevoeiro_idade_min: float | None = None

@dataclass(frozen=True)
class Condicao:
    nivel: Nivel
    nevoeiro: bool | None
    frescor: tuple[Frescor,...] = ()
    nevoeiro_desatualizado: bool = False

    def __post_init__(self):
        if not isinstance(self.nivel,Nivel):
            raise ValueError("Nível inválido")

    @property
    def contingencia(self) -> bool:
        return any(f.falhou or f.estado in {"ausente","vencido"} for f in self.frescor)

    @classmethod
    def simulacao(cls, nivel: Nivel, nevoeiro: bool=False):
        return cls(nivel,nevoeiro)

class CacheClima:
    """Estado separado por região e fonte. Falha/expiração nunca apaga nível."""
    def __init__(self, config: MotorConfig | None=None):
        self.config = config or MotorConfig()
        self._leituras: dict[tuple[str,Fonte],Leitura] = {}
        self._falhas: set[tuple[str,Fonte]] = set()
        self._nevoeiro: dict[str,tuple[datetime,bool]] = {}

    def registrar(self, regiao: str, leitura: Leitura, agora: datetime) -> bool:
        agora = _utc(agora)
        data = _utc(leitura.atualizado_em)
        if data > agora:
            raise ValueError("Leitura futura")
        chave = (regiao,leitura.fonte)
        anterior = self._leituras.get(chave)
        # Respostas duplicadas/fora de ordem não recuperam a fonte nem baixam alerta.
        if anterior is not None and data <= _utc(anterior.atualizado_em):
            return False
        if (agora-data).total_seconds()/60 > self.config.cache_valido_min:
            # Leitura atrasada pode elevar alerta, nunca reduzir o nível retido.
            if anterior is not None and leitura.nivel < anterior.nivel:
                self._falhas.add(chave)
                return False
            self._falhas.add(chave)
        else:
            self._falhas.discard(chave)
        self._leituras[chave] = leitura
        if leitura.fonte == Fonte.OPEN_METEO and leitura.nevoeiro is not None:
            antigo = self._nevoeiro.get(regiao)
            vencido = (agora-data).total_seconds()/60 > self.config.cache_valido_min
            # Informação vencida nunca apaga nevoeiro conhecido.
            if not (vencido and antigo and antigo[1] and not leitura.nevoeiro):
                self._nevoeiro[regiao] = (data,leitura.nevoeiro)
        return True

    def atualizar_cemaden(self, regiao, data, agora, chuva_1h_mm, chuva_24h_mm, chuva_96h_mm):
        """Adaptador offline: dados incompletos/inválidos preservam a leitura anterior."""
        try:
            leitura = Leitura.cemaden(data,chuva_1h_mm,chuva_24h_mm,chuva_96h_mm)
            return self.registrar(regiao,leitura,agora)
        except (TypeError,ValueError):
            self.marcar_falha(regiao,Fonte.CEMADEN)
            return False

    def atualizar_open_meteo(self, regiao, data, agora, previsao_3h_mm, codigo_wmo=None, visibilidade_m=None):
        try:
            leitura = Leitura.open_meteo(data,previsao_3h_mm,codigo_wmo,visibilidade_m)
            return self.registrar(regiao,leitura,agora)
        except (TypeError,ValueError):
            self.marcar_falha(regiao,Fonte.OPEN_METEO)
            return False

    def marcar_falha(self, regiao: str, fonte: Fonte):
        self._falhas.add((regiao,fonte))

    def exportar_estado(self) -> dict:
        """Checkpoint JSON de clima ambiental (IDs opacos de células, sem GPS/endereço de usuário).
        Não grava em disco nem em log. Persistência confiável será responsabilidade do backend.
        """
        return {
            "versao": 1,
            "leituras": [{"regiao": r, "fonte": f.value,
                          "atualizado_em": _utc(l.atualizado_em).isoformat(),
                          "nivel": int(l.nivel), "nevoeiro": l.nevoeiro}
                         for (r,f),l in sorted(self._leituras.items())],
            "falhas": [{"regiao": r,"fonte": f.value} for r,f in sorted(self._falhas)],
            "nevoeiro": [{"regiao": r,"atualizado_em": t.isoformat(),"ativo": ativo}
                         for r,(t,ativo) in sorted(self._nevoeiro.items())],
        }

    @classmethod
    def restaurar_estado(cls, dados: dict, agora: datetime, config: MotorConfig | None=None):
        """Restaura checkpoint sem rejuvenecer as leituras; rejeita estado incompatível."""
        agora=_utc(agora)
        if dados.get("versao") != 1:
            raise ValueError("Versão de checkpoint inválida")
        cache=cls(config)
        def data(v):
            instante=_utc(datetime.fromisoformat(v))
            if instante>agora:
                raise ValueError("Checkpoint com leitura futura")
            return instante
        for item in dados["leituras"]:
            fonte=Fonte(item["fonte"])
            chave=(item["regiao"],fonte)
            if chave in cache._leituras:
                raise ValueError("Leitura duplicada no checkpoint")
            cache._leituras[chave]=Leitura(fonte,data(item["atualizado_em"]),Nivel(item["nivel"]),item["nevoeiro"])
        for item in dados["falhas"]:
            cache._falhas.add((item["regiao"],Fonte(item["fonte"])))
        for item in dados["nevoeiro"]:
            regiao=item["regiao"]
            if regiao in cache._nevoeiro or not isinstance(item["ativo"],bool):
                raise ValueError("Estado de nevoeiro inválido")
            instante=data(item["atualizado_em"])
            leitura=cache._leituras.get((regiao,Fonte.OPEN_METEO))
            if leitura is None or instante>_utc(leitura.atualizado_em):
                raise ValueError("Estado de nevoeiro incompatível")
            cache._nevoeiro[regiao]=(instante,item["ativo"])
        return cache

    def resolver(self, regiao: str, agora: datetime) -> Condicao:
        agora = _utc(agora)
        estados = []
        for fonte in Fonte:
            chave = (regiao,fonte)
            leitura = self._leituras.get(chave)
            falhou = chave in self._falhas
            idade = None if leitura is None else (agora-_utc(leitura.atualizado_em)).total_seconds()/60
            if idade is not None and idade < 0:
                raise ValueError("Relógio anterior à leitura")
            estado = ("ausente" if idade is None else "fresco" if idade <= self.config.cache_fresco_min
                      else "cache" if idade <= self.config.cache_valido_min else "vencido")
            nivel = leitura.nivel if leitura is not None else Nivel.FRACA
            # Não expira a evidência: inclui o nível antigo até nova leitura válida.
            if falhou or estado in {"ausente","vencido"}:
                nivel = max(nivel,Nivel.FRACA)
            nf = self._nevoeiro.get(regiao) if fonte == Fonte.OPEN_METEO else None
            idade_nevoeiro = (agora-nf[0]).total_seconds()/60 if nf else None
            estados.append(Frescor(fonte,leitura.atualizado_em if leitura else None,idade,estado,
                                   falhou,nivel,idade_nevoeiro))
        nevoeiro = self._nevoeiro.get(regiao)
        previsao = self._leituras.get((regiao,Fonte.OPEN_METEO))
        desatualizado = (nevoeiro is None or previsao is None or previsao.nevoeiro is None
                         or estados[1].falhou or estados[1].estado == "vencido"
                         or (agora-nevoeiro[0]).total_seconds()/60 > self.config.cache_valido_min)
        return Condicao(max(f.nivel_retido for f in estados),nevoeiro[1] if nevoeiro else None,
                        tuple(estados),desatualizado)

@dataclass(frozen=True)
class ContextoClima:
    """Snapshot imutável para uma consulta inteira e sua comparação."""
    modo: Modo
    por_regiao: Mapping[str,Condicao]
    padrao: Condicao | None = None

    def __post_init__(self):
        object.__setattr__(self,"por_regiao",MappingProxyType(dict(self.por_regiao)))
        if self.modo == Modo.SIMULACAO and self.padrao is None:
            raise ValueError("Simulação exige clima definido")
        if self.modo == Modo.AUTOMATICO and self.padrao is not None:
            raise ValueError("Automático não pode usar padrão de simulação")

    @classmethod
    def automatico(cls, cache: CacheClima, regioes: set[str], agora: datetime):
        return cls(Modo.AUTOMATICO,{r:cache.resolver(r,agora) for r in regioes})

    @classmethod
    def simulacao(cls,nivel:Nivel,nevoeiro=False):
        return cls(Modo.SIMULACAO,{},Condicao.simulacao(nivel,nevoeiro))

    @classmethod
    def simples(cls):
        return cls(Modo.SIMPLES,{},Condicao(Nivel.FIRME,False))

    def condicao(self, regiao: str) -> Condicao:
        if self.modo == Modo.SIMPLES:
            return Condicao(Nivel.FIRME,False)
        if regiao in self.por_regiao:
            return self.por_regiao[regiao]
        if self.padrao is not None:
            return self.padrao
        return Condicao(Nivel.FRACA,None,tuple(Frescor(f,None,None,"ausente",True,Nivel.FRACA)
                         for f in Fonte),True)
