"""Etapa 2: orquestrador reproduzível. Sem servidor, sem logs de usuários."""
import argparse,json,time
from collections import Counter,defaultdict,deque
from pathlib import Path
from etl.common import RAW,OUT,read_json,write_json,sha256,features
from etl.osm_extract import extrair
from etl.osm_graph import build_topology,resolve_turns
from etl.elevation import DEM,enrich
from etl.risk_points import attach
from etl.addresses import indexar_cnefe,indexar_ruas_osm
from etl.graph_io import save,load
from app.core.astar import astar
from app.core.dijkstra import dijkstra
from app.core.cost_function import custo_aresta
from app.services.vehicle_profiles import Veiculo
from app.services.weather_service import ContextoClima
from app.config import MotorConfig

def audit_graph(graph,doc):
    stats=Counter()
    neighbors=defaultdict(set)
    for e in graph.trechos.values():
        neighbors[e.no_origem_id].add(e.no_destino_id);neighbors[e.no_destino_id].add(e.no_origem_id)
        if e.acesso_permitido:stats["arestas_acesso_habilitado"]+=1
        if e.raio_curvatura_min_m is None:stats["arestas_curvatura_desconhecida"]+=1
        if e.pavimento.value=="desconhecido":stats["arestas_pavimento_desconhecido"]+=1
        if any(getattr(e,k) is None for k in ("altura_max_m","largura_max_m","peso_max_t","comprimento_max_m")):
            stats["arestas_algum_limite_dimensional_desconhecido"]+=1
    visited=set();components=[]
    for n in graph.nos:
        if n in visited:continue
        queue=[n];visited.add(n);count=0
        while queue:
            v=queue.pop();count+=1
            for w in neighbors[v]:
                if w not in visited:visited.add(w);queue.append(w)
        components.append(count)
    # Technical connectivity, undirected; not navigable road coverage.
    summary={"nos":len(graph.nos),"arestas_dirigidas":len(graph.trechos),"vias_osm_distintas":len({e.osm_way_id for e in graph.trechos.values()}),
        "comprimento_dirigido_km":round(sum(e.comprimento_m for e in graph.trechos.values())/1000,3),
        "restricoes_compiladas":len(graph.restricoes),"zonas_risco":len(graph.zonas),"pontos_seguros":len(graph.pontos),
        "componentes_fracos":len(components),"maior_componente_fraco_nos":max(components,default=0),**stats}
    return summary

def diagnostic_route(graph):
    cfg=MotorConfig();car=Veiculo(2);ctx=ContextoClima.simples()
    # Deterministic technical pair, no public report of coordinates or itinerary.
    # BFS over individually permissible edges only, then verify turn-aware search.
    for origin in sorted(graph.saidas)[:400]:
        seen={origin};q=deque([(origin,0)])
        dest=None
        while q and len(seen)<600:
            u,depth=q.popleft()
            if depth>=15:dest=u;break
            for e in graph.saidas.get(u,[]):
                if e.no_destino_id in seen:continue
                if not custo_aresta(graph,e,car,ctx,cfg).permitido:continue
                seen.add(e.no_destino_id);q.append((e.no_destino_id,depth+1))
        if dest is None:continue
        a=astar(graph,origin,dest,car,ctx);d=dijkstra(graph,origin,{dest},car,ctx)
        if a and d:
            return {"tipo":"DIAGNOSTICO MODO SIMPLES; não é rota segura","encontrado":True,
                    "arestas_a_star":len(a.arestas),"arestas_dijkstra":len(d.arestas),
                    "custo_a_star_s":round(a.custo_s,6),"custo_dijkstra_s":round(d.custo_s,6),
                    "custos_iguais":abs(a.custo_s-d.custo_s)<1e-6}
    return {"tipo":"DIAGNOSTICO MODO SIMPLES","encontrado":False,"motivo":"nenhum par elegível no teste limitado"}

