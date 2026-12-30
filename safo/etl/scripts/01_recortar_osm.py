"""Etapa 01. Executar a partir de safo: python -m etl.scripts.01_recortar_osm"""
import sys
from etl.pipeline import cli
if __name__=="__main__":
    sys.argv.extend(["--step","01"])
    cli()
