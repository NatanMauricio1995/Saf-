"""Orquestra as duas passadas, avisos e comparação. Não persiste consultas."""
from dataclasses import dataclass,field
from app.config import MotorConfig
from app.core.astar import astar
from app.core.dijkstra import dijkstra
from app.core.cost_function import eta
from app.core.search import Caminho
from app.core.graph_loader import Grafo
from app.models.schemas import GrauRisco,PontoSeguro
from app.services.vehicle_profiles import Veiculo
from app.services.weather_service import ContextoClima,Nivel,Modo,Condicao

@dataclass(frozen=True)
class Comparacao:
    arestas_simples: tuple[str,...]
    distancia_simples_m: float
    eta_simples_mesmo_nevoeiro_s: float
    diferenca_eta_s: float
    diferenca_distancia_m: float
    zonas_evitadas: tuple[str,...]
    # Não confundir comparação com uma recomendação de navegar pela rota simples.
    apenas_comparacao: bool = True

@dataclass(frozen=True)
class RotaCalculada:
    algoritmo: str
    passada: int
    modo: Modo
    categoria: int
    carregado: bool
    destino_id: str
    arestas: tuple[str,...]
    custo_s: float
    eta_s: float
    distancia_m: float
    subida_max_pct: float
    descida_max_pct: float
    perfil_elevacao_m: tuple[float,...]
    trechos_criticos: tuple[str,...]
    zonas_ativas: tuple[str,...]
    avisos_por_trecho: dict[str,tuple[str,...]]
    clima_por_regiao: dict[str,Condicao]
    exige_ciencia: bool
    nao_saia_agora: bool
    oferecer_ponto_seguro: bool
    comparacao: Comparacao | None = None

@dataclass(frozen=True)
class Resultado:
    rota: RotaCalculada | None
    status: str
    oferecer_ponto_seguro: bool
    nao_saia_agora: bool
    clima_por_regiao: dict[str,Condicao] = field(default_factory=dict)

@dataclass(frozen=True)
class ResultadoPonto:
    rota: RotaCalculada | None
    ponto: PontoSeguro | None
    status: str
    telefones: tuple[tuple[str,str],...] = ()
    clima_por_regiao: dict[str,Condicao] = field(default_factory=dict)

def _regioes(grafo,arestas):
    return {r for e_id in arestas for e in (grafo.trechos[e_id],)
            for r in (e.regiao,*(grafo.zonas[z.zona_id].regiao for z in e.intersecoes))}

def _zonas_ativas(grafo,arestas,ctx):
    return {z.zona_id for e_id in arestas for z in grafo.trechos[e_id].intersecoes
            if grafo.zonas[z.zona_id].grau>=GrauRisco.MEDIO
            and ctx.condicao(grafo.zonas[z.zona_id].regiao).nivel>=Nivel.FRACA}

def _forte(grafo,origem,arestas,ctx):
    regioes=_regioes(grafo,arestas)
    regioes.update(e.regiao for e in grafo.saidas.get(origem,()))
    return any(ctx.condicao(r).nivel==Nivel.FORTE for r in regioes)

