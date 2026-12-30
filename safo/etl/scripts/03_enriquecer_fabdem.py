"""Etapa 03. Executar a partir de safo: python -m etl.scripts.03_enriquecer_fabdem"""
import sys
from etl.pipeline import cli
if __name__=="__main__":
    sys.argv.extend(["--step","03"])
    cli()
