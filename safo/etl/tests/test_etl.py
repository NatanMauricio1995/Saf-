"""Testes sintéticos: nunca introduzir dados fictícios no grafo real."""
import json,zipfile,csv,io,math
from pathlib import Path
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from etl.common import write_json,read_json
from etl.osm_graph import limit,direction,modes,build_topology,resolve_turns,radius
from etl.elevation import DEM,enrich
from etl.risk_points import attach
from etl.addresses import indexar_cnefe,buscar,indexar_ruas_osm,buscar_rua_osm
from etl.graph_io import save,load
from app.core.cost_function import custo_aresta
from app.config import MotorConfig
from app.services.vehicle_profiles import Uso,Veiculo
from app.services.weather_service import ContextoClima
from app.core.astar import astar
from app.core.dijkstra import dijkstra

def geo(tmp,name,features):
    p=tmp/name;write_json(p,{"type":"FeatureCollection","features":features});return p

def feature(coords,typ="Polygon",props=None):
    return {"type":"Feature","geometry":{"type":typ,"coordinates":coords},"properties":props or {}}

@pytest.fixture
def setup(tmp_path):
    # TESTE: coordinates deliberately arbitrary inside synthetic polygon.
    b=geo(tmp_path,"limite.geojson",[feature([[[-43.001,-22.001],[-42.995,-22.001],[-42.995,-21.995],[-43.001,-21.995],[-43.001,-22.001]]])])
    nodes={"1":[-43.,-22.],"2":[-42.9995,-22.],"3":[-42.999,-22.],"4":[-42.9985,-22.],
           "5":[-42.9995,-21.9995],"6":[-42.994,-22.]}
    raw={"nodes":nodes,"node_tags":{},"ways":{
        "100":{"nodes":["1","2","3"],"tags":{"highway":"residential","name":"Rua TESTE","surface":"asphalt","maxspeed":"30"}},
        "200":{"nodes":["2","5"],"tags":{"highway":"residential","surface":"asphalt","oneway":"yes"}},
        "300":{"nodes":["3","4","6"],"tags":{"highway":"residential","surface":"asphalt","oneway":"-1"}},
    },"relations":[],"meta":{"timestamp_osm":None}}
    return raw,b

@pytest.mark.parametrize("v,kind,expected",[("3.5","altura",3.5),("12 ft 6 in","altura",3.81),("450 cm","largura",4.5),
    ("3500 kg","peso",3.5),("40 mph","velocidade",64.37376),("4,2","altura",4.2)])
def test_units(v,kind,expected):
    value,bad=limit(v,kind);assert not bad and value==pytest.approx(expected)

@pytest.mark.parametrize("v",["x","3;4","-1","0","NaN"])
def test_malformed_limit(v):
    assert limit(v,"altura")== (None,True)

@pytest.mark.parametrize("tags,expected",[({"oneway":"-1"},("backward",)),({"junction":"roundabout"},("forward",)),
    ({"highway":"motorway"},("forward",)),({"oneway":"no"},("forward","backward")),({"oneway":"reversible"},())])
def test_oneway(tags,expected):assert direction(tags)==expected

def test_access_exception_and_directions():
    assert modes({"access":"no","bus":"yes"},"forward")=={Uso.ONIBUS}
    assert Uso.CAMINHAO not in modes({"hgv:backward":"no"},"backward")
    assert Uso.CAMINHAO in modes({"hgv:backward":"no"},"forward")
    assert Uso.ONIBUS not in modes({"bus:conditional":"no @ (08:00-12:00)"},"forward")

def test_topology_boundary_direction_barrier(setup):
    raw,b=setup
    raw["node_tags"]["2"]={"barrier":"gate"}
    top=build_topology(raw,b);es={e["id"]:e for e in top["edges"]}
    assert "300:1:b" not in es # outside boundary
    assert "300:0:f" not in es and "300:0:b" in es
    assert not es["200:0:f"]["acesso_permitido"]
    assert "200:0:b" not in es
    assert all(e["comprimento_m"]>0 for e in es.values())

def test_tag_physical_node_and_direction(setup):
    raw,b=setup
    raw["node_tags"]["1"]={"maxheight":"3.2"}
    raw["ways"]["100"]["tags"].update({"maxweight:forward":"3.5","maxweight:backward":"16"})
    e={e["id"]:e for e in build_topology(raw,b)["edges"]}
    assert e["100:0:f"]["altura_max_m"]==3.2
    assert e["100:0:f"]["peso_max_t"]==3.5 and e["100:0:b"]["peso_max_t"]==16

def test_bad_conditional_quarantine(setup):
    raw,b=setup
    raw["ways"]["100"]["tags"]["maxheight:conditional"]="3 @ (wet)"
    top=build_topology(raw,b)
    assert all(not e["acesso_permitido"] for e in top["edges"] if e["osm_way_id"]=="100")

