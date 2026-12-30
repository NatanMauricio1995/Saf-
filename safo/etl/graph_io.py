"""Serialização e contrato com o motor aprovado. Malhas reais ainda diagnósticas."""
import gzip,json,os
from pathlib import Path
from math import inf
from etl.common import ROOT  # configura acesso ao backend ao importar isoladamente
from app.models.schemas import NoViario,TrechoViario,RestricaoConversao,ZonaRisco,PontoSeguro,IntersecaoRisco,Pavimento,GrauRisco,TipoRestricao,TipoPonto
from app.services.vehicle_profiles import Uso
from app.core.graph_loader import Grafo

def hydrate(doc):
    if doc.get("schema_version")!=2:raise ValueError("Schema ETL incompatível")
    nodes=[NoViario(**n) for n in doc["nodes"]]
    edges=[]
    for e0 in doc["edges"]:
        e=dict(e0);e.pop("segmento_i",None);e.pop("direcao",None)
        e["pavimento"]=Pavimento(e["pavimento"])
        e["raio_curvatura_min_m"]=inf if e["raio_curvatura_min_m"]=="reto" else e["raio_curvatura_min_m"]
        e["intersecoes"]=tuple(IntersecaoRisco(**i) for i in e["intersecoes"])
        e["perfil_altitude_m"]=tuple(e.get("perfil_altitude_m",()))
        e["avisos_etl"]=tuple(e.get("avisos_etl",()))
        e["usos_permitidos"]=frozenset(Uso(u) for u in e["usos_permitidos"])
        edges.append(TrechoViario(**e))
    zones=[ZonaRisco(z["id"],GrauRisco(z["grau"]),z["regiao"],z["tipo"],z["fonte"]) for z in doc["zones"]]
    restrictions=[]
    for r in doc["restrictions"]:
        restriction=RestricaoConversao(r["id"],tuple(r["sequencia"]),TipoRestricao(r["tipo"]),frozenset(Uso(u) for u in r["usos"]))
        if frozenset(r["categorias"])!=restriction.categorias:raise ValueError("Categorias de restrição inconsistentes")
        restrictions.append(restriction)
    points=[PontoSeguro(p["id"],p["nome"],TipoPonto(p["tipo"]),p["no_viario_proximo_id"],p["status_confirmado"],tuple(p["zona_ids"]),p["fonte"]) for p in doc["points"]]
    return Grafo(nodes,edges,zones,restrictions,points)

def save(doc,path):
    # Hydrate validates topology/references; no NaN/Infinity written.
    graph=hydrate(doc)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("wb") as raw,gzip.GzipFile(fileobj=raw,mode="wb",mtime=0,filename="") as f:
        # Streaming JSON encoding reduces peak memory.
        enc=json.JSONEncoder(ensure_ascii=False,allow_nan=False,separators=(",",":"))
        for part in enc.iterencode(doc):f.write(part.encode("utf-8"))
    os.replace(tmp,path)
    return graph

def load(path,*,diagnostico=False):
    with gzip.open(path,"rt",encoding="utf-8") as f:doc=json.load(f)
    # Explicit fail closed: stage 2 never authorizes navigation with unvalidated
    # slopes, unknown DFC coverage or uncertain licensing.
    if not diagnostico:
        raise ValueError("Grafo não operacional; uso técnico somente")
    return hydrate(doc),doc["manifest"]
