"""Sobe o backend em desenvolvimento:  python -m pse.api [porta] [--reload]

Com --reload o servidor reinicia sozinho quando um arquivo .py de pse/ muda.
"""
import argparse

import uvicorn

from . import create_app

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python -m pse.api")
    parser.add_argument("port", nargs="?", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1", help="interface de escuta (0.0.0.0 dentro do Docker)")
    parser.add_argument("--reload", action="store_true", help="reinicia ao salvar arquivos de pse/")
    args = parser.parse_args()
    if args.reload:
        # O reload precisa de um import string; create_app é uma fábrica.
        uvicorn.run("pse.api:create_app", factory=True, host=args.host, port=args.port,
                    reload=True, reload_dirs=["pse"])
    else:
        uvicorn.run(create_app(), host=args.host, port=args.port)
