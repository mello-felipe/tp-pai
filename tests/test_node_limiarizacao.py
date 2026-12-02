import numpy as np
from pse.nodes import discover


def test_limiarizacao():
    imagem = np.array([[0, 128, 129, 255]], np.uint8)
    antes = imagem.copy()
    out = discover()["limiarizacao"].execute({"imagem": imagem}, {"t": 128})
    assert out["binária"].tolist() == [[0, 0, 255, 255]]
    assert (imagem == antes).all()
