"""Camadas oficiais opcionais. Sem dados confirmados, não gera área nem ponto fictício."""
from collections import Counter
from shapely.geometry import shape,Point,LineString
from shapely.strtree import STRtree
from etl.common import features,transform,TO_M
from app.models.schemas import GrauRisco,TipoPonto

GRAUS={"baixo":0,"medio":1,"médio":1,"alto":2,"muito_alto":3,"muito alto":3}
def region(lon,lat):
    x,y=TO_M(lon,lat)
    # Identificador técnico de célula de 2 km; não é resolução de previsão.
    return f"utm23s:{int(x//2000)}:{int(y//2000)}"

def _provenance(p,test_mode):
    required=("id","fonte","licenca_ref","data_importacao")
    if any(not isinstance(p.get(k),str) or not p[k].strip() for k in required):
        raise ValueError("Proveniência, licença, ID e data obrigatórios")
    if not test_mode and any("teste" in p[k].casefold() for k in required):
        raise ValueError("Dados TESTE não podem entrar na malha real")

def attach(top,risks=None,points=None,test_mode=False):
    stats=Counter();zones=[];geoms=[];ids=set()
    for e in top["edges"]:
        a=top["nodes"][e["no_origem_id"]];b=top["nodes"][e["no_destino_id"]]
        e["regiao"]=region((a["longitude"]+b["longitude"])/2,(a["latitude"]+b["latitude"])/2)
        e["intersecoes"]=[]
    if risks:
        for f in features(risks):
            p=f["properties"];_provenance(p,test_mode);g=shape(f["geometry"])
            if p["id"] in ids or g.geom_type not in ("Polygon","MultiPolygon") or g.is_empty or not g.is_valid:
                raise ValueError("Zona de risco inválida/duplicada")
            grau=GRAUS.get(str(p.get("grau_risco","")).casefold())
            if grau is None:raise ValueError("Grau oficial não reconhecido; mapear sem inferir")
            if not p.get("tipo_risco"):raise ValueError("Tipo de risco ausente")
            q=g.representative_point()
            zones.append({"id":p["id"],"grau":grau,"regiao":region(q.x,q.y),"tipo":p["tipo_risco"],
                          "fonte":p["fonte"],"licenca_ref":p["licenca_ref"],"data_importacao":p["data_importacao"]})
            ids.add(p["id"]);geoms.append(transform(TO_M,g))
    tree=STRtree(geoms) if geoms else None
    if tree is not None:
        for e in top["edges"]:
            a=top["nodes"][e["no_origem_id"]];b=top["nodes"][e["no_destino_id"]]
            line=transform(TO_M,LineString([(a["longitude"],a["latitude"]),(b["longitude"],b["latitude"])]))
            for idx in tree.query(line,predicate="intersects"):
                p=line.intersection(geoms[idx]).length/line.length*100
                if p>0:e["intersecoes"].append({"zona_id":zones[idx]["id"],"percentual_intersecao":min(100.,p)})
                else:stats["toques_pontuais_sem_comprimento"]+=1
            if e["intersecoes"]:stats["arestas_intersectadas"]+=1
    results=[]
    if points:
        # Candidatos só encostados a nós com aresta de entrada/saída utilizável.
        active={e["no_origem_id"] for e in top["edges"] if e["acesso_permitido"]}|{e["no_destino_id"] for e in top["edges"] if e["acesso_permitido"]}
        nids=sorted(active);pts=[Point(*TO_M(top["nodes"][n]["longitude"],top["nodes"][n]["latitude"])) for n in nids]
        ntree=STRtree(pts) if pts else None;seen=set()
        for f in features(points):
            p=f["properties"];_provenance(p,test_mode);g=shape(f["geometry"])
            if p["id"] in seen or g.geom_type!="Point" or g.is_empty:raise ValueError("Ponto inválido/duplicado")
            seen.add(p["id"])
            tipo=TipoPonto(p["tipo"])
            if not isinstance(p.get("status_confirmado"),bool):raise ValueError("Status confirmado deve ser booleano")
            if not p.get("nome"):raise ValueError("Ponto sem nome oficial")
            pos=transform(TO_M,g)
            if ntree is None:stats["pontos_sem_no"]+=1;continue
            idx=int(ntree.nearest(pos));dist=pos.distance(pts[idx])
            if dist>50:stats["pontos_sem_no_50m"]+=1;continue
            # Verificar posição e segmento de aproximação; não equivale a acesso físico certificado.
            connector=LineString([pos,pts[idx]]) if dist>0 else pos
            zone_indices=tree.query(connector,predicate="intersects") if tree is not None else []
            results.append({"id":p["id"],"nome":p["nome"],"tipo":tipo.value,"no_viario_proximo_id":nids[idx],
                           "status_confirmado":p["status_confirmado"],"zona_ids":sorted(zones[i]["id"] for i in zone_indices),
                           "fonte":p["fonte"],"distancia_snap_m":dist,"licenca_ref":p["licenca_ref"],"data_importacao":p["data_importacao"]})
    return zones,results,dict(stats)
