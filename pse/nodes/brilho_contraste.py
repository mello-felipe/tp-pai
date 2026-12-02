"""Brilho e Contraste: processamento pontual g = c·(f − 128) + 128 + b."""
from __future__ import annotations

import numpy as np

from pse.core import NodeSpec, Param, require_gray

# =============================================================================
# DEFINIÇÃO
# =============================================================================
NODE = NodeSpec(
    title="Brilho e Contraste",
    category="Processamento pontual",
    description="g = c·(f − 128) + 128 + b. O contraste c estica (c > 1) ou comprime (c < 1) os tons em volta do "
                "cinza médio 128; o brilho b soma o mesmo valor a todos os pixels. O resultado fica entre 0 e 255.",
    inputs=("imagem",),
    outputs=("imagem",),
    params=(
        Param("brilho", "Brilho", "int", 0, -255, 255),
        Param("contraste", "Contraste", "float", 1.0, 0.0, 3.0),
    ),
)


# =============================================================================
# EXECUÇÃO
# =============================================================================
def execute(inputs: dict, params: dict) -> dict:
    imagem = require_gray(inputs, "imagem")
    brilho = params["brilho"]        # b: valor somado a todos os pixels (0 = sem mudança)
    contraste = params["contraste"]  # c: multiplica a distância de cada tom até 128 (1 = sem mudança)

    # Converte a imagem para uma lista de listas de inteiros: pixels[y][x] é o tom do pixel na linha y, coluna x
    pixels = imagem.tolist()
    altura = len(pixels)      # número de linhas
    largura = len(pixels[0])  # número de colunas

    # Monta a imagem de saída linha por linha. f = tom de entrada, g = tom de saída.
    # Processamento pontual: g depende só de f, o tom do mesmo pixel na entrada.
    saida = []
    for y in range(altura):
        linha_saida = []
        for x in range(largura):
            f = pixels[y][x]

            # 1. Aplica a fórmula. O "− 128 ... + 128" faz o contraste esticar os tons em volta do cinza médio (128)
            g = contraste * (f - 128) + 128 + brilho

            # 2. Satura: o que ficou abaixo de 0 vira 0 e o que passou de 255 vira 255
            if g < 0:
                g = 0
            if g > 255:
                g = 255

            # 3. Arredonda para o inteiro mais próximo, porque o contraste pode gerar fração (ex.: 191,5 vira 192).
            #    Somar 0,5 e cortar a parte decimal com int() é o arredondamento "de escola".
            g = int(g + 0.5)

            linha_saida.append(g)
        saida.append(linha_saida)

    # Converte de volta para o formato de imagem (numpy, uint8) que os outros blocos usam
    return {"imagem": np.array(saida, dtype=np.uint8)}
