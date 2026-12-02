"""Convolução: filtro local com máscara editável (tamanho e pesos) ou mediana."""
from __future__ import annotations

import numpy as np

from pse.core import NodeSpec, Param, require_gray

OPERACOES = ("Convolução", "Mediana")
BORDAS = ("Zero", "Replicar")
SAIDAS = ("Limitar 0–255", "Valor absoluto", "Normalizar mín–máx")
TAMANHOS = {"3×3": 3, "5×5": 5, "7×7": 7, "9×9": 9}
MEDIA_3X3 = ((1, 1, 1), (1, 1, 1), (1, 1, 1))
SOMA_ZERO = 1e-9  # |soma dos pesos| abaixo disso conta como 0 (Laplaciano, Sobel): não divide

# Cada operação mostra só os campos que usa
SO_CONVOLUCAO = ("operacao", OPERACOES[0])
SO_MEDIANA = ("operacao", OPERACOES[1])

# =============================================================================
# DEFINIÇÃO
# =============================================================================
NODE = NodeSpec(
    title="Convolução",
    category="Filtros",
    description="Filtro local. Convolução: máscara com tamanho e pesos editáveis "
                "(\"Preencher com…\" traz Média, Gaussiana, Laplaciano, Sobel...), girada 180° "
                "e dividida pela soma dos pesos quando a soma não é 0. Mediana: cada pixel vira "
                "a mediana da vizinhança do tamanho escolhido (remove ruído sal e pimenta).",
    inputs=("imagem",),
    outputs=("imagem",),
    params=(
        Param("operacao", "Operação", "choice", OPERACOES[0], choices=OPERACOES),
        Param("mascara", "Máscara", "kernel", MEDIA_3X3, -100, 100, show_if=SO_CONVOLUCAO),
        Param("borda", "Borda", "choice", "Zero", choices=BORDAS, show_if=SO_CONVOLUCAO),
        Param("saida", "Saída", "choice", SAIDAS[0], choices=SAIDAS, show_if=SO_CONVOLUCAO),
        Param("tamanho", "Tamanho", "choice", "3×3", choices=tuple(TAMANHOS), show_if=SO_MEDIANA),
        # Replicar: com Zero, os cantos teriam mais zeros que pixels e a mediana daria 0
        Param("borda_mediana", "Borda", "choice", "Replicar", choices=BORDAS, show_if=SO_MEDIANA),
    ),
)


# =============================================================================
# EXECUÇÃO
#   Notação dos slides (Gonzalez & Woods): x = linha, y = coluna. A máscara w tem
#   lado n = 2r + 1 e é indexada por (s, t) de -r a r, com w(0, 0) no centro:
#   no array, w(s, t) fica na posição [s + r, t + r].
# =============================================================================
def execute(inputs: dict, params: dict) -> dict:
    img = require_gray(inputs, "imagem")

    if params["operacao"] == "Mediana":
        return {"imagem": mediana(img, TAMANHOS[params["tamanho"]], params["borda_mediana"])}

    # Normaliza a máscara para os pesos somarem 1 e o brilho médio não mudar:
    # a média 3x3 é a máscara de 1's vezes 1/9 (slide 22). Soma 0 não tem o que dividir.
    mascara = np.asarray(params["mascara"], dtype=np.float64)
    soma = mascara.sum()
    if abs(soma) > SOMA_ZERO:
        mascara = mascara / soma

    g = convoluir(img, mascara, params["borda"])
    return {"imagem": para_uint8(g, params["saida"])}


def convoluir(img: np.ndarray, mascara: np.ndarray, borda: str) -> np.ndarray:
    """g(x, y) = Σ Σ w(s, t) · f(x − s, y − t)   (slide 16).

    É a soma de produtos da correlação (slide 8) com a máscara girada 180° (slide 11).
    Em vez de percorrer pixel a pixel, percorre os pesos: para cada (s, t), soma
    peso × imagem deslocada, para todos os pixels de uma vez. É a mesma soma, em outra ordem.
    Devolve valores reais (podem ser negativos ou passar de 255)."""
    girada = mascara[::-1, ::-1]  # rotação de 180°: inverte a ordem das linhas e das colunas
    r = mascara.shape[0] // 2
    f = com_borda(img.astype(np.float64), r, borda)

    g = np.zeros(img.shape, dtype=np.float64)
    for s in range(-r, r + 1):
        for t in range(-r, r + 1):
            peso = girada[s + r, t + r]
            if peso != 0:  # peso zero não muda a soma
                g += peso * vizinhos(f, r, s, t)
    return g


def mediana(img: np.ndarray, n: int, borda: str) -> np.ndarray:
    """Filtro não linear (slides 5, 28 e 29): ordena os n² valores da vizinhança n×n de
    cada pixel e fica com o do meio. Não há pesos: não é uma soma ponderada."""
    r = n // 2
    f = com_borda(img, r, borda)
    valores = [vizinhos(f, r, s, t) for s in range(-r, r + 1) for t in range(-r, r + 1)]
    ordenar(valores)
    return valores[len(valores) // 2]


def ordenar(valores: list[np.ndarray]) -> None:
    """Bubble sort aplicado a todos os pixels ao mesmo tempo.

    valores[k] é uma imagem com o k-ésimo vizinho de cada pixel. Comparar e trocar
    valores[k] com valores[k + 1] em cada pixel é guardar o menor dos dois (np.minimum)
    na posição k e o maior (np.maximum) na posição k + 1."""
    n = len(valores)
    for passada in range(n - 1):
        for k in range(n - 1 - passada):  # o maior da passada vai para o fim
            menor = np.minimum(valores[k], valores[k + 1])
            maior = np.maximum(valores[k], valores[k + 1])
            valores[k], valores[k + 1] = menor, maior


def com_borda(img: np.ndarray, r: int, borda: str) -> np.ndarray:
    """Imagem com r pixels a mais em cada lado (pad, slide 8), para a máscara caber nos cantos.
    Zero: preenche com 0, o que escurece a borda do resultado (slide 23).
    Replicar: repete o pixel mais próximo da beirada."""
    h, w = img.shape
    if borda == "Replicar":
        linhas = np.clip(np.arange(-r, h + r), 0, h - 1)  # índice -1 vira 0, h vira h - 1...
        colunas = np.clip(np.arange(-r, w + r), 0, w - 1)
        return img[linhas[:, None], colunas[None, :]]
    f = np.zeros((h + 2 * r, w + 2 * r), dtype=img.dtype)
    f[r:r + h, r:r + w] = img
    return f


def vizinhos(f: np.ndarray, r: int, s: int, t: int) -> np.ndarray:
    """f(x + s, y + t) para todos os pixels (x, y) da imagem original de uma vez:
    o recorte da imagem com borda deslocado de (s, t)."""
    h, w = f.shape[0] - 2 * r, f.shape[1] - 2 * r
    return f[r + s:r + s + h, r + t:r + t + w]


def para_uint8(g: np.ndarray, saida: str) -> np.ndarray:
    """Leva o resultado da convolução, que pode ser negativo ou passar de 255, para 0–255."""
    if saida == "Valor absoluto":
        g = np.abs(g)  # bordas nos dois sentidos (claro→escuro e escuro→claro) ficam claras
    elif saida == "Normalizar mín–máx":
        menor, maior = g.min(), g.max()  # o menor valor vira 0 e o maior vira 255
        g = (g - menor) * (255 / (maior - menor)) if maior > menor else np.zeros_like(g)
    return np.clip(np.rint(g), 0, 255).astype(np.uint8)  # "Limitar": < 0 vira 0, > 255 vira 255
