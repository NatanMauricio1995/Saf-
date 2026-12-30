"""Etapa 02. Normaliza atributos e relações do PBF; não consulta Overpass redundantemente. Executar a partir de safo: python -m etl.scripts.02_extrair_overpass"""
import sys
from etl.pipeline import cli
if __name__=="__main__":
    sys.argv.extend(["--step","02"])
    cli()
