import time

import numpy as np
import pytest

from pse.api.schemas import WorkflowIn
from pse.api.values import WorkflowError
from pse.api.workspace import OUT, PREVIEW, Workspace
from pse.core import NodeSpec, NodeType, Param

SOURCE = NodeType("source", NodeSpec(
    title="Fonte", category="t", outputs=("img",),
    params=(Param("v", "V", "int", 10, 0, 255), Param("mode", "M", "choice", "a", choices=("a", "b")),
            Param("go", "Ir", "action"))),
    lambda i, p: {"img": np.full((2, 3), p["v"], np.uint8), "_status": "ok" if p["go"] else ""})
INVERT = NodeType("invert", NodeSpec(title="Inv", category="t", inputs=("img",), outputs=("img",), preview="img"),
                  lambda i, p: {"img": 255 - i["img"]})
MASK = NodeType("mask", NodeSpec(
    title="Máscara", category="t",
    params=(Param("k", "K", "kernel", ((0, 0, 0), (0, 1, 0), (0, 0, 0)), -10, 10),)),
    lambda i, p: {})
TYPES = {t.key: t for t in (SOURCE, INVERT, MASK)}


def wf(nodes, links=()):
    return WorkflowIn.model_validate({
        "nodes": [{"id": i, "type": t, "values": v} for i, t, v in nodes],
        "links": [dict(zip(("src", "src_port", "dst", "dst_port"), l)) for l in links]})


CHAIN = [("s", "source", {}), ("i", "invert", {})]
LINK = ("s", "img", "i", "img")


@pytest.fixture
def ws():
    return Workspace(TYPES)


def test_run_executes_flow_and_reports_images(ws):
    out = ws.run(wf(CHAIN, [LINK]))
    assert out["rejected_links"] == []
    meta = out["nodes"]["i"]["outputs"]["img"]
    assert meta | {"version": 0} == {"version": 0, "width": 3, "height": 2, "channels": 1}
    assert (ws.image("i", OUT + "img") == 245).all()
    assert (ws.image("i", PREVIEW) == 10).all()
    assert out["nodes"]["s"]["preview"] is None


def test_version_changes_only_when_image_changes(ws):
    v1 = ws.run(wf(CHAIN, [LINK]))["nodes"]["i"]["outputs"]["img"]["version"]
    v2 = ws.run(wf(CHAIN, [LINK]))["nodes"]["i"]["outputs"]["img"]["version"]
    v3 = ws.run(wf([("s", "source", {"v": 20}), CHAIN[1]], [LINK]))["nodes"]["i"]["outputs"]["img"]["version"]
    assert v1 == v2 != v3


def test_missing_input_reports_error_and_no_image(ws):
    node = ws.run(wf(CHAIN))["nodes"]["i"]
    assert node["error"] and node["outputs"]["img"] is None
    with pytest.raises(KeyError):
        ws.image("i", OUT + "img")


def test_removed_node_and_its_images_are_dropped(ws):
    ws.run(wf(CHAIN, [LINK]))
    out = ws.sync(wf(CHAIN[:1]))
    assert out["nodes"].keys() == {"s"} and not ws.graph.links
    with pytest.raises(KeyError):
        ws.image("i", OUT + "img")


def test_type_change_recreates_node(ws):
    ws.sync(wf([("x", "source", {})]))
    first = ws.graph.nodes["x"]
    ws.sync(wf([("x", "invert", {})]))
    assert ws.graph.nodes["x"] is not first and ws.graph.nodes["x"].type is INVERT


def test_values_are_validated(ws):
    ws.sync(wf([("s", "source", {"v": 999, "unknown": 1, "go": True})]))
    assert ws.graph.nodes["s"].values == {"v": 255, "mode": "a", "go": False}


@pytest.mark.parametrize("values", [{"v": "abc"}, {"v": True}, {"mode": "z"}])
def test_invalid_values_raise(ws, values):
    with pytest.raises(WorkflowError):
        ws.sync(wf([("s", "source", values)]))


def test_kernel_weights_are_clamped_and_default_is_kept(ws):
    ws.sync(wf([("m", "mask", {"k": [[1, -50, 2.5], [0, 99, 0], [3, 4, 5]]})]))
    assert ws.graph.nodes["m"].values["k"] == [[1, -10, 2.5], [0, 10, 0], [3, 4, 5]]
    ws.sync(wf([("m", "mask", {})]))
    assert ws.graph.nodes["m"].values["k"] == ((0, 0, 0), (0, 1, 0), (0, 0, 0))


