import { describe, expect, it } from "vitest";

import type { PseNode } from "../store/workflow";
import { parseSession, serializeSession } from "./session";

const node: PseNode = {
  id: "a",
  type: "pse",
  position: { x: 1, y: 2 },
  selected: true,
  data: { typeKey: "erosion", values: { n: 3 } },
};

describe("session", () => {
  it("ida e volta preservando nós, ligações e viewport", () => {
    const edge = { id: "e", source: "a", target: "b", sourceHandle: "out", targetHandle: "in" };
    const raw = serializeSession({ nodes: [node], edges: [edge], viewport: { x: 5, y: 6, zoom: 2 } });
    const s = parseSession(raw)!;
    expect(s.nodes[0].data).toEqual(node.data);
    expect(s.nodes[0].selected).toBeUndefined();
    expect(s.edges).toEqual([edge]);
    expect(s.viewport).toEqual({ x: 5, y: 6, zoom: 2 });
  });

  it("rejeita ausente, corrompido e versão diferente", () => {
    expect(parseSession(null)).toBeNull();
    expect(parseSession("{lixo")).toBeNull();
    expect(parseSession(JSON.stringify({ version: 99, nodes: [], edges: [] }))).toBeNull();
    expect(parseSession(JSON.stringify({ version: 1, nodes: [{ id: 1 }], edges: [] }))).toBeNull();
  });

  it("viewport inválido vira o padrão", () => {
    const s = parseSession(JSON.stringify({ version: 1, nodes: [], edges: [], viewport: "x" }))!;
    expect(s.viewport).toEqual({ x: 0, y: 0, zoom: 1 });
  });
});
