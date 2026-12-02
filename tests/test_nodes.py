import pathlib

import numpy as np
import pytest
from PIL import Image as PILImage

from pse.api.values import merge_values
from pse.core import NodeError, require_gray
from pse.nodes import discover
from pse.nodes.convolucao import convoluir, ordenar

TYPES = discover()
KINDS = {"int", "float", "choice", "bool", "text", "dir", "file_open", "file_save", "kernel", "action"}


def run(key, inputs=None, **params):
    t = TYPES[key]
    values = {p.name: p.default for p in t.spec.params} | params
    return t.execute(inputs or {}, values)


@pytest.mark.parametrize("key", sorted(TYPES))
def test_node_skeleton_is_valid(key):
    """Todo arquivo em pse/nodes/ precisa seguir o esqueleto padrão."""
    spec = TYPES[key].spec
    assert spec.title and spec.category
    assert isinstance(spec.inputs, tuple) and isinstance(spec.outputs, tuple)
    assert len(set(spec.inputs)) == len(spec.inputs)
    assert len(set(spec.outputs)) == len(spec.outputs)
    assert not any(o.startswith("_") for o in spec.outputs), "portas com '_' são reservadas"
    for p in spec.params:
        assert p.kind in KINDS, f"{key}: tipo de parâmetro desconhecido {p.kind}"
        if p.kind in ("int", "float"):
            assert p.min is not None and p.max is not None
        if p.kind == "choice":
            assert p.default in p.choices
        if p.kind == "kernel":
            merge_values(spec, {p.name: p.default})  # o padrão precisa ser uma máscara válida
        if p.show_if is not None:
            nome, valor = p.show_if
            alvo = next((q for q in spec.params if q.name == nome and q is not p), None)
            assert alvo is not None and alvo.kind == "choice", f"{key}: show_if de {p.name}"
            assert valor in alvo.choices, f"{key}: show_if de {p.name} com valor {valor!r}"


def test_expected_nodes_exist():
    assert {"read_png", "to_grayscale", "display", "save_png"} <= TYPES.keys()
    assert "_template" not in TYPES


RGB = np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 255]]], np.uint8)


def test_read_png_keeps_colors(tmp_path):
    path = tmp_path / "c.png"
    PILImage.fromarray(RGB).save(path)
    out = run("read_png", path=str(path))["imagem"]
    assert out.dtype == np.uint8 and out.shape == (1, 4, 3)
    assert (out == RGB).all()


def test_read_png_without_file():
    with pytest.raises(NodeError):
        run("read_png")


def test_to_grayscale_luminance():
    out = run("to_grayscale", {"imagem": RGB})["cinza"]
    assert out.dtype == np.uint8 and out.tolist() == [[76, 150, 29, 255]]


def test_to_grayscale_passes_gray_through():
    gray = np.zeros((2, 2), np.uint8)
    assert run("to_grayscale", {"imagem": gray})["cinza"] is gray


def test_require_gray_rejects_color():
    assert require_gray({"i": np.zeros((2, 2), np.uint8)}, "i").shape == (2, 2)
    with pytest.raises(NodeError, match="colorida"):
        require_gray({"i": RGB}, "i")
    with pytest.raises(NodeError):
        require_gray({"i": None}, "i")


@pytest.fixture
def root(tmp_path, monkeypatch):
    """Raiz do projeto falsa, para não gravar no repositório."""
    import pse.nodes.save_png as save_png
    monkeypatch.setattr(save_png, "project_root", lambda: str(tmp_path))
    return tmp_path


GRAY = np.arange(256, dtype=np.uint8).reshape(16, 16)


def test_save_png_only_saves_when_triggered(root):
    out = run("save_png", {"imagem": GRAY})
    assert out == {"imagem": GRAY} and not (root / "img").exists()


def test_save_png_default_dir_is_img_in_project_root(root):
    out = run("save_png", {"imagem": GRAY}, name="teste", save=True)
    assert (root / "img" / "teste.png").exists()
    assert out["_status"] == f"salvo em {pathlib.Path('img', 'teste.png')}"


