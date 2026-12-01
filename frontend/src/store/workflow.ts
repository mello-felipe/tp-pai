import {
  addEdge,
  applyEdgeChanges,
  applyNodeChanges,
  type Connection,
  type Edge,
  type Node,
  type OnConnect,
  type OnEdgesChange,
  type OnNodesChange,
  type Viewport,
  type XYPosition,
} from "@xyflow/react";
import { create } from "zustand";

import { runNode, runWorkflow } from "../api/client";
import { defaultValues } from "../lib/nodeTypes";
import { toPayload } from "../lib/payload";
import { EMPTY_VIEWPORT, loadSession, saveSession } from "../lib/session";
import type { NodeResult, NodeTypeSpec, ParamValue, RejectedLink, WorkflowResult } from "../types";

export type PseNodeData = {
  typeKey: string;
  values: Record<string, ParamValue>; // enviados ao backend
  fileNames?: Record<string, string>; // nome original dos PNGs enviados (só exibição)
};
export type PseNode = Node<PseNodeData, "pse">;

interface WorkflowState {
  types: Record<string, NodeTypeSpec>;
  nodes: PseNode[];
  edges: Edge[];
  results: Record<string, NodeResult>;
  rejectedLinks: RejectedLink[];
  viewport: Viewport;
  revision: number; // da última resposta aplicada do backend
  running: boolean; // há uma execução em andamento
  runError: string | null;
  setViewport: (viewport: Viewport) => void;
  setTypes: (types: NodeTypeSpec[]) => void;
  addNode: (typeKey: string, position: XYPosition) => void;
  setValue: (nodeId: string, name: string, value: ParamValue) => void;
  setFile: (nodeId: string, name: string, path: string, fileName: string) => void;
  setResults: (result: WorkflowResult) => void;
  setNodeResult: (nodeId: string, result: NodeResult) => void;
  /** Executa o fluxo inteiro, ou só o nó `nodeId` (e o que ele precisa e nunca rodou). */
  execute: (nodeId?: string) => Promise<void>;
  onNodesChange: OnNodesChange<PseNode>;
  onEdgesChange: OnEdgesChange;
  onConnect: OnConnect;
}

/** Novo nó com o valor trocado (sem mutar o original). */
export function withValue(node: PseNode, name: string, value: ParamValue): PseNode {
  return { ...node, data: { ...node.data, values: { ...node.data.values, [name]: value } } };
}

/** Novo nó com o PNG enviado: caminho no backend + nome original para exibir. */
export function withFile(node: PseNode, name: string, path: string, fileName: string): PseNode {
  const next = withValue(node, name, path);
  return { ...next, data: { ...next.data, fileNames: { ...node.data.fileNames, [name]: fileName } } };
}

/** Uma entrada aceita só uma ligação: a nova substitui a antiga. */
export function connectEdge(edges: Edge[], conn: Connection): Edge[] {
  const others = edges.filter(
    (e) => !(e.target === conn.target && e.targetHandle === conn.targetHandle),
  );
  return addEdge(conn, others);
}

const saved = loadSession(); // última sessão salva no navegador

export const useWorkflow = create<WorkflowState>((set, get) => ({
  types: {},
  nodes: saved?.nodes ?? [],
  edges: saved?.edges ?? [],
  results: {},
  rejectedLinks: [],
  viewport: saved?.viewport ?? EMPTY_VIEWPORT,
  revision: 0,
  running: false,
  runError: null,
  setViewport: (viewport) => set({ viewport }),
  setTypes: (types) => set({ types: Object.fromEntries(types.map((t) => [t.key, t])) }),
  addNode: (typeKey, position) => {
    const spec = get().types[typeKey];
    if (!spec) return;
    const node: PseNode = {
      id: crypto.randomUUID(),
      type: "pse",
      position,
      data: { typeKey, values: defaultValues(spec) },
    };
    set({ nodes: [...get().nodes, node] });
  },
  setValue: (nodeId, name, value) =>
    set({ nodes: get().nodes.map((n) => (n.id === nodeId ? withValue(n, name, value) : n)) }),
  setFile: (nodeId, name, path, fileName) =>
    set({ nodes: get().nodes.map((n) => (n.id === nodeId ? withFile(n, name, path, fileName) : n)) }),
  setResults: (result) => {
    if (result.revision < get().revision) return; // resposta atrasada: já há uma mais nova
    set({ results: result.nodes, rejectedLinks: result.rejected_links, revision: result.revision });
  },
  setNodeResult: (nodeId, result) => set({ results: { ...get().results, [nodeId]: result } }),
  execute: async (nodeId) => {
    const { nodes, edges } = get();
    const payload = toPayload(nodes, edges);
    set({ running: true, runError: null });
    try {
      get().setResults(await (nodeId ? runNode(nodeId, payload) : runWorkflow(payload)));
    } catch (e) {
      set({ runError: e instanceof Error ? e.message : "falha ao executar" });
    } finally {
      set({ running: false });
    }
  },
  onNodesChange: (changes) => set({ nodes: applyNodeChanges(changes, get().nodes) }),
  onEdgesChange: (changes) => set({ edges: applyEdgeChanges(changes, get().edges) }),
  onConnect: (conn) => set({ edges: connectEdge(get().edges, conn) }),
}));

// Salva a sessão a cada mudança de nós, ligações ou viewport (com debounce).
let saveTimer: ReturnType<typeof setTimeout> | undefined;
useWorkflow.subscribe((state, prev) => {
  if (state.nodes === prev.nodes && state.edges === prev.edges && state.viewport === prev.viewport) return;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(
    () => saveSession({ nodes: state.nodes, edges: state.edges, viewport: state.viewport }),
    300,
  );
});
