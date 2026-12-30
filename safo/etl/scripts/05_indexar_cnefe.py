"""Etapa 05. Executar a partir de safo: python -m etl.scripts.05_indexar_cnefe"""
import sys
from etl.pipeline import cli
if __name__=="__main__":
    sys.argv.extend(["--step","05"])
    cli()