def test_convert_turn_category_and_via_node(setup):
    raw,b=setup
    raw["relations"]=[{"id":"1","tags":{"type":"restriction","restriction:hgv":"no_right_turn"},
        "members":[{"type":"w","ref":"100","role":"from"},{"type":"n","ref":"2","role":"via"},{"type":"w","ref":"200","role":"to"}]}]
    top=build_topology(raw,b)
    rs,audit=resolve_turns(top)
    assert audit["relacoes_resolvidas"]==1
    assert len(rs)==2 and all(x["usos"]==["hgv"] and x["categorias"]==[5,6] for x in rs)

def test_unknown_relation_not_silently_ignored(setup):
    raw,b=setup
    raw["relations"]=[{"id":"1","tags":{"type":"restriction","restriction:conditional":"no_left_turn @ (Mo-Fr)"},
        "members":[{"type":"w","ref":"100","role":"from"},{"type":"n","ref":"2","role":"via"},{"type":"w","ref":"200","role":"to"}]}]
    top=build_topology(raw,b);rs,audit=resolve_turns(top)
    assert not rs and audit["relacoes_quarentena"]==1
    assert all(not e["acesso_permitido"] for e in top["edges"] if e["osm_way_id"]=="100" and e["no_destino_id"]=="2")

def test_sameway_no_uturn(setup):
    raw,b=setup
    raw["relations"]=[{"id":"1","tags":{"type":"restriction","restriction":"no_u_turn"},
        "members":[{"type":"w","ref":"100","role":"from"},{"type":"n","ref":"2","role":"via"},{"type":"w","ref":"100","role":"to"}]}]
    top=build_topology(raw,b);rs,_=resolve_turns(top)
    es={e["id"]:e for e in top["edges"]}
    assert len(rs)==2 and all(es[r["sequencia"][0]]["no_origem_id"]==es[r["sequencia"][1]]["no_destino_id"] for r in rs)

def test_radius():
    assert radius((0,0),(1,0),(2,0))=="reto"
    assert radius((1,0),(0,1),(-1,0))==pytest.approx(1)
    assert radius((0,0),(0,0),(1,0)) is None

def make_dem(tmp):
    p=tmp/"synthetic.tif"
    # East rises steadily. Data entirely synthetic.
    vals=np.tile(np.arange(100,dtype="float32"),(100,1))+100
    with rasterio.open(p,"w",driver="GTiff",height=100,width=100,count=1,dtype="float32",crs="EPSG:4326",
                       transform=from_origin(-43.01,-21.99,.0002,.0002),nodata=-9999) as ds:ds.write(vals,1)
    return DEM([p])

def test_elevation_direction_and_no_data(setup,tmp_path):
    raw,b=setup;top=build_topology(raw,b)
    s=enrich(top,make_dem(tmp_path))
    e={e["id"]:e for e in top["edges"]}
    assert s["arestas_rampa_estimada"]>0
    assert e["100:0:f"]["inclinacao_subida_pct"]>0
    assert e["100:0:b"]["inclinacao_descida_pct"]==pytest.approx(e["100:0:f"]["inclinacao_subida_pct"])
    assert e["100:0:f"]["perfil_altitude_m"]==e["100:0:b"]["perfil_altitude_m"][::-1]

def test_bridge_interpolation(setup,tmp_path):
    raw,b=setup;raw["ways"]["100"]["tags"]["bridge"]="yes";top=build_topology(raw,b)
    s=enrich(top,make_dem(tmp_path))
    assert s["arestas_ponte_tunel_interpoladas"]==4
    assert all("cabeceiras" in e["fonte_relevo"] for e in top["edges"] if e["osm_way_id"]=="100")

def test_risk_and_point_opt_in(setup,tmp_path):
    raw,b=setup;top=build_topology(raw,b)
    zprops={"id":"TESTE_Z","fonte":"TESTE","licenca_ref":"TESTE","data_importacao":"2026-12-30","grau_risco":"alto","tipo_risco":"alagamento"}
    z=geo(tmp_path,"risk.geojson",[feature([[[-43.0001,-22.0001],[-42.9997,-22.0001],[-42.9997,-21.9999],[-43.0001,-21.9999],[-43.0001,-22.0001]]],props=zprops)])
    pprops={"id":"TESTE_P","nome":"TESTE ILHA","fonte":"TESTE","licenca_ref":"TESTE","data_importacao":"2026-12-30","tipo":"ilha_seguranca","status_confirmado":False}
    p=geo(tmp_path,"points.geojson",[feature([-43.,-22.],"Point",pprops)])
    with pytest.raises(ValueError):attach(top,z,p)
    zones,points,stats=attach(top,z,p,True)
    assert len(zones)==1 and len(points)==1 and stats["arestas_intersectadas"]>0
    assert points[0]["zona_ids"]==["TESTE_Z"]
    assert points[0]["status_confirmado"] is False

