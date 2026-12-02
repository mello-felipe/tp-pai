import type { NodeResult } from "../types";

export type NodeStatus = "idle" | "ok" | "stale" | "error";

/** Estado de um nó para colorir a borda: erro > desatualizado > sucesso; nunca executado = idle. */
export function nodeStatus(result: NodeResult | undefined): NodeStatus {
  if (result?.error) return "error";
  if (!result?.ran) return "idle";
  return result.stale ? "stale" : "ok";
}
