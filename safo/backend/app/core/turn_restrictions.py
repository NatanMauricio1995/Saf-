"""Restrições por modo e sequência de arestas; sem parsing de PBF nesta etapa."""
from dataclasses import dataclass
from app.models.schemas import RestricaoConversao,TipoRestricao
from app.services.vehicle_profiles import Uso,Veiculo

TODOS = frozenset(Uso)
MODOS = {u.value:frozenset({u}) for u in Uso}
MODOS.update({"psv":frozenset({Uso.ONIBUS}),"motor_vehicle":TODOS,"vehicle":TODOS,
              "motorcycle":frozenset({Uso.MOTO}),"bicycle":frozenset(),"foot":frozenset(),
              "emergency":frozenset(),"taxi":frozenset()})

def _modo(nome):
    if nome not in MODOS:
        # Falha explícita: o ETL futuro deve resolver modos não modelados.
        raise ValueError("Modo OSM não suportado nesta etapa")
    return MODOS[nome]

def _tipo(valor):
    if valor.startswith("no_"): return TipoRestricao.PROIBIDA
    if valor.startswith("only_"): return TipoRestricao.OBRIGATORIA
    raise ValueError("Restrição OSM não suportada")

def compilar_restricao(osm_id: str, sequencia: tuple[str,...], tags: dict[str,str]) -> list[RestricaoConversao]:
    """Converte tags de relação OSM já resolvida em arestas, não consulta OSM."""
    if any("conditional" in k for k in tags if k.startswith("restriction")):
        raise ValueError("Restrição condicional exige resolução temporal futura")
    excecoes = frozenset().union(*(_modo(x.strip()) for x in tags.get("except","").split(";") if x.strip()))
    especificas = []
    sobrepostas = frozenset()
    for k,v in tags.items():
        if k.startswith("restriction:"):
            usos = _modo(k.split(":",1)[1])
            sobrepostas |= usos
            if usos & excecoes:
                raise ValueError("Restrição específica contradiz exceção")
            especificas.append((k,v,usos))
    out = []
    if "restriction" in tags:
        tipo_tag = tags.get("type","restriction")
        base = _modo(tipo_tag.split(":",1)[1]) if tipo_tag.startswith("restriction:") else TODOS
        usos = base-excecoes-sobrepostas
        if usos: out.append(RestricaoConversao(osm_id+":geral",sequencia,_tipo(tags["restriction"]),usos))
    for k,v,usos in especificas:
        if usos: out.append(RestricaoConversao(osm_id+":"+k,sequencia,_tipo(v),usos))
    return out

@dataclass(frozen=True)
class Estado:
    no_id: str
    aresta_chegada: str | None
    # Maior sufixo que também é prefixo de restrição aplicável.
    contexto: tuple[str,...] = ()

class RegrasConversao:
    def __init__(self,restricoes: tuple[RestricaoConversao,...],veiculo: Veiculo):
        self.prefixos = {()}
        # Para categoria mista, avalia separadamente cada uso possível; união dos
        # bloqueios, não união das permissões de ônibus/caminhão.
        self._por_uso = []
        for uso in sorted(veiculo.usos):
            regras = [r for r in restricoes if uso in r.usos]
            proibidas = {r.sequencia for r in regras if r.tipo == TipoRestricao.PROIBIDA}
            obrigatorias = {}
            for r in regras:
                for i in range(1,len(r.sequencia)):
                    self.prefixos.add(r.sequencia[:i])
                    if r.tipo == TipoRestricao.OBRIGATORIA:
                        prefixo,prox = r.sequencia[:i],r.sequencia[i]
                        if prefixo not in obrigatorias:
                            obrigatorias[prefixo] = {prox}
                        else:
                            # Obrigações contraditórias são bloqueadas, não liberadas.
                            obrigatorias[prefixo].intersection_update({prox})
            self._por_uso.append((proibidas,obrigatorias))
        self._max = max(map(len,self.prefixos))

    def contexto(self,historico: tuple[str,...]) -> tuple[str,...]:
        for n in range(min(len(historico),self._max),0,-1):
            if historico[-n:] in self.prefixos: return historico[-n:]
        return ()

    def permite(self,estado: Estado,saida_id: str) -> bool:
        historico = estado.contexto
        candidato = historico+(saida_id,)
        for proibidas,obrigatorias in self._por_uso:
            if any(len(candidato)>=len(s) and candidato[-len(s):]==s for s in proibidas):
                return False
            for prefixo,permitidas in obrigatorias.items():
                if len(historico)>=len(prefixo) and historico[-len(prefixo):]==prefixo and saida_id not in permitidas:
                    return False
        return True

    def transicao(self,estado: Estado,destino: str,saida_id: str) -> Estado:
        return Estado(destino,saida_id,self.contexto(estado.contexto+(saida_id,)))