def test_missing_risk_layers_not_invented(setup):
    raw,b=setup;top=build_topology(raw,b)
    zones,points,audit=attach(top)
    assert zones==[] and points==[] and all(e["intersecoes"]==[] for e in top["edges"])

def test_serialization_and_motor_integration(setup,tmp_path):
    raw,b=setup;top=build_topology(raw,b);enrich(top,make_dem(tmp_path));attach(top)
    doc={"schema_version":2,"manifest":{"operacional":False,"ambiente":"TESTE"},"nodes":list(top["nodes"].values()),
        "edges":top["edges"],"restrictions":[],"zones":[],"points":[]}
    p=tmp_path/"g.json.gz";save(doc,p)
    with pytest.raises(ValueError):load(p)
    g,m=load(p,diagnostico=True)
    a=astar(g,"1","3",Veiculo(2),ContextoClima.simples())
    d=dijkstra(g,"1",{"3"},Veiculo(2),ContextoClima.simples())
    assert a and d and a.custo_s==pytest.approx(d.custo_s)

def test_mode_specific_access_reaches_motor(setup,tmp_path):
    raw,b=setup;raw["ways"]["100"]["tags"]["hgv"]="no";top=build_topology(raw,b);enrich(top,make_dem(tmp_path));attach(top)
    doc={"schema_version":2,"manifest":{"operacional":False},"nodes":list(top["nodes"].values()),"edges":top["edges"],"restrictions":[],"zones":[],"points":[]}
    g=save(doc,tmp_path/"g.json.gz")
    e=g.trechos["100:0:f"]
    c=custo_aresta(g,e,Veiculo(5,uso=Uso.CAMINHAO),ContextoClima.simples(),MotorConfig())
    assert c.bloqueio=="acesso_uso"

def test_cnefe_index_boundary_and_privacy(setup,tmp_path):
    raw,b=setup;top=build_topology(raw,b);z=tmp_path/"cnefe.zip"
    fields=["COD_UF","COD_MUNICIPIO","NOM_TIPO_SEGLOGR","NOM_SEGLOGR","NUM_ENDERECO","DSC_LOCALIDADE","CEP","LATITUDE","LONGITUDE","DSC_ESTABELECIMENTO"]
    s=io.StringIO();w=csv.writer(s,delimiter=";");w.writerow(fields)
    w.writerow(["33","3303906","Rua","Árvore TESTE","10","Zona","00000000","-22","-43","NAO_INDEXAR"])
    w.writerow(["33","3303906","Rua","Árvore TESTE","20","Zona","00000000","-25","-43","NAO_INDEXAR"])
    with zipfile.ZipFile(z,"w") as f:f.writestr("test.csv",s.getvalue())
    db=tmp_path/"end.sqlite"
    a=indexar_cnefe(z,b,db);assert a["indexados"]==1 and a["fora_do_limite"]==1
    assert len(buscar(db,"arvore teste 10"))==1
    assert not buscar(db,"NAO_INDEXAR")
    assert indexar_ruas_osm(db,top)==1
    assert len(buscar_rua_osm(db,"Rua TESTE"))==1

def test_via_way_etl_sequence(setup):
    raw,b=setup
    raw["nodes"].update({"7":[-42.9979,-22.],"8":[-42.9975,-22.]})
    raw["ways"]={
        "f":{"nodes":["1","2"],"tags":{"highway":"residential","oneway":"yes"}},
        "v":{"nodes":["2","3","4"],"tags":{"highway":"residential","oneway":"yes"}},
        "t":{"nodes":["4","7"],"tags":{"highway":"residential","oneway":"yes"}},
    }
    raw["relations"]=[{"id":"via","tags":{"type":"restriction","restriction":"no_straight_on"},"members":[
        {"type":"w","ref":"f","role":"from"},{"type":"w","ref":"v","role":"via"},{"type":"w","ref":"t","role":"to"}]}]
    t=build_topology(raw,b);rs,a=resolve_turns(t)
    assert a["relacoes_resolvidas"]==1
    assert rs[0]["sequencia"]==["f:0:f","v:0:f","v:1:f","t:0:f"]

def test_loader_cannot_enable_navigation_by_editing_manifest(setup,tmp_path):
    raw,b=setup;top=build_topology(raw,b);enrich(top,make_dem(tmp_path));attach(top)
    p=tmp_path/"g.json.gz"
    save({"schema_version":2,"manifest":{"operacional":True},"nodes":list(top["nodes"].values()),
          "edges":top["edges"],"restrictions":[],"zones":[],"points":[]},p)
    with pytest.raises(ValueError):load(p)
