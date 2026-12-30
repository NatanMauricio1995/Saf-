"""Índice offline CNEFE 2022. Não guarda histórico de consultas nem descrições de moradores."""
import csv,io,sqlite3,zipfile,unicodedata,re
from pathlib import Path
from shapely.geometry import Point
from shapely.prepared import prep
from etl.common import boundary

def normalizar(s):
    return " ".join(re.sub(r"[^a-z0-9 ]"," ",unicodedata.normalize("NFKD",s.casefold()).encode("ascii","ignore").decode()).split())

def indexar_cnefe(path,limite,saida,*,test_mode=False):
    b=prep(boundary(limite));saida=Path(saida);saida.parent.mkdir(parents=True,exist_ok=True)
    tmp=saida.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    stats={"lidos":0,"validos_municipio":0,"fora_do_limite":0,"coordenada_invalida":0,"sem_logradouro":0,"indexados":0}
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(names)!=1:raise ValueError("ZIP deve conter CSV municipal único")
        with z.open(names[0]) as raw,io.TextIOWrapper(raw,encoding="utf-8-sig",errors="strict") as f,sqlite3.connect(tmp) as con:
            reader=csv.DictReader(f,delimiter=";")
            required={"COD_MUNICIPIO","COD_UF","NOM_SEGLOGR","NOM_TIPO_SEGLOGR","NUM_ENDERECO","CEP","LATITUDE","LONGITUDE","DSC_LOCALIDADE"}
            if not required<=set(reader.fieldnames or []):raise ValueError("Layout CNEFE não reconhecido")
            con.execute("CREATE TABLE endereco (id INTEGER PRIMARY KEY, logradouro TEXT, numero TEXT, localidade TEXT, cep TEXT, latitude REAL, longitude REAL, busca TEXT, UNIQUE(logradouro,numero,localidade,cep,latitude,longitude))")
            for row in reader:
                stats["lidos"]+=1
                if not test_mode and not (row["COD_MUNICIPIO"] in {"3303906","03906","03906.0"} and row["COD_UF"]=="33"):continue
                stats["validos_municipio"]+=1
                via=" ".join(x.strip() for x in (row.get("NOM_TIPO_SEGLOGR",""),row.get("NOM_TITULO_SEGLOGR",""),row.get("NOM_SEGLOGR","")) if x and x.strip())
                if not via:stats["sem_logradouro"]+=1;continue
                try:
                    lat=float(row["LATITUDE"].replace(",","."));lon=float(row["LONGITUDE"].replace(",","."))
                    if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError
                except (ValueError,AttributeError):stats["coordenada_invalida"]+=1;continue
                if not b.covers(Point(lon,lat)):stats["fora_do_limite"]+=1;continue
                num=row["NUM_ENDERECO"];loc=row["DSC_LOCALIDADE"];cep=row["CEP"]
                con.execute("INSERT OR IGNORE INTO endereco(logradouro,numero,localidade,cep,latitude,longitude,busca) VALUES(?,?,?,?,?,?,?)",
                            (via,num,loc,cep,lat,lon,normalizar(" ".join((via,num,loc,cep)))))
            stats["indexados"]=con.execute("SELECT count(*) FROM endereco").fetchone()[0]
            stats["deduplicados"]=stats["validos_municipio"]-stats["fora_do_limite"]-stats["coordenada_invalida"]-stats["sem_logradouro"]-stats["indexados"]
            if not stats["indexados"]:raise ValueError("Nenhum endereço válido; conferir layout e município")
            con.execute("CREATE VIRTUAL TABLE endereco_fts USING fts5(busca,content='endereco',content_rowid='id', tokenize='unicode61')")
            con.execute("INSERT INTO endereco_fts(endereco_fts) VALUES('rebuild')")
    tmp.replace(saida)
    return stats

def buscar(path,consulta,limite=20):
    q=normalizar(consulta).split()
    if not q or not 1<=limite<=100:return []
    match=" AND ".join('"'+x+'"*' for x in q)
    with sqlite3.connect(f"file:{Path(path).resolve().as_posix()}?mode=ro",uri=True) as con:
        return con.execute("""SELECT e.logradouro,e.numero,e.localidade,e.cep,e.latitude,e.longitude
         FROM endereco_fts f JOIN endereco e ON e.id=f.rowid WHERE endereco_fts MATCH ?
         ORDER BY bm25(endereco_fts),e.id LIMIT ?""",(match,limite)).fetchall()

def indexar_ruas_osm(path,top):
    """Fallback de logradouro sem numeração; nunca cria número de porta."""
    rows={}
    for e in top["edges"]:
        nome=e.get("nome_via","").strip()
        if not nome or not e["acesso_permitido"]:continue
        n=top["nodes"][e["no_origem_id"]]
        rows.setdefault((e["osm_way_id"],nome),(e["osm_way_id"],nome,n["latitude"],n["longitude"],normalizar(nome)))
    with sqlite3.connect(path) as con:
        con.execute("DROP TABLE IF EXISTS rua_osm_fts");con.execute("DROP TABLE IF EXISTS rua_osm")
        con.execute("CREATE TABLE rua_osm(id INTEGER PRIMARY KEY,osm_way_id TEXT,nome TEXT,latitude REAL,longitude REAL,busca TEXT)")
        con.executemany("INSERT INTO rua_osm(osm_way_id,nome,latitude,longitude,busca) VALUES(?,?,?,?,?)",rows.values())
        con.execute("CREATE VIRTUAL TABLE rua_osm_fts USING fts5(busca,content='rua_osm',content_rowid='id',tokenize='unicode61')")
        con.execute("INSERT INTO rua_osm_fts(rua_osm_fts) VALUES('rebuild')")
    return len(rows)

def buscar_rua_osm(path,consulta,limite=20):
    q=normalizar(consulta).split()
    if not q or not 1<=limite<=100:return []
    match=" AND ".join('"'+x+'"*' for x in q)
    with sqlite3.connect(f"file:{Path(path).resolve().as_posix()}?mode=ro",uri=True) as con:
        return con.execute("SELECT r.nome,r.latitude,r.longitude FROM rua_osm_fts f JOIN rua_osm r ON r.id=f.rowid WHERE rua_osm_fts MATCH ? ORDER BY bm25(rua_osm_fts),r.id LIMIT ?",(match,limite)).fetchall()
