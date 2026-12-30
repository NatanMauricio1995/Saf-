"""Interpretação conservadora de tags OSM e topologia dirigida."""
from collections import defaultdict,Counter
from math import isfinite,inf,hypot
import re
from shapely.geometry import LineString,Point
from shapely.prepared import prep
from etl.common import boundary,TO_M,transform
from app.models.schemas import NoViario
from app.core.geometry import haversine
from app.core.turn_restrictions import compilar_restricao
from app.services.vehicle_profiles import Uso

ROADS={"motorway","trunk","primary","secondary","tertiary","unclassified","residential","living_street","service","track","road",
       "motorway_link","trunk_link","primary_link","secondary_link","tertiary_link"}
ALLOW={"yes","designated","permissive","official"}
DENY={"no","private","destination","customers","delivery","agricultural","forestry","permit","use_sidepath","discouraged"}
PAVED={"asphalt","concrete","concrete:plates","paved","concrete:lanes"}
COBBLE={"sett","cobblestone","unhewn_cobblestone","paving_stones","stone"}
UNPAVED={"unpaved","gravel","fine_gravel","compacted","dirt","earth","ground","grass","sand","mud","pebblestone","grass_paver"}

def limit(v,kind):
    """Returns (value, invalid). Explicit none/default remains unknown, not unrestricted."""
    if v is None or str(v).strip().lower() in {"none","default","unsigned","unlimited"}:return None,False
    v=str(v).strip().lower().replace(",",".")
    if kind in {"altura","largura","comprimento"}:
        imperial=re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:ft|')\s*(?:(\d+(?:\.\d+)?)\s*(?:in|\")?)?",v)
        if imperial:
            n=float(imperial[1])*.3048+float(imperial[2] or 0)*.0254
            return (n,False) if n>0 else (None,True)
    m=re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z/ ]*)",v)
    if not m:return None,True
    n=float(m[1]);u=m[2].strip()
    units=({"":1,"m":1,"cm":.01,"mm":.001,"ft":.3048} if kind in {"altura","largura","comprimento"}
          else {"":1,"t":1,"tonnes":1,"kg":.001,"lbs":.00045359237,"lb":.00045359237} if kind=="peso"
          else {"":1,"km/h":1,"kph":1,"mph":1.609344})
    if u not in units or n<=0 or not isfinite(n):return None,True
    return n*units[u],False

def direction(t):
    raw=t.get("oneway")
    if raw in ("yes","1","true"):return ("forward",)
    if raw=="-1":return ("backward",)
    if raw in ("no","0","false"):return ("forward","backward")
    if raw is not None:return () # reversible/alternating/unrecognized not inferred
    if t.get("junction") in {"roundabout","circular"} or t.get("highway")=="motorway":return ("forward",)
    return ("forward","backward")

def modes(t,d):
    res=set()
    for u in Uso:
        ks=["access","vehicle","motor_vehicle"]
        if u==Uso.ONIBUS:ks.append("psv")
        ks.append(u.value)
        v="yes"
        for k in ks:
            for k2 in (k,k+":"+d):
                if k2 in t:v=t[k2]
        # A conditional/reversible restriction is not understood in this phase.
        if any(k.startswith(tuple(ks)) and ":conditional" in k for k in t):continue
        if v in ALLOW:res.add(u)
    return res

def node_modes(t,d):
    if not t:return set(Uso)
    if t.get("highway")=="ford" or t.get("ford")=="yes":return set()
    b=t.get("barrier")
    # A gate or physical obstruction is not assumed open even if an access tag says yes.
    if b and b not in {"cattle_grid","toll_booth","border_control"}:return set()
    return modes(t,d)

def restrictions(t,d):
    result={};errors=[]
    for k,field,kind in (("maxheight","altura_max_m","altura"),("maxwidth","largura_max_m","largura"),
        ("maxweight","peso_max_t","peso"),("maxlength","comprimento_max_m","comprimento")):
        vs=[]
        for key in (k,k+":"+d,k+":physical",k+":physical:"+d):
            val,bad=limit(t.get(key),kind)
            if bad:errors.append(key)
            if val is not None:vs.append(val)
        result[field]=min(vs) if vs else None
    v,bad=limit(t.get("maxspeed:"+d,t.get("maxspeed")),"velocidade")
    # Non-numeric speed (urban/default etc.) means unknown estimator; conditional maxspeed
    # is ignored for ETA only, never asserted as legal. Other conditional physical limits block.
    result["velocidade_max_kmh"]=v
    for k in t:
        if k.startswith(("maxheight","maxwidth","maxweight","maxlength","maxaxleload","maxweightrating")) and ":conditional" in k:errors.append(k)
        # axle limits cannot be evaluated with current profiles.
        if k.startswith(("maxaxleload","maxweightrating")):errors.append(k)
        if k.startswith(("maxheight:","maxwidth:","maxweight:","maxlength:")) and k not in {
            base+suffix for base in ("maxheight","maxwidth","maxweight","maxlength") for suffix in (":forward",":backward",":physical",":physical:forward",":physical:backward")
        }: errors.append(k)
    return result,errors

