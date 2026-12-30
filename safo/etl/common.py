"""Utilidades compartilhadas. Arquivos de dados não são versionados."""
import hashlib,json,sys,os
from pathlib import Path
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely import transform as _transform
from pyproj import Transformer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
RAW=ROOT/"etl/data/raw"
OUT=ROOT/"etl/data/processed"
# EPSG:31983 SIRGAS 2000 / UTM 23S. XY = longitude, latitude.
TO_M=Transformer.from_crs(4326,31983,always_xy=True).transform
FROM_M=Transformer.from_crs(31983,4326,always_xy=True).transform
def transform(fn,geom):
    return _transform(geom,fn,interleaved=False)
def read_json(path):
    with open(path,encoding="utf-8") as f:return json.load(f)
def write_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("w",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    os.replace(tmp,path)
def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()
def features(path):
    j=read_json(path)
    if j.get("type")!="FeatureCollection":raise ValueError("GeoJSON FeatureCollection obrigatório")
    if j.get("crs") and "4326" not in str(j["crs"]) and "CRS84" not in str(j["crs"]):
        raise ValueError("GeoJSON deve estar em WGS84 longitude/latitude")
    return j["features"]
def boundary(path):
    fs=features(path); polys=[]
    for f in fs:
        g=shape(f["geometry"])
        if g.geom_type not in ("Polygon","MultiPolygon") or not g.is_valid or g.is_empty:raise ValueError("Limite inválido")
        polys.append(g)
    if not polys:raise ValueError("Limite vazio")
    return unary_union(polys)
def inside_extent(x,y,b):
    return b[0]<=x<=b[2] and b[1]<=y<=b[3]
