import type { Edge } from "@xyflow/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { WorkflowResult } from "../types";
import { connectEdge, useWorkflow, withFile, withValue, type PseNode } from "./workflow";

const conn = (source: string, target: string, port = "imagem") => ({
  source,
  sourceHandle: "out",
  target,
  targetHandle: port,
});

describe("connectEdge", () => {
  it("substitui a ligação antiga da mesma entrada", () => {
    let edges: Edge[] = connectEdge([], conn("a", "c"));
    edges = connectEdge(edges, conn("b", "c"));
    expect(edges.map((e) => e.source)).toEqual(["b"]);
  });

  it("mantém ligações em entradas diferentes e saídas compartilhadas", () => {
    let edges: Edge[] = connectEdge([], conn("a", "c", "x"));
    edges = connectEdge(edges, conn("a", "c", "y"));
    edges = connectEdge(edges, conn("a", "d"));
    expect(edges).toHaveLength(3);
  });
});

describe("withValue", () => {
  it("troca o valor sem mutar o nó original", () => {
    const node: PseNode = { id: "n", type: "pse", position: { x: 0, y: 0 }, data: { typeKey: "t", values: { a: 1 } } };
    const next = withValue(node, "b", "x");
    expect(next.data.values).toEqual({ a: 1, b: "x" });
    expect(node.data.values).toEqual({ a: 1 });
  });
});

describe("withFile", () => {
  it("guarda o caminho no valor e o nome original à parte", () => {
    const node: PseNode = { id: "n", type: "pse", position: { x: 0, y: 0 }, data: { typeKey: "read_png", values: {} } };
    const next = withFile(node, "path", "/tmp/x/abc.png", "foto.png");
    expect(next.data.values).toEqual({ path: "/tmp/x/abc.png" });
    expect(next.data.fileNames).toEqual({ path: "foto.png" });
    expect(node.data.fileNames).toBeUndefined();
  });
});

const result = (revision: number, error: string | null = null): WorkflowResult => ({
  revision,
  rejected_links: [],
  nodes: { n: { error, status: "", outputs: {}, preview: null, stale: false, ran: true } },
});

describe("setResults", () => {
  it("ignora resultado com revisão mais antiga que a aplicada", () => {
    const { setResults } = useWorkflow.getState();
    setResults(result(5, "novo"));
    setResults(result(3, "antigo"));
    expect(useWorkflow.getState().results.n.error).toBe("novo");
  });
});

describe("execute", () => {
  afterEach(() => vi.unstubAllGlobals());

  const stubFetch = (resp: { ok: boolean; status?: number; body: unknown }) => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: resp.ok,
      status: resp.status ?? 200,
      statusText: "x",
      json: async () => resp.body,
    });
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
  };

  it("sem id executa o fluxo inteiro; com id, só o nó", async () => {
    const fetchMock = stubFetch({ ok: true, body: result(100) });
    await useWorkflow.getState().execute();
    await useWorkflow.getState().execute("abc");
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual(["/api/run", "/api/nodes/abc/run"]);
    expect(fetchMock.mock.calls[0][1].method).toBe("POST");
    expect(useWorkflow.getState().running).toBe(false);
    expect(useWorkflow.getState().runError).toBeNull();
  });

  it("running fica ligado durante a execução", async () => {
    stubFetch({ ok: true, body: result(101) });
    const pending = useWorkflow.getState().execute();
    expect(useWorkflow.getState().running).toBe(true);
    await pending;
    expect(useWorkflow.getState().running).toBe(false);
  });

  it("falha vira runError com a mensagem do backend", async () => {
    stubFetch({ ok: false, status: 422, body: { detail: "tipo de nó desconhecido: x" } });
    await useWorkflow.getState().execute();
    expect(useWorkflow.getState().runError).toBe("tipo de nó desconhecido: x");
    expect(useWorkflow.getState().running).toBe(false);
  });
});
