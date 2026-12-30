"""Download explicitamente solicitado de fontes públicas; arquivos brutos ficam locais."""
import argparse,shutil
from pathlib import Path
import requests
from remotezip import RemoteZip
from etl.common import RAW,sha256,write_json
OSM="https://download.geofabrik.de/south-america/brazil/sudeste-latest.osm.pbf"
IBGE="https://servicodados.ibge.gov.br/api/v3/malhas/municipios/3303906?formato=application/vnd.geo%2Bjson"
CNEFE="https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/Municipio/33_RJ/3303906_PETROPOLIS.zip"
FAB="https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/S30W050-S20W040_FABDEM_V1-2.zip"
TILES=("S23W044_FABDEM_V1-2.tif","S23W043_FABDEM_V1-2.tif")
def download(url,path,force=False):
    if path.exists() and not force:return
    tmp=path.with_suffix(path.suffix+".part")
    with requests.get(url,stream=True,timeout=(20,120),headers={"User-Agent":"Safo-academic-ETL/2.0"}) as r:
        r.raise_for_status()
        if not r.url.startswith('https://') or any(not h.url.startswith('https://') for h in r.history):
            raise ValueError('Redirecionamento sem HTTPS')
        with tmp.open("wb") as f:
            for chunk in r.iter_content(1024*1024):f.write(chunk)
    tmp.replace(path)
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",default=str(RAW));p.add_argument("--force",action="store_true");a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    for url,name in ((OSM,"sudeste.osm.pbf"),(IBGE,"limite_ibge.geojson"),(CNEFE,"cnefe_petropolis.zip")):
        download(url,out/name,a.force)
    if any(not (out/t).exists() or a.force for t in TILES):
        with RemoteZip(FAB,timeout=120) as z:
            members={Path(n).name:n for n in z.namelist()}
            for t in TILES:
                path=out/t
                if path.exists() and not a.force:continue
                if t not in members:raise ValueError("Tile não consta do ZIP oficial")
                tmp=path.with_suffix(".part")
                with z.open(members[t]) as src,tmp.open("wb") as f:shutil.copyfileobj(src,f)
                tmp.replace(path)
    info=[{"arquivo":n,"url":u,"sha256":sha256(out/n),"bytes":(out/n).stat().st_size}
        for u,n in ((OSM,"sudeste.osm.pbf"),(IBGE,"limite_ibge.geojson"),(CNEFE,"cnefe_petropolis.zip"),*((FAB,t) for t in TILES))]
    write_json(out/"downloads_manifesto.json",info)
    print("Downloads conferidos:",len(info),"arquivos")
if __name__=="__main__":main()
