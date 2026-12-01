import type { Edge, Viewport } from "@xyflow/react";

import type { PseNode } from "../store/workflow";

export const SESSION_KEY = "pse-image:session";
const VERSION = 1;

export type Session = { nodes: PseNode[]; edges: Edge[]; viewport: Viewport };

export const EMPTY_VIEWPORT: Viewport = { x: 0, y: 0, zoom: 1 };

/** Guarda só o essencial (sem seleção/medidas do React Flow). */
export function serializeSession(session: Session): string {
  const nodes = session.nodes.map((n) => ({ id: n.id, type: n.type, position: n.position, data: n.data }));
  const edges = session.edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    sourceHandle: e.sourceHandle,
    targetHandle: e.targetHandle,
  }));
  return JSON.stringify({ version: VERSION, nodes, edges, viewport: session.viewport });
}

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/** Lê a sessão salva; devolve null se estiver ausente, corrompida ou de outra versão. */
export function parseSession(raw: string | null): Session | null {
  if (!raw) return null;
  try {
    const d = JSON.parse(raw);
    if (d?.version !== VERSION || !Array.isArray(d.nodes) || !Array.isArray(d.edges)) return null;
    const nodesOk = d.nodes.every(
      (n: PseNode) =>
        typeof n?.id === "string" && isNum(n.position?.x) && isNum(n.position?.y) &&
        typeof n.data?.typeKey === "string" && typeof n.data.values === "object",
    );
    const edgesOk = d.edges.every(
      (e: Edge) => typeof e?.id === "string" && typeof e.source === "string" && typeof e.target === "string",
    );
    if (!nodesOk || !edgesOk) return null;
    const v = d.viewport;
    const viewport = isNum(v?.x) && isNum(v?.y) && isNum(v?.zoom) ? v : EMPTY_VIEWPORT;
    return { nodes: d.nodes, edges: d.edges, viewport };
  } catch {
    return null;
  }
}

export function loadSession(): Session | null {
  try {
    return parseSession(localStorage.getItem(SESSION_KEY));
  } catch {
    return null;
  }
}

export function saveSession(session: Session): void {
  try {
    localStorage.setItem(SESSION_KEY, serializeSession(session));
  } catch {
    // armazenamento cheio ou bloqueado: a sessão simplesmente não é salva
  }
}
