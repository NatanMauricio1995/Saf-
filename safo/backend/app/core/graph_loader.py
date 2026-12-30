"""Grafo direcionado em memória. Não carrega dados geográficos reais na Etapa 1."""
from collections import defaultdict
from app.models.schemas import NoViario,TrechoViario,ZonaRisco,RestricaoConversao,PontoSeguro
from app.core.geometry import haversine

def _index(itens):
    result = {}
    for item in itens:
        if item.id in result: raise ValueError("ID duplicado")
        result[item.id] = item
    return result

class Grafo:
    def __init__(self, nos: list[NoViario], trechos: list[TrechoViario],
                 zonas: list[ZonaRisco] | None=None, restricoes: list[RestricaoConversao] | None=None,
                 pontos: list[PontoSeguro] | None=None):
        self.nos = _index(nos)
        self.trechos = _index(trechos)
        self.zonas = _index(zonas or [])
        self.restricoes = tuple(_index(restricoes or []).values())
        self.pontos = _index(pontos or [])
        self.saidas = defaultdict(list)
        for e in trechos:
            if e.no_origem_id not in self.nos or e.no_destino_id not in self.nos:
                raise ValueError("Aresta com nó inexistente")
            # Garante admissibilidade da heurística Haversine / velocidade global.
            if e.comprimento_m < haversine(self.nos[e.no_origem_id],self.nos[e.no_destino_id]):
                raise ValueError("Comprimento menor que distância geodésica")
            if any(i.zona_id not in self.zonas for i in e.intersecoes):
                raise ValueError("Zona inexistente")
            self.saidas[e.no_origem_id].append(e)
        for r in self.restricoes:
            if any(e not in self.trechos for e in r.sequencia):
                raise ValueError("Restrição com aresta inexistente")
            for a,b in zip(r.sequencia,r.sequencia[1:]):
                if self.trechos[a].no_destino_id != self.trechos[b].no_origem_id:
                    raise ValueError("Restrição não contígua")
        for ponto in self.pontos.values():
            if ponto.no_viario_proximo_id not in self.nos or any(z not in self.zonas for z in ponto.zona_ids):
                raise ValueError("Ponto com referência inexistente")

    @property
    def regioes(self) -> set[str]:
        return {e.regiao for e in self.trechos.values()} | {z.regiao for z in self.zonas.values()}
