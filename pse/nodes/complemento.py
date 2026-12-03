"""Complemento: negativo da imagem (preto vira branco e branco vira preto)."""
from __future__ import annotations

import numpy as np

from pse.core import NodeSpec, require_gray

# =============================================================================
# DEFINIÇÃO
# =============================================================================
NODE = NodeSpec(
    title="Complemento",
    category="Processamento pontual",
    description="Negativo da imagem: cada tom f vira 255 − f. Preto (0) vira branco (255) e vice-versa.",
    inputs=("imagem",),
    outputs=("imagem",),
)


# =============================================================================
# EXECUÇÃO
# =============================================================================
def execute(inputs: dict, params: dict) -> dict:
    imagem = require_gray(inputs, "imagem")

    pixels = imagem.tolist()
    altura = len(pixels)      # número de linhas
    largura = len(pixels[0])  # número de colunas

    saida = []
    for y in range(altura):
        linha_saida = []
        for x in range(largura):
            f = pixels[y][x]
            g = 255 - f
            linha_saida.append(g)
        saida.append(linha_saida)

    # Converte de volta para o formato de imagem (numpy, uint8) que os outros blocos usam
    return {"imagem": np.array(saida, dtype=np.uint8)}
