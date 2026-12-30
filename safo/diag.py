import gzip, json
from collections import Counter
d = json.load(gzip.open("etl/data/processed/grafo.json.gz", "rt", encoding="utf-8"))
ok = [e for e in d["edges"] if e["acesso_permitido"]]
com_estimativa = {"service","residential","tertiary","secondary","primary","trunk","motorway"}
vel = Counter(e["tipo_via"] for e in ok
              if e["velocidade_max_kmh"] is None and e["tipo_via"] not in com_estimativa)
rampa = [e for e in ok if e["inclinacao_subida_pct"] is None]
print("sem velocidade:", sum(vel.values()), dict(vel))
print("sem rampa:", len(rampa), "arestas em", len({e["osm_way_id"] for e in rampa}), "vias")