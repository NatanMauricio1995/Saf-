"""Peso não negativo em segundos ponderados; ETA em segundos físicos estimados."""
from dataclasses import dataclass
from math import inf, isfinite
from app.config import MotorConfig
from app.models.schemas import TrechoViario,GrauRisco,Pavimento
from app.services.vehicle_profiles import Veiculo
from app.services.weather_service import ContextoClima,Nivel
from app.core.graph_loader import Grafo

@dataclass(frozen=True)
class Custo:
    custo_s: float
    eta_s: float
    bloqueio: str | None = None
    criticas: tuple[str,...] = ()
    zonas_ativas: tuple[str,...] = ()
    avisos: tuple[str,...] = ()
    penalidade_inclinacao: float = 0
    penalidade_pavimento: float = 0
    penalidade_climatica: float = 0

    @property
    def permitido(self): return isfinite(self.custo_s)

def velocidade(e:TrechoViario,config:MotorConfig) -> float | None:
    return e.velocidade_max_kmh if e.velocidade_max_kmh is not None else config.velocidade_estimada_kmh.get(e.tipo_via)

def eta(e:TrechoViario,config:MotorConfig,ctx:ContextoClima) -> float:
    v = velocidade(e,config)
    if v is None: return inf
    if ctx.condicao(e.regiao).nevoeiro is True:
        v *= config.fator_nevoeiro
    return e.comprimento_m/(v/3.6)

def penalidade_zona(nivel:Nivel,grau:GrauRisco) -> float:
    if nivel == Nivel.FIRME or grau == GrauRisco.BAIXO: return 0.
    if nivel == Nivel.FRACA:
        return 2. if grau >= GrauRisco.ALTO else 0.
    if nivel == Nivel.MEDIA:
        return inf if grau >= GrauRisco.ALTO else 2.
    return inf

def custo_aresta(grafo:Grafo,e:TrechoViario,veiculo:Veiculo,ctx:ContextoClima,
                 config:MotorConfig,passada:int=1) -> Custo:
    if passada not in (1,2): raise ValueError("Passada inválida")
    def bloqueia(motivo): return Custo(inf,inf,bloqueio=motivo)
    p = veiculo.perfil
    avisos = list(e.avisos_etl)
    if not e.acesso_permitido: return bloqueia("acesso")
    if e.usos_permitidos is not None and not veiculo.usos <= e.usos_permitidos:
        return bloqueia("acesso_uso")
    for nome,limite,real in (
        ("altura",e.altura_max_m,p.altura_m),("largura",e.largura_max_m,p.largura_m),
        ("peso",e.peso_max_t,p.peso_t),("comprimento",e.comprimento_max_m,p.comprimento_m)):
        if limite is not None and real > limite: return bloqueia(nome)
        if limite is None and veiculo.categoria >= 4: avisos.append("limite_desconhecido:"+nome)
    subida,descida = veiculo.limites_rampa
    if e.inclinacao_subida_pct is None or e.inclinacao_descida_pct is None:
        return bloqueia("inclinacao_desconhecida")
    if e.inclinacao_subida_pct>subida or e.inclinacao_descida_pct>descida:
        return bloqueia("inclinacao")
    if p.comprimento_m>=10:
        if e.raio_curvatura_min_m is None: return bloqueia("curvatura_desconhecida")
        if e.raio_curvatura_min_m<config.raio_minimo_m[veiculo.categoria]: return bloqueia("curvatura")
    r = max(e.inclinacao_subida_pct/subida,e.inclinacao_descida_pct/descida)
    pi = config.coef_inclinacao*r*r
    cond = ctx.condicao(e.regiao)
    pp = 0.
    if e.pavimento == Pavimento.SEM_ASFALTO:
        pp = p.penalidade_sem_asfalto
    elif e.pavimento == Pavimento.PARALELEPIPEDO and cond.nivel >= Nivel.FRACA:
        pp = p.penalidade_molhado
    elif e.pavimento == Pavimento.DESCONHECIDO:
        avisos.append("pavimento_desconhecido")
        # Não presumir asfalto para veículos que têm bloqueio rígido em via sem asfalto.
        if not isfinite(p.penalidade_sem_asfalto): return bloqueia("pavimento_desconhecido")
    if not isfinite(pp): return bloqueia("pavimento")
    pc = 0.
    criticas = []
    ativas = []
    for inter in e.intersecoes:
        zona = grafo.zonas[inter.zona_id]
        nivel = ctx.condicao(zona.regiao).nivel
        if nivel >= Nivel.FRACA and zona.grau >= GrauRisco.MEDIO:
            ativas.append(zona.id)
        peso = penalidade_zona(nivel,zona.grau)
        if not isfinite(peso):
            criticas.append(zona.id)
            if passada == 1: return bloqueia("risco_climatico")
            peso = config.penalidade_segunda_passada
        pc = max(pc,peso)
    tempo = eta(e,config,ctx)
    if not isfinite(tempo): return bloqueia("velocidade_desconhecida")
    if e.velocidade_max_kmh is None: avisos.append("velocidade_estimada_nao_legal")
    if cond.nevoeiro is True: avisos.append("nevoeiro")
    if cond.nevoeiro is None or cond.nevoeiro_desatualizado: avisos.append("nevoeiro_sem_atualizacao")
    if cond.contingencia or any(ctx.condicao(grafo.zonas[i.zona_id].regiao).contingencia for i in e.intersecoes):
        avisos.append("clima_contingencia")
    return Custo(tempo*(1+pi+pp+pc),tempo,None,tuple(sorted(set(criticas))),
                 tuple(sorted(set(ativas))),tuple(avisos),pi,pp,pc)
