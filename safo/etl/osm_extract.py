"""Recorte OSM sem copiar metadados pessoais. Preserva IDs topológicos e relações."""
import argparse,time
import osmium
from etl.common import boundary,transform,TO_M,FROM_M,inside_extent,write_json,sha256

def extrair(osm_path,limite,saida,buffer_m=500):
    b=transform(FROM_M,transform(TO_M,boundary(limite)).buffer(buffer_m)).bounds
    ways={}; nodes={}; node_tags={}; relations=[]
    # Com cache de localização gerenciado pelo libosmium; filtro C++ evita
    # transferir cada nó do Sudeste para Python.
    fp=osmium.FileProcessor(str(osm_path)).with_locations("flex_mem")
    fp=fp.with_filter(osmium.filter.KeyFilter("highway","barrier","type","access","motor_vehicle","vehicle","maxheight","maxwidth","maxweight","maxlength","maxaxleload","ford"))
    missing=0; start=time.monotonic()
    for obj in fp:
        if obj.is_node():
            if obj.location.valid() and inside_extent(obj.lon,obj.lat,b):
                tags=dict(obj.tags)
                if any(k in tags for k in ("barrier","access","motor_vehicle","vehicle","maxheight","maxwidth","maxweight","maxlength","maxaxleload","ford")) or tags.get("highway")=="ford":
                    node_tags[str(obj.id)]=tags
        elif obj.is_way():
            if "highway" not in obj.tags:continue
            refs=[]; locs=[]; in_box=False; invalid=False
            for n in obj.nodes:
                if not n.location.valid():
                    invalid=True;continue
                xy=(n.lon,n.lat); refs.append(str(n.ref));locs.append(xy)
                if inside_extent(*xy,b):in_box=True
            if not in_box:continue
            if invalid:
                missing+=1;continue
            if len(refs)<2:continue
            wid=str(obj.id)
            ways[wid]={"nodes":refs,"tags":dict(obj.tags)}
            nodes.update(zip(refs,locs))
        elif obj.is_relation():
            tags=dict(obj.tags)
            if not (tags.get("type","").startswith("restriction") or "restriction" in tags):continue
            members=[{"type":m.type,"ref":str(m.ref),"role":m.role} for m in obj.members]
            if any(m["type"]=="w" and m["ref"] in ways for m in members):
                relations.append({"id":str(obj.id),"tags":tags,"members":members})
    if not ways:raise ValueError("Nenhuma via no recorte; verificar fonte/limite")
    reader=osmium.io.Reader(str(osm_path))
    try:stamp=reader.header().get("osmosis_replication_timestamp")
    finally:reader.close()
    doc={"nodes":nodes,"node_tags":{k:v for k,v in node_tags.items() if k in nodes},"ways":ways,"relations":relations,
         "meta":{"osm_sha256":sha256(osm_path),"limite_sha256":sha256(limite),"timestamp_osm":stamp or None,
                 "buffer_m":buffer_m,"vias_incompletas_descartadas":missing}}
    write_json(saida,doc)
    print(f"Recorte: {len(ways)} vias, {len(nodes)} nós, {len(relations)} relações; {time.monotonic()-start:.1f} s",flush=True)
    return doc

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--osm",required=True);p.add_argument("--limite",required=True);p.add_argument("--saida",required=True)
    a=p.parse_args();extrair(a.osm,a.limite,a.saida)
