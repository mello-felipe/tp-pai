"""Diferença: |A − B| pixel a pixel entre duas imagens do mesmo tamanho."""
from __future__ import annotations

import numpy as np

from pse.core import STATUS_KEY, NodeError, NodeSpec, require_gray

# =============================================================================
# DEFINIÇÃO
# =============================================================================
NODE = NodeSpec(
    title="Diferença",
    category="Comparação",
    description="Diferença absoluta |A − B| pixel a pixel. Preto = pixels iguais; quanto mais claro, mais diferentes. "
                "Mostra a diferença média.",
    inputs=("A", "B"),
    outputs=("imagem",),
)


# =============================================================================
# EXECUÇÃO
# =============================================================================
def execute(inputs: dict, params: dict) -> dict:
    imagem_a = require_gray(inputs, "A")
    imagem_b = require_gray(inputs, "B")

    a = imagem_a.tolist()
    b = imagem_b.tolist()
    altura = len(a)      # número de linhas
    largura = len(a[0])  # número de colunas

    # A comparação é pixel a pixel, então as duas imagens precisam ter o mesmo tamanho
    if len(b) != altura or len(b[0]) != largura:
        raise NodeError(f"tamanhos diferentes: A é {largura}×{altura}, B é {len(b[0])}×{len(b)}")

    # Monta a imagem de saída linha por linha e soma as diferenças para calcular a média no final
    saida = []
    soma = 0
    for y in range(altura):
        linha_saida = []
        for x in range(largura):
            d = a[y][x] - b[y][x]
            if d < 0:
                d = -d

            linha_saida.append(d)
            soma += d
        saida.append(linha_saida)

    # 3. Diferença média entre as imagens (0 = imagens iguais)
    total_de_pixels = altura * largura
    media = soma / total_de_pixels

    # Converte de volta para o formato de imagem (numpy, uint8) que os outros blocos usam.
    return {
        "imagem": np.array(saida, dtype=np.uint8),
        STATUS_KEY: f"diferença média: {media:.2f}",
    }
