"""Validação pós-serialização de arquivos reais. Saída exclusivamente agregada."""
import argparse,json,sqlite3
from pathlib import Path
from etl.common import OUT,read_json,sha256
from etl.graph_io import load
from etl.pipeline import diagnostic_route

def verify(out):
    out=Path(out);audit=read_json(out/"06_auditoria.json")
    path=out/"grafo.json.gz"
    assert sha256(path)==audit["grafo_sha256"]
    try:load(path)
    except ValueError:blocked=True
    else:blocked=False
    assert blocked
    g,manifest=load(path,diagnostico=True)
    stats=audit["topologia"]
    assert len(g.nos)==stats["nos"] and len(g.trechos)==stats["arestas_dirigidas"]
    assert len(g.restricoes)==stats["restricoes_compiladas"]
    assert len(g.zonas)==stats["zonas_risco"] and len(g.pontos)==stats["pontos_seguros"]
    assert not manifest["operacional"]
    db=out/"enderecos.sqlite"
    assert sha256(db)==audit["enderecos"]["indice_sha256"]
    with sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro",uri=True) as con:
        assert con.execute("PRAGMA quick_check").fetchone()[0]=="ok"
        assert con.execute("SELECT count(*) FROM endereco").fetchone()[0]==audit["enderecos"]["indexados"]
        assert con.execute("SELECT count(*) FROM rua_osm").fetchone()[0]==audit["enderecos"]["vias_nomeadas_osm_indexadas"]
        # No actual address is printed or copied out of public index.
        fts_count=con.execute("SELECT count(*) FROM endereco_fts WHERE endereco_fts MATCH 'rua'").fetchone()[0]
    result=diagnostic_route(g)
    assert result["encontrado"] and result["custos_iguais"]
    return {"grafo_integridade_sha256":"ok","recarga_grafo":"ok","bloqueio_operacional":"ok",
            "sqlite_integridade":"ok","fts_consulta_generica_contagem":fts_count,
            "objetos_grafo_confirmados":{"nos":len(g.nos),"arestas":len(g.trechos),"restricoes":len(g.restricoes)},
            "diagnostico":result}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",default=str(OUT));a=p.parse_args()
    print(json.dumps(verify(a.out),ensure_ascii=False,indent=2))
