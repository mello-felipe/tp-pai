import numpy as np
import pytest

from pse.core import Graph, Link, NodeError, NodeSpec, NodeType, Param


def make(key, inputs, outputs, execute):
    return NodeType(key, NodeSpec(title=key, category="t", inputs=inputs, outputs=outputs), execute)


def _sub(i, p):
    if i["x"] is None or i["y"] is None:
        raise NodeError("faltando entrada")
    return {"out": i["x"] - i["y"]}


SOURCE = make("source", (), ("a", "b"),  # nó com duas saídas
              lambda i, p: {"a": np.full((2, 2), 10, np.uint8), "b": np.full((2, 2), 3, np.uint8)})
SUB = make("sub", ("x", "y"), ("out",), _sub)
PASS = make("pass", ("in",), ("out",), lambda i, p: {"out": i["in"]})


def test_multi_output_and_two_inputs():
    g = Graph()
    s, d = g.add_node(SOURCE.create()), g.add_node(SUB.create())
    g.connect(Link(s, "a", d, "x"))
    g.connect(Link(s, "b", d, "y"))
    g.evaluate()
    assert (g.nodes[d].last_outputs["out"] == 7).all()


def test_missing_input_sets_error_and_propagates_none():
    g = Graph()
    d, p = g.add_node(SUB.create()), g.add_node(PASS.create())
    g.connect(Link(d, "out", p, "in"))
    g.evaluate()
    assert g.nodes[d].error == "faltando entrada"
    assert g.nodes[p].last_outputs["out"] is None


def test_unexpected_exception_is_shown_in_node():
    g = Graph()
    n = g.add_node(make("boom", (), ("o",), lambda i, p: 1 / 0).create())
    g.evaluate()
    assert g.nodes[n].error.startswith("ZeroDivisionError")


def test_input_accepts_single_link_replaces_old():
    g = Graph()
    s1, s2, p = g.add_node(SOURCE.create()), g.add_node(SOURCE.create()), g.add_node(PASS.create())
    first = Link(s1, "a", p, "in")
    g.connect(first)
    assert g.connect(Link(s2, "b", p, "in")) == first
    assert len(g.links) == 1


def test_output_can_feed_many_inputs():
    g = Graph()
    s, p1, p2 = g.add_node(SOURCE.create()), g.add_node(PASS.create()), g.add_node(PASS.create())
    g.connect(Link(s, "a", p1, "in"))
    g.connect(Link(s, "a", p2, "in"))
    g.evaluate()
    assert g.nodes[p2].last_outputs["out"] is g.nodes[p1].last_outputs["out"]


def test_cycle_rejected():
    g = Graph()
    a, b = g.add_node(PASS.create()), g.add_node(PASS.create())
    g.connect(Link(a, "out", b, "in"))
    with pytest.raises(ValueError):
        g.connect(Link(b, "out", a, "in"))


def test_remove_node_drops_links():
    g = Graph()
    s, p = g.add_node(SOURCE.create()), g.add_node(PASS.create())
    link = Link(s, "a", p, "in")
    g.connect(link)
    assert g.remove_node(s) == [link]
    assert not g.links


def test_unchanged_node_is_not_reexecuted():
    calls = []

    def counted(i, p):
        calls.append(p["k"])
        return {"out": i["in"]}

    t = NodeType("c", NodeSpec(title="c", category="t", inputs=("in",), outputs=("out",)), counted)
    g = Graph()
    s, c = g.add_node(SOURCE.create()), g.add_node(t.create())
    g.nodes[c].values["k"] = 1
    g.connect(Link(s, "a", c, "in"))
    g.evaluate()
    g.evaluate()                      # nada mudou: não executa de novo
    g.nodes[c].values["k"] = 2
    g.evaluate()                      # parâmetro mudou: executa
    assert calls == [1, 2]


def test_action_runs_once_with_flag_and_keeps_outputs_on_error():
    calls = []

    def ex(i, p):
        calls.append(p["go"])
        if p["go"] and p["fail"]:
            raise NodeError("falhou")
        return {"out": i["in"], "_status": "feito" if p["go"] else ""}

    spec = NodeSpec(title="a", category="t", inputs=("in",), outputs=("out",),
                    params=(Param("go", "Ir", "action"), Param("fail", "F", "bool", False)))
    g = Graph()
    s, a = g.add_node(SOURCE.create()), g.add_node(NodeType("a", spec, ex).create())
    g.connect(Link(s, "a", a, "in"))
    g.evaluate()
    node = g.nodes[a]
    node.trigger("go")
    assert node.status == "feito" and node.values["go"] is False
    g.evaluate()                         # nada mudou: status continua
    assert node.status == "feito" and calls == [False, True]
    node.values["fail"] = True
    g.evaluate()
    out = node.last_outputs["out"]
    node.trigger("go")
    assert node.error == "falhou" and node.last_outputs["out"] is out


