"""FABDEM: amostragem bilinear, perfil em UTM e rampa em janela experimental."""
from contextlib import ExitStack
from math import ceil
import numpy as np
import rasterio
from rasterio.merge import merge
from etl.common import boundary,transform,TO_M,FROM_M

class DEM:
    def __init__(self,paths,limite=None):
        if not paths:raise ValueError("FABDEM obrigatório para análise real")
        with ExitStack() as stack:
            datasets=[stack.enter_context(rasterio.open(p)) for p in paths]
            if any(str(d.crs)!="EPSG:4326" for d in datasets):raise ValueError("DEM esperado em EPSG:4326")
            bounds=None
            if limite is not None:
                bounds=transform(FROM_M,transform(TO_M,boundary(limite)).buffer(500)).bounds
            data,self.aff=merge(datasets,bounds=bounds,masked=True,nodata=-9999,dtype="float32")
            self.z=np.asarray(data[0].filled(np.nan),dtype=float)
            self.z[self.z==-9999]=np.nan
    def sample(self,lons,lats):
        col,row=(~self.aff)@(np.asarray(lons),np.asarray(lats));col=col-.5;row=row-.5
        c=np.floor(col).astype(int);r=np.floor(row).astype(int)
        out=np.full(c.shape,np.nan)
        ok=(c>=0)&(r>=0)&(c+1<self.z.shape[1])&(r+1<self.z.shape[0])
        if not np.any(ok):return out
        x=col[ok]-c[ok];y=row[ok]-r[ok];rr=r[ok];cc=c[ok]
        v=self.z
        out[ok]=(1-x)*(1-y)*v[rr,cc]+x*(1-y)*v[rr,cc+1]+(1-x)*y*v[rr+1,cc]+x*y*v[rr+1,cc+1]
        return out

def perfil_way(way,dem,step=15.,window=50.):
    coords=np.asarray(way["coords"]);x,y=TO_M(coords[:,0],coords[:,1]);xy=np.column_stack((x,y))
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    total=d[-1]
    if total<=0:return d,np.array([]),np.array([]),np.array([]),"sem_relevo"
    s=np.unique(np.r_[d,np.linspace(0,total,max(2,ceil(total/step)+1))])
    lon,lat=FROM_M(np.interp(s,d,x),np.interp(s,d,y));z=dem.sample(lon,lat)
    tags=way["tags"];artificial=tags.get("bridge") not in (None,"no") or tags.get("tunnel") not in (None,"no")
    fonte="FABDEM_V1-2_bilinear"
    if artificial:
        z=np.interp(s,[0,total],[z[0],z[-1]]) if np.isfinite(z[[0,-1]]).all() else np.full(len(s),np.nan)
        fonte="FABDEM_V1-2_cabeceiras_interpoladas_estimativa"
    # Janela média de 50m, truncada nas extremidades. Sem inventar rampa na
    # ausência de dados ou quando a via inteira não cobre a resolução mínima.
    grade=np.full(len(s),np.nan)
    if total>=30 and np.isfinite(z).all():
        lo=np.maximum(0,s-window/2);hi=np.minimum(total,s+window/2)
        # média de 3 amostras com deslocamento de 15 m; preserve cabeceiras.
        sm=(np.interp(np.maximum(0,s-step),s,z)+z+np.interp(np.minimum(total,s+step),s,z))/3
        sm[0]=z[0];sm[-1]=z[-1]
        grade=100*(np.interp(hi,s,sm)-np.interp(lo,s,sm))/(hi-lo)
    return d,s,z,grade,fonte

def enrich(top,dem):
    import collections
    byway=collections.defaultdict(list)
    for e in top["edges"]:byway[e["osm_way_id"]].append(e)
    allnodes=list(top["nodes"].values())
    if allnodes:
        vals=dem.sample([n["longitude"] for n in allnodes],[n["latitude"] for n in allnodes])
        for n,z in zip(allnodes,vals):n["elevacao_m"]=float(z) if np.isfinite(z) else None
    stats=collections.Counter()
    for wid,edges in byway.items():
        d,s,z,grade,fonte=perfil_way(top["ways"][wid],dem)
        for e in edges:
            i=e["segmento_i"];mask=(s>=d[i]-1e-8)&(s<=d[i+1]+1e-8);g=grade[mask];zs=z[mask]
            if not len(g) or not np.isfinite(g).all():
                stats["arestas_rampa_desconhecida"]+=1
                e["avisos_etl"].append("rampa_ausente_ou_via_curta")
            else:
                up=max(0.,float(max(g)));down=max(0.,float(-min(g)))
                if e["direcao"]=="backward":up,down=down,up
                e["inclinacao_subida_pct"]=up;e["inclinacao_descida_pct"]=down
                stats["arestas_rampa_estimada"]+=1
            if len(zs) and np.isfinite(zs).all():
                if e["direcao"]=="backward":zs=zs[::-1]
                e["perfil_altitude_m"]=[float(v) for v in zs]
            else:e["perfil_altitude_m"]=[]
            e["fonte_relevo"]=fonte
            if "cabeceiras" in fonte:stats["arestas_ponte_tunel_interpoladas"]+=1
    return dict(stats)
