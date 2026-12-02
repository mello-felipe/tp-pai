#Limiarização: pixels com valor acima de T virá 255 (branco) e abaixo viram 0 (preto)

from __future__ import annotations

from pse.core import NodeSpec, Param, require_gray

NODE = NodeSpec(
    title="Limiarização",
    category="Segmentação",
    description="Pixel maior que o limiar T vira 255 (branco); os demais viram 0 (preto).",
    inputs=("imagem",),
    outputs=("binária",),
    params=(
        Param("t", "Limiar (T)", "int", 128, 0, 255),
    ),
)

def execute(inputs: dict, params: dict) -> dict:
    matriz = require_gray(inputs, "imagem").copy()
    T = params["t"]

    num_linhas, num_colunas = matriz.shape
    for i in range(num_linhas):
        for j in range(num_colunas):
            if matriz[i][j] > T:
                matriz[i][j] = 255
            else:
                matriz[i][j] = 0

    return {"binária": matriz}