def run(args):
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True);start=time.monotonic()
    limite_hash=sha256(args.limite)
    if not args.teste and {str(f.get("properties",{}).get("codarea")) for f in features(args.limite)}!={"3303906"}:
        raise ValueError("Limite real deve identificar o município IBGE 3303906")
    def verify_limit(t):
        if t["meta"]["limite_sha256"]!=limite_hash:raise ValueError("Limite alterado; repetir desde etapa 01")
    dem_sources=[{"arquivo":Path(p).name,"sha256":sha256(p)} for p in args.dem] if args.step in ("all","03","04","05","06") else []
    risk_hash=sha256(args.riscos) if args.riscos else None
    point_hash=sha256(args.pontos) if args.pontos else None
    cnefe_hash=sha256(args.cnefe) if args.step in ("all","05","06") else None
    def verify_dem(t):
        verify_limit(t)
        if t["dem_sources"]!=dem_sources:raise ValueError("DEM alterado; repetir desde etapa 03")
    def verify_risk(t):
        verify_dem(t)
        if t["risk_sources"]!={"riscos_sha256":risk_hash,"pontos_sha256":point_hash}:raise ValueError("Camadas alteradas; repetir desde etapa 04")
    rec=out/"01_recorte.json";p2=out/"02_topologia.json";p3=out/"03_relevo.json";p4=out/"04_risco.json"
    if args.step in ("all","01"):
        extrair(args.osm,args.limite,rec)
    if args.step=="01":return
    if args.step in ("all","02"):
        raw=read_json(rec);verify_limit(raw)
        if raw["meta"]["osm_sha256"]!=sha256(args.osm):raise ValueError("OSM alterado; repetir etapa 01")
        top=build_topology(raw,args.limite)
        top["restrictions"],top["turn_audit"]=resolve_turns(top)
        write_json(p2,top)
        print("Topologia",len(top["nodes"]),len(top["edges"]),top["turn_audit"],flush=True)
    if args.step=="02":return
    if args.step in ("all","03"):
        top=read_json(p2);verify_limit(top);top["dem_sources"]=dem_sources;top["elevation_audit"]=enrich(top,DEM(args.dem,args.limite));write_json(p3,top)
        print("Relevo",top["elevation_audit"],flush=True)
    if args.step=="03":return
    if args.step in ("all","04"):
        top=read_json(p3);verify_dem(top);top["risk_sources"]={"riscos_sha256":risk_hash,"pontos_sha256":point_hash};top["zones"],top["points"],top["risk_audit"]=attach(top,args.riscos,args.pontos,args.teste)
        write_json(p4,top); print("Risco/pontos",len(top["zones"]),len(top["points"]),flush=True)
    if args.step=="04":return
    if args.step in ("all","05"):
        top=read_json(p4);verify_risk(top)
        a=indexar_cnefe(args.cnefe,args.limite,out/"enderecos.sqlite",test_mode=args.teste)
        a["vias_nomeadas_osm_indexadas"]=indexar_ruas_osm(out/"enderecos.sqlite",top)
        a["cnefe_sha256"]=cnefe_hash;a["indice_sha256"]=sha256(out/"enderecos.sqlite")
        write_json(out/"05_indice_audit.json",a);print("Endereços",a,flush=True)
    if args.step=="05":return
    top=read_json(p4);verify_risk(top)
    if top["meta"]["osm_sha256"]!=sha256(args.osm):raise ValueError("OSM alterado; repetir desde etapa 01")
    addr_audit=read_json(out/"05_indice_audit.json")
    if addr_audit["cnefe_sha256"]!=cnefe_hash or addr_audit["indice_sha256"]!=sha256(out/"enderecos.sqlite"):
        raise ValueError("Índice/endereço alterado; repetir etapa 05")
    manifest={"ambiente":"TESTE" if args.teste else "DADOS_REAIS_DIAGNOSTICO",
              "operacional":False,"motivos_nao_operacional":["CT15_rampas_nao_validadas","curvatura_giros_nao_validada","licencas_combinadas_pendentes"]+
               ([] if args.riscos else ["poligonos_DFC_ausentes"])+([] if args.pontos else ["pontos_DFC_ausentes"]),
              "fonte_osm":"Geofabrik/OSM" if not args.teste else "TESTE",
              "osm":top["meta"],"risco_estado":"fornecido_nao_validado" if args.riscos else "AUSENTE_NAO_SIGNIFICA_SEM_RISCO",
              "pontos_estado":"fornecido_nao_validado" if args.pontos else "AUSENTE_NAO_SIGNIFICA_NAO_EXISTE",
              "tiles_dem":dem_sources,
              "cnefe_sha256":cnefe_hash,"riscos_sha256":risk_hash,
              "pontos_sha256":point_hash,
              "licencas":{"osm":"ODbL","FABDEM":"CC BY-NC-SA 4.0","CNEFE":"dados públicos IBGE; conferir termos de redistribuição",
                          "DFC":"não aferida"},"credito":"© OpenStreetMap contributors; IBGE; FABDEM V1-2, University of Bristol/Copernicus"}
    doc={"schema_version":2,"manifest":manifest,"nodes":list(top["nodes"].values()),
         "edges":top["edges"],"restrictions":top["restrictions"],"zones":top["zones"],"points":top["points"]}
    graph=save(doc,out/"grafo.json.gz")
    audit={"manifest":manifest,"topologia":audit_graph(graph,doc),"recorte_audit":top["stats"],"conversoes":top["turn_audit"],
           "relevo":top["elevation_audit"],"riscos":top["risk_audit"],"enderecos":addr_audit,
           "teste_integracao":diagnostic_route(graph),"duracao_etapas_executadas_s":round(time.monotonic()-start,2),
           "grafo_sha256":sha256(out/"grafo.json.gz")}
    write_json(out/"06_auditoria.json",audit)
    print(json.dumps(audit,ensure_ascii=False,indent=2),flush=True)
    return audit

def cli():
    p=argparse.ArgumentParser()
    p.add_argument("--step",choices=("all","01","02","03","04","05","06"),default="all")
    p.add_argument("--osm",default=str(RAW/"sudeste.osm.pbf"));p.add_argument("--limite",default=str(RAW/"limite_ibge.geojson"))
    p.add_argument("--dem",nargs="+",default=[str(RAW/"S23W044_FABDEM_V1-2.tif"),str(RAW/"S23W043_FABDEM_V1-2.tif")])
    p.add_argument("--cnefe",default=str(RAW/"cnefe_petropolis.zip"))
    p.add_argument("--out",default=str(OUT));p.add_argument("--riscos");p.add_argument("--pontos");p.add_argument("--teste",action="store_true")
    run(p.parse_args())

if __name__=="__main__":cli()
