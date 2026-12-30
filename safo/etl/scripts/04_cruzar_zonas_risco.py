"""Etapa 04. Executar a partir de safo: python -m etl.scripts.04_cruzar_zonas_risco"""
import sys
from etl.pipeline import cli
if __name__=="__main__":
    sys.argv.extend(["--step","04"])
    cli()