def test_add_node_with_external_id():
    g = Graph()
    s = g.add_node(SOURCE.create(), "fonte")
    p = g.add_node(PASS.create(), "passa")
    assert (s, p) == ("fonte", "passa")
    g.connect(Link("fonte", "a", "passa", "in"))
    g.evaluate()
    assert (g.nodes["passa"].last_outputs["out"] == 10).all()


def test_add_node_rejects_duplicate_id():
    g = Graph()
    g.add_node(PASS.create(), "x")
    with pytest.raises(ValueError):
        g.add_node(PASS.create(), "x")


def test_generated_ids_skip_taken_ids():
    g = Graph()
    g.add_node(PASS.create(), 1)
    assert g.add_node(PASS.create()) == 2


# ---------------------------------------------------- execução manual / desatualizados
def counting(key, calls, inputs=("in",), params=()):
    """Nó que repassa a entrada (ou gera uma imagem nova) e registra cada execução."""
    def ex(i, p):
        calls.append(key)
        src = i.get("in")
        return {"out": np.full((2, 2), 7, np.uint8) if src is None else src.copy()}

    spec = NodeSpec(title=key, category="t", inputs=inputs, outputs=("out",), params=params)
    return NodeType(key, spec, ex)


def chain(calls, n=3):
    """A -> B -> C (A sem entrada). Devolve (grafo, [ids])."""
    g = Graph()
    ids = [g.add_node(counting(k, calls, inputs=() if k == "a" else ("in",),
                               params=(Param("v", "V", "int", 1, 0, 9),)).create(), k)
           for k in "abc"[:n]]
    for src, dst in zip(ids, ids[1:]):
        g.connect(Link(src, "out", dst, "in"))
    return g, ids


def test_stale_before_any_run():
    g = Graph()
    s, p = g.add_node(SOURCE.create()), g.add_node(PASS.create())
    g.connect(Link(s, "a", p, "in"))
    assert g.stale_nodes() == {s, p}
    assert not g.nodes[s].ran and not g.nodes[p].ran


def test_not_stale_after_evaluate():
    g, ids = chain([])
    g.evaluate()
    assert g.stale_nodes() == set()
    assert all(g.nodes[i].ran for i in ids)


def test_param_change_marks_node_and_downstream_stale():
    g, (a, b, c) = chain([])
    other = g.add_node(counting("x", []).create(), "x")
    g.evaluate()
    g.nodes[b].values["v"] = 5
    assert g.stale_nodes() == {b, c}
    assert other not in g.stale_nodes()


def test_unlinking_marks_downstream_stale():
    g, (a, b, c) = chain([])
    g.evaluate()
    g.disconnect(Link(a, "out", b, "in"))
    assert g.stale_nodes() == {b, c}


def test_run_node_forces_rerun_and_stales_downstream():
    calls = []
    g, (a, b, c) = chain(calls)
    g.evaluate()
    calls.clear()
    g.run_node(b)
    assert calls == ["b"]
    assert g.stale_nodes() == {c}


def test_run_node_runs_never_run_ancestors_and_stops():
    calls = []
    g, (a, b, c) = chain(calls)
    g.run_node(b)
    assert calls == ["a", "b"]
    assert g.nodes[a].ran and g.nodes[b].ran and not g.nodes[c].ran


def test_run_node_keeps_edited_ancestor_as_is():
    calls = []
    g, (a, b) = chain(calls, n=2)
    g.evaluate()
    g.nodes[a].values["v"] = 4
    calls.clear()
    g.run_node(b)
    assert calls == ["b"]
    assert a in g.stale_nodes()


def test_run_node_with_unlinked_input_reports_error():
    g = Graph()
    d = g.add_node(SUB.create())
    g.run_node(d)
    assert g.nodes[d].error == "faltando entrada"


def test_failed_action_error_is_cleared_by_next_evaluate():
    def ex(i, p):
        if p["go"]:
            raise NodeError("pasta não existe")
        return {"out": i["in"]}

    spec = NodeSpec(title="a", category="t", inputs=("in",), outputs=("out",),
                    params=(Param("go", "Ir", "action"),))
    g = Graph()
    s, a = g.add_node(SOURCE.create()), g.add_node(NodeType("a", spec, ex).create())
    g.connect(Link(s, "a", a, "in"))
    g.evaluate()
    g.nodes[a].trigger("go")
    assert g.nodes[a].error == "pasta não existe"
    assert a in g.stale_nodes()
    g.evaluate()                      # o usuário corrigiu o problema e executa de novo
    assert g.nodes[a].error is None