def _rota(grafo:Grafo,origem:str,caminho:Caminho,passada:int,algoritmo:str,veiculo:Veiculo,
          ctx:ContextoClima,config:MotorConfig,simples:Caminho|None=None):
    edges=[grafo.trechos[e] for e in caminho.arestas]
    tempo=sum(c.eta_s for c in caminho.custos)
    distancia=sum(e.comprimento_m for e in edges)
    criticas=tuple(e for e,c in zip(caminho.arestas,caminho.custos) if c.criticas)
    perfil=[]
    for e in edges:
        # Não inventa altitudes nem interpola lacunas nesta etapa.
        perfil.extend(e.perfil_altitude_m)
    forte=_forte(grafo,origem,caminho.arestas,ctx)
    avisos={e:c.avisos for e,c in zip(caminho.arestas,caminho.custos) if c.avisos}
    comp=None
    zonas=_zonas_ativas(grafo,caminho.arestas,ctx)
    if simples is not None:
        eta_simples=sum(eta(grafo.trechos[e],config,ctx) for e in simples.arestas)
        dist_simples=sum(grafo.trechos[e].comprimento_m for e in simples.arestas)
        comp=Comparacao(simples.arestas,dist_simples,eta_simples,tempo-eta_simples,
                        distancia-dist_simples,tuple(sorted(_zonas_ativas(grafo,simples.arestas,ctx)-zonas)))
    regioes=_regioes(grafo,caminho.arestas)|({e.regiao for e in grafo.saidas.get(origem,())} if not edges else set())
    return RotaCalculada(algoritmo,passada,ctx.modo,veiculo.categoria,veiculo.carregado,
        caminho.destino_id,caminho.arestas,caminho.custo_s,tempo,distancia,
        max((e.inclinacao_subida_pct for e in edges),default=0.),
        max((e.inclinacao_descida_pct for e in edges),default=0.),
        tuple(perfil) if all(e.perfil_altitude_m for e in edges) else (),
        criticas,tuple(sorted(zonas)),avisos,{r:ctx.condicao(r) for r in sorted(regioes)},
        bool(criticas),forte or bool(criticas),forte or bool(criticas),comp)

def calcular_rota(grafo,origem,destino,veiculo,clima,config=None,historico=()):
    config=config or MotorConfig()
    caminho=astar(grafo,origem,destino,veiculo,clima,1,config,historico)
    passada=1
    if caminho is None and clima.modo!=Modo.SIMPLES:
        passada=2
        caminho=astar(grafo,origem,destino,veiculo,clima,2,config,historico)
    if caminho is None:
        sensivel=clima.modo!=Modo.SIMPLES
        return Resultado(None,"sem_rota",sensivel,_forte(grafo,origem,(),clima),
                         {r:clima.condicao(r) for r in sorted(grafo.regioes)})
    simples=None if clima.modo==Modo.SIMPLES else astar(grafo,origem,destino,veiculo,ContextoClima.simples(),1,config,historico)
    rota=_rota(grafo,origem,caminho,passada,"A*",veiculo,clima,config,simples)
    return Resultado(rota,"trecho_critico" if rota.exige_ciencia else "ok",
                     rota.oferecer_ponto_seguro,rota.nao_saia_agora,rota.clima_por_regiao)

def _ponto_elegivel(grafo,ponto,ctx):
    if not ponto.elegivel_abertura: return False
    # Não recomendar ponto dentro de zona ativa de risco médio ou superior.
    return not any(grafo.zonas[z].grau>=GrauRisco.MEDIO
                   and ctx.condicao(grafo.zonas[z].regiao).nivel>=Nivel.FRACA for z in ponto.zona_ids)

def buscar_ponto_seguro(grafo,origem,veiculo,clima,config=None,historico=()):
    config=config or MotorConfig()
    if clima.modo==Modo.SIMPLES:
        raise ValueError("Busca de Ponto Seguro exige contexto sensível ao clima")
    if origem not in grafo.nos: raise ValueError("Origem inválida")
    pontos=[p for p in grafo.pontos.values() if _ponto_elegivel(grafo,p,clima)]
    destinos={p.no_viario_proximo_id for p in pontos}
    if destinos:
        for passada in (1,2):
            caminho=dijkstra(grafo,origem,destinos,veiculo,clima,passada,config,historico)
            if caminho is not None:
                # Primeiro destino pelo custo, preferindo ilha em empate no mesmo nó.
                candidatos=[p for p in pontos if p.no_viario_proximo_id==caminho.destino_id]
                ponto=min(candidatos,key=lambda p:(p.tipo.value!="ilha_seguranca",p.id))
                rota=_rota(grafo,origem,caminho,passada,"Dijkstra",veiculo,clima,config)
                return ResultadoPonto(rota,ponto,"trecho_critico" if rota.exige_ciencia else "ok",clima_por_regiao=rota.clima_por_regiao)
    return ResultadoPonto(None,None,"nenhum_ponto_alcancavel",(("Defesa Civil","199"),("Bombeiros","193")),
                          {r:clima.condicao(r) for r in sorted(grafo.regioes)})