def pavement(t):
    s=t.get("surface")
    if s in PAVED:return "asfalto"
    if s in COBBLE:return "paralelepipedo"
    if s in UNPAVED:return "sem_asfalto"
    return "desconhecido"

def radius(a,b,c):
    x,y=a[0]-b[0],a[1]-b[1];u,v=c[0]-b[0],c[1]-b[1]
    ab=hypot(x,y);bc=hypot(u,v);ac=hypot(a[0]-c[0],a[1]-c[1]);cross=abs(x*v-y*u)
    if min(ab,bc,ac)<.05:return None
    if cross<ab*bc*1e-6:return "reto" if x*u+y*v<0 else None
    return ab*bc*ac/(2*cross)

def build_topology(raw,limite):
    polygon=boundary(limite); prepared=prep(polygon)
    records={}; edges=[]; nodes={}; stats=Counter()
    for wid,w in raw["ways"].items():
        t=w["tags"]; hw=t.get("highway")
        if hw not in ROADS:stats["vias_nao_motoraveis_ou_nao_modeladas"]+=1;continue
        if t.get("service") in {"driveway","parking_aisle"} or t.get("area")=="yes" or t.get("highway") in ("construction","proposed"):
            stats["vias_privadas_ou_areas_excluidas"]+=1;continue
        directions=direction(t)
        if not directions:stats["sentido_indefinido_excluido"]+=1;continue
        ids=w["nodes"]; coords=[raw["nodes"][n] for n in ids]; xy=[TO_M(*p) for p in coords]
        rad=[None]+[radius(xy[i-1],xy[i],xy[i+1]) for i in range(1,len(xy)-1)]+[None]
        records[wid]={"nodes":ids,"coords":coords,"tags":{k:t[k] for k in ("bridge","tunnel","layer") if k in t}}
        for i,(a,b) in enumerate(zip(ids,ids[1:])):
            ll1,ll2=coords[i:i+2]
            if a==b or ll1==ll2:stats["segmentos_degenerados"]+=1;continue
            if not prepared.covers(LineString([ll1,ll2])):
                stats["segmentos_fora_ou_cruzando_limite"]+=1;continue
            for d in directions:
                src,dst=(a,b) if d=="forward" else (b,a)
                uses=modes(t,d)
                for n in (src,dst):uses &= node_modes(raw["node_tags"].get(n,{}),d)
                bounds,bad=restrictions(t,d)
                for n in (src,dst):
                    point_limits,errors=restrictions(raw["node_tags"].get(n,{}),d)
                    for k,v in point_limits.items():
                        if v is not None and k!="velocidade_max_kmh":
                            bounds[k]=min(bounds[k],v) if bounds[k] is not None else v
                    bad.extend(errors)
                if any(k.startswith("oneway:") for k in t):bad.append("oneway_especifico")
                if t.get("ford")=="yes":bad.append("vau")
                if bad:stats["arestas_quarentena_tag"]+=1
                av=["relevo_estimado_nao_validado","curvatura_amostral_nao_valida_giro"]
                if bad:av.append("restricao_osm_nao_resolvida")
                # Only actual known numeric curvature or two known aligned triples qualifies.
                r_candidates=[v for v in rad[i:i+2] if isinstance(v,(int,float))]
                r=min(r_candidates) if r_candidates else ("reto" if "reto" in rad[i:i+2] else None)
                length=haversine(NoViario(a,ll1[1],ll1[0]),NoViario(b,ll2[1],ll2[0]))
                # Conservative rounding: no edge shorter than heuristic geodesic.
                nodes[a]={"id":a,"longitude":ll1[0],"latitude":ll1[1]};nodes[b]={"id":b,"longitude":ll2[0],"latitude":ll2[1]}
                edges.append({"id":f"{wid}:{i}:{d[0]}","no_origem_id":src,"no_destino_id":dst,
                    "comprimento_m":length,"inclinacao_subida_pct":None,"inclinacao_descida_pct":None,
                    "regiao":"grade:pendente","nome_via":t.get("name",""),"tipo_via":hw,
                    "pavimento":pavement(t),"raio_curvatura_min_m":r,"osm_way_id":wid,"segmento_i":i,
                    "direcao":d,"acesso_permitido":bool(uses) and not bad,"usos_permitidos":sorted(u.value for u in uses),
                    "avisos_etl":av,**bounds})
    # Eliminate unused geometries to keep intermediate compact.
    used={e["osm_way_id"] for e in edges}
    return {"nodes":nodes,"edges":edges,"ways":{k:v for k,v in records.items() if k in used},
            "relations":raw["relations"],"stats":dict(stats),"meta":raw["meta"]}