@pytest.mark.parametrize("img", [GRAY, RGB])
def test_save_png_roundtrip_gray_and_color(root, img):
    run("save_png", {"imagem": img}, name="x.png", save=True)
    back = run("read_png", path=str(root / "img" / "x.png"))["imagem"]
    if img.ndim == 2:
        back = run("to_grayscale", {"imagem": back})["cinza"]
    assert (back == img).all()


def test_save_png_custom_absolute_and_relative_path(root, tmp_path_factory):
    other = tmp_path_factory.mktemp("outra")
    run("save_png", {"imagem": GRAY}, name="a", path=str(other), save=True)
    assert (other / "a.png").exists()
    (root / "saidas").mkdir()
    run("save_png", {"imagem": GRAY}, name="b", path="saidas", save=True)
    assert (root / "saidas" / "b.png").exists()


@pytest.mark.parametrize("params, msg", [
    ({"name": "  "}, "nome"),
    ({"name": "a/b"}, "barras"),
    ({"name": "a", "path": "/nao/existe/mesmo"}, "não existe"),
])
def test_save_png_errors(root, params, msg):
    with pytest.raises(NodeError, match=msg):
        run("save_png", {"imagem": GRAY}, save=True, **params)


@pytest.mark.parametrize("img", [np.zeros((3, 3), np.uint8), RGB])
def test_display_passes_image_through(img):
    assert run("display", {"imagem": img})["imagem"] is img


def test_display_without_image():
    with pytest.raises(NodeError):
        run("display", {"imagem": None})


def test_otsu_splits_two_level_image():
    # Dois níveis bem separados (10 e 200): o limiar ótimo fica em 10
    # (w0*w1*(mu0-mu1)^2 é constante para qualquer t em [10, 199]; o argmax
    # pega o primeiro t desse platô, que é 10).
    img = np.array([[10, 10, 200, 200], [10, 10, 200, 200]], np.uint8)
    out = run("segmentacao_otsu", {"imagem": img})
    assert out["binária"].dtype == np.uint8
    assert out["binária"].tolist() == [[0, 0, 255, 255], [0, 0, 255, 255]]
    assert out["_status"] == "limiar (Otsu) = 10"


def test_otsu_requires_gray_image():
    with pytest.raises(NodeError):
        run("segmentacao_otsu", {"imagem": None})


def test_otsu_rejects_single_level_image():
    img = np.full((3, 3), 128, np.uint8)
    with pytest.raises(NodeError, match="único nível"):
        run("segmentacao_otsu", {"imagem": img})


# ----------------------------------------------------------------- Convolução
MASCARA_1_9 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]


def test_convolucao_gira_a_mascara_como_no_slide_15():
    # Impulso: a convolução devolve a própria máscara (a correlação devolveria ela girada 180°)
    img = np.zeros((5, 5), np.uint8)
    img[2, 2] = 1
    g = convoluir(img, np.array(MASCARA_1_9, np.float64), "Zero")
    assert g[1:4, 1:4].tolist() == MASCARA_1_9
    assert g.sum() == 45  # fora do miolo, tudo 0


def test_convolucao_divide_pela_soma_dos_pesos():
    # impulso de valor 45 = soma dos pesos: dividindo a máscara por 45, sai a própria máscara
    img = np.zeros((5, 5), np.uint8)
    img[2, 2] = 45
    out = run("convolucao", {"imagem": img}, mascara=MASCARA_1_9)["imagem"]
    assert out[1:4, 1:4].tolist() == MASCARA_1_9


LAPLACIANO_4 = [[0, 1, 0], [1, -4, 1], [0, 1, 0]]
BLOCO_100 = np.full((6, 6), 10, np.uint8)
BLOCO_100[2:4, 2:4] = 100


def test_convolucao_laplaciano_dos_slides_39_e_40():
    g = convoluir(BLOCO_100, np.array(LAPLACIANO_4, np.float64), "Zero")
    assert g[1:5, 1:5].tolist() == [[0, 90, 90, 0],
                                     [90, -180, -180, 90],
                                     [90, -180, -180, 90],
                                     [0, 90, 90, 0]]


