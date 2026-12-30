"""Etapa 06. Executar a partir de safo: python -m etl.scripts.06_gerar_grafo_e_pontos"""
import sys
from etl.pipeline import cli
if __name__=="__main__":
    sys.argv.extend(["--step","06"])
    cli()