def resolve_turns(top):
    byway=defaultdict(list);byfrom=defaultdict(lambda:defaultdict(list))
    for e in top["edges"]:
        w=e["osm_way_id"];byway[w].append(e);byfrom[w][e["no_origem_id"]].append(e)
    turns=[];audit=Counter(); quarantine=set()
    for rel in top["relations"]:
        m=rel["members"]; tags=rel["tags"]; rid=rel["id"]
        fs=[x["ref"] for x in m if x["role"]=="from" and x["type"]=="w"]
        ts=[x["ref"] for x in m if x["role"]=="to" and x["type"]=="w"]
        vias=[x for x in m if x["role"]=="via"]
        if not any(w in byway for w in fs+ts+[v["ref"] for v in vias if v["type"]=="w"]):
            audit["fora_grafo"]+=1;continue
        seqs=set()
        def fail():
            audit["relacoes_quarentena"]+=1
            # For unresolved restrictions touching retained graph, block all retained
            # from-way edges at the via node if identifiable, otherwise source way.
            affected=[e for w in fs for e in byway.get(w,())]
            if len(vias)==1 and vias[0]["type"]=="n":
                sub=[e for e in affected if e["no_destino_id"]==vias[0]["ref"]]
                if sub:affected=sub
            # An incomplete relation can have only the to or via in the recorte.
            if not affected:affected=[e for w in ts+[v["ref"] for v in vias if v["type"]=="w"] for e in byway.get(w,())]
            quarantine.update(e["id"] for e in affected)
        if not fs or not ts or not vias:fail();continue
        try:
            if len(vias)==1 and vias[0]["type"]=="n":
                via=vias[0]["ref"]
                if via not in top["nodes"]:audit["via_fora_grafo"]+=1;continue
                for f in fs:
                    for a in byway.get(f,()):
                        if a["no_destino_id"]!=via:continue
                        for t in ts:
                            for b in byfrom[t].get(via,()):
                                if f==t:
                                    prefixes=[v for k,v in tags.items() if k.startswith("restriction")]
                                    uturn=any(v.endswith("u_turn") for v in prefixes)
                                    straight=any(v.endswith("straight_on") for v in prefixes)
                                    if uturn and straight:raise ValueError("conflito")
                                    if uturn and b["no_destino_id"]!=a["no_origem_id"]:continue
                                    if straight and b["no_destino_id"]==a["no_origem_id"]:continue
                                    if not uturn and not straight:raise ValueError("mesma via ambígua")
                                seqs.add((a["id"],b["id"]))
            elif all(v["type"]=="w" for v in vias) and len(fs)==1 and len(ts)==1:
                viaids=[v["ref"] for v in vias]
                def walk(wi,node,path,seen):
                    if len(path)>500 or len(seqs)>16:raise ValueError("via-way ambígua")
                    if wi==len(viaids):
                        for b in byfrom[ts[0]].get(node,()):seqs.add(tuple(path+[b["id"]]))
                        return
                    w=viaids[wi]
                    for e in byfrom[w].get(node,()):
                        if e["id"] in seen or (path and e["id"]==path[-1]):continue
                        nxt=e["no_destino_id"];p=path+[e["id"]];s=seen|{e["id"]}
                        # Continue along member or exit to the next member.
                        walk(wi+1,nxt,p,s)
                        # Exclude immediate reversal of the last traversed segment.
                        for v in byfrom[w].get(nxt,()):
                            if v["segmento_i"]==e["segmento_i"]:s=s|{v["id"]}
                        walk(wi,nxt,p,s)
                for a in byway.get(fs[0],()):
                    if byfrom[viaids[0]].get(a["no_destino_id"]):
                        walk(0,a["no_destino_id"],[a["id"]],{a["id"]})
                if len(seqs)!=1:raise ValueError("via-way sem sequência única")
            else:raise ValueError("via mista")
            if not seqs:raise ValueError("sem sequência")
            if len(seqs)>1 and any(v.startswith("only_") for k,v in tags.items() if k.startswith("restriction")):
                raise ValueError("only ambígua")
            pending=[]
            for i,seq in enumerate(sorted(seqs)):
                for r in compilar_restricao(f"osm:{rid}:{i}",seq,tags):
                    pending.append({"id":r.id,"sequencia":list(r.sequencia),"tipo":r.tipo.value,
                                    "usos":sorted(u.value for u in r.usos),"categorias":sorted(r.categorias)})
            turns.extend(pending);audit["relacoes_resolvidas"]+=1
        except (ValueError,RecursionError):fail()
    for e in top["edges"]:
        if e["id"] in quarantine:
            e["acesso_permitido"]=False
            e["avisos_etl"].append("conversao_osm_nao_resolvida")
    audit["arestas_quarentena_conversao"]=len(quarantine)
    return turns,dict(audit)