@pytest.mark.parametrize("saida, menos_180, mais_90", [
    ("Limitar 0–255", 0, 90),
    ("Valor absoluto", 180, 90),
    ("Normalizar mín–máx", 0, 255),  # -180 é o menor valor e 90 o maior
])
def test_convolucao_saida_para_valores_negativos(saida, menos_180, mais_90):
    # soma dos pesos 0: não divide
    out = run("convolucao", {"imagem": BLOCO_100}, mascara=LAPLACIANO_4, saida=saida)["imagem"]
    assert (out[2, 2], out[1, 2]) == (menos_180, mais_90)


def test_convolucao_media_com_borda_zero():
    # média 3x3 (padrão) dividida por 9; nos cantos só 4 vizinhos são 9, nas laterais 6
    out = run("convolucao", {"imagem": np.full((3, 3), 9, np.uint8)})["imagem"]
    assert out.dtype == np.uint8
    assert out.tolist() == [[4, 6, 4], [6, 9, 6], [4, 6, 4]]


def test_convolucao_limitar_corta_acima_de_255_e_abaixo_de_0():
    # Nitidez (soma 1): no ponto claro dá 5·200 − 4·100 = 600; ao lado dele, 5·100 − 200 − 3·100 = 0
    img = np.full((5, 5), 100, np.uint8)
    img[2, 2] = 200
    nitidez = [[0, -1, 0], [-1, 5, -1], [0, -1, 0]]
    out = run("convolucao", {"imagem": img}, mascara=nitidez, borda="Replicar")["imagem"]
    assert (out[2, 2], out[1, 2], out[0, 0]) == (255, 0, 100)


def test_convolucao_borda_replicar_mantem_imagem_constante():
    img = np.full((4, 5), 70, np.uint8)
    out = run("convolucao", {"imagem": img}, mascara=[[1] * 5] * 5, borda="Replicar")["imagem"]
    assert (out == 70).all()


def test_mediana_do_slide_29():
    img = np.array([[10, 20, 20], [20, 15, 20], [20, 25, 100]], np.uint8)
    out = run("convolucao", {"imagem": img}, operacao="Mediana")["imagem"]
    assert out[1, 1] == 20  # ordenados: 10 15 20 20 20 20 20 25 100


def test_mediana_remove_ruido_sal_e_ignora_os_campos_da_convolucao():
    img = np.full((5, 5), 50, np.uint8)
    img[2, 2] = 255
    out = run("convolucao", {"imagem": img}, operacao="Mediana", mascara=MASCARA_1_9,
              borda="Zero", saida="Normalizar mín–máx")["imagem"]
    assert out.dtype == np.uint8 and (out == 50).all()  # borda da Mediana: Replicar (padrão)


def test_mediana_com_borda_zero_escurece_os_cantos():
    # no canto, 5 dos 9 vizinhos são o zero da borda: a mediana é 0
    out = run("convolucao", {"imagem": np.full((4, 4), 50, np.uint8)}, operacao="Mediana",
              borda_mediana="Zero")["imagem"]
    assert (out[0, 0], out[0, 1], out[1, 1]) == (0, 50, 50)


def test_mediana_usa_o_tamanho_escolhido():
    img = np.arange(25, dtype=np.uint8).reshape(5, 5)
    out = run("convolucao", {"imagem": img}, operacao="Mediana", tamanho="5×5")["imagem"]
    assert out[2, 2] == 12  # mediana de 0..24


def test_ordenar_ordena_cada_pixel_separadamente():
    valores = [np.array([5, 1]), np.array([3, 2]), np.array([4, 0])]  # pixel 0: 5 3 4; pixel 1: 1 2 0
    ordenar(valores)
    assert [v.tolist() for v in valores] == [[3, 0], [4, 1], [5, 2]]


def test_convolucao_exige_imagem_cinza():
    with pytest.raises(NodeError):
        run("convolucao", {"imagem": None})
    with pytest.raises(NodeError, match="colorida"):
        run("convolucao", {"imagem": RGB})