@pytest.mark.parametrize("k", [
    [[1, 2], [3, 4]],                              # lado par
    [[1, 2, 3]],                                   # não quadrada
    [[1, 1, 1], [1, 1], [1, 1, 1]],                # linha mais curta
    [[0] * 11 for _ in range(11)],                 # maior que 9x9
    [], "3x3", 5,                                  # não é matriz
    [[1, 1, 1], [1, True, 1], [1, 1, 1]],          # booleano
    [[1, 1, 1], [1, "a", 1], [1, 1, 1]],           # texto
    [[1, 1, 1], [1, float("nan"), 1], [1, 1, 1]],  # não finito
    [[1, 1, 1], [1, float("inf"), 1], [1, 1, 1]],
])
def test_invalid_kernels_raise(ws, k):
    with pytest.raises(WorkflowError):
        ws.sync(wf([("m", "mask", {"k": k})]))


@pytest.mark.parametrize("nodes", [[("s", "nope", {})], [("s", "source", {}), ("s", "source", {})]])
def test_invalid_nodes_raise(ws, nodes):
    with pytest.raises(WorkflowError):
        ws.sync(wf(nodes))


def test_bad_links_are_rejected(ws):
    nodes = [*CHAIN, ("j", "invert", {}), ("s2", "source", {})]
    out = ws.sync(wf(nodes, [LINK, ("s2", "img", "i", "img"), ("i", "img", "j", "img"),
                             ("j", "img", "i", "img"), ("ghost", "img", "i", "img")]))
    errors = [r["error"] for r in out["rejected_links"]]
    assert errors == ["entrada já ligada", "entrada já ligada", "nó inexistente"]
    assert len(ws.graph.links) == 2


def test_cycle_is_rejected(ws):
    nodes = [("a", "invert", {}), ("b", "invert", {})]
    out = ws.sync(wf(nodes, [("a", "img", "b", "img"), ("b", "img", "a", "img")]))
    assert [r["error"] for r in out["rejected_links"]] == ["ligação criaria um ciclo"]


def test_trigger_action(ws):
    ws.sync(wf(CHAIN[:1]))
    assert ws.trigger("s", "go")["status"] == "ok"
    with pytest.raises(WorkflowError):
        ws.trigger("s", "v")
    with pytest.raises(KeyError):
        ws.trigger("ghost", "go")


def test_sync_does_not_execute(ws):
    node = ws.sync(wf(CHAIN, [LINK]))["nodes"]["i"]
    assert node["ran"] is False and node["stale"] is True and node["outputs"]["img"] is None


def test_run_executes_and_clears_stale(ws):
    nodes = ws.run(wf(CHAIN, [LINK]))["nodes"]
    assert all(n["ran"] and not n["stale"] for n in nodes.values())


def test_edit_after_run_marks_stale_and_keeps_old_image(ws):
    ws.run(wf(CHAIN, [LINK]))
    nodes = ws.sync(wf([("s", "source", {"v": 20}), CHAIN[1]], [LINK]))["nodes"]
    assert all(n["stale"] and n["ran"] for n in nodes.values())
    assert nodes["i"]["outputs"]["img"] is not None
    assert (ws.image("i", OUT + "img") == 245).all()


def test_run_uses_payload_not_previous_sync(ws):
    ws.run(wf([("s", "source", {"v": 20}), CHAIN[1]], [LINK]))
    assert (ws.image("i", OUT + "img") == 235).all()


def test_run_keeps_rejected_links(ws):
    nodes = [*CHAIN, ("s2", "source", {})]
    links = [LINK, ("s2", "img", "i", "img")]
    first = ws.sync(wf(nodes, links))["rejected_links"]
    assert first and ws.run(wf(nodes, links))["rejected_links"] == first


def test_run_node_stops_at_target(ws):
    nodes = ws.run(wf(CHAIN, [LINK]), "s")["nodes"]
    assert nodes["s"]["ran"] is True and nodes["i"]["ran"] is False


def test_run_node_unknown_raises_key_error(ws):
    with pytest.raises(KeyError):
        ws.run(wf(CHAIN, [LINK]), "ghost")


def test_revision_increases(ws):
    revisions = [ws.sync(wf(CHAIN))["revision"], ws.run(wf(CHAIN))["revision"], ws.run(wf(CHAIN), "s")["revision"]]
    assert revisions == sorted(set(revisions))


def test_revision_keeps_growing_across_workspaces():
    """Backend reiniciado (--reload): a revisão nova não pode ser menor que a anterior."""
    old = Workspace(TYPES)
    last = [old.sync(wf(CHAIN))["revision"] for _ in range(3)][-1]
    time.sleep(0.01)
    assert Workspace(TYPES).sync(wf(CHAIN))["revision"] > last
