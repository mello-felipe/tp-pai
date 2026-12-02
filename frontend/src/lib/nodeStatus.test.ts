import { describe, expect, it } from "vitest";

import type { NodeResult } from "../types";
import { nodeStatus } from "./nodeStatus";

const result = (over: Partial<NodeResult>): NodeResult => ({
  error: null,
  status: "",
  outputs: {},
  preview: null,
  stale: false,
  ran: true,
  ...over,
});

describe("nodeStatus", () => {
  it("sem resultado ou nunca executado: idle", () => {
    expect(nodeStatus(undefined)).toBe("idle");
    expect(nodeStatus(result({ ran: false, stale: true }))).toBe("idle");
  });

  it("executado e em dia: ok", () => {
    expect(nodeStatus(result({}))).toBe("ok");
  });

  it("executado e desatualizado: stale", () => {
    expect(nodeStatus(result({ stale: true }))).toBe("stale");
  });

  it("erro vence desatualizado", () => {
    expect(nodeStatus(result({ error: "x", stale: true }))).toBe("error");
  });
});
