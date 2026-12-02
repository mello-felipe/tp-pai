import {
  Background,
  Controls,
  MiniMap,
  Panel,
  ReactFlow,
  useReactFlow,
  type Connection,
  type Edge,
  type NodeTypes,
} from "@xyflow/react";
import { useMemo, type DragEvent } from "react";

import { DND_MIME } from "../lib/dnd";
import { createsCycle } from "../lib/graph";
import { loadSession, EMPTY_VIEWPORT } from "../lib/session";
import { edgeToLink, sameLink } from "../lib/payload";
import { useWorkflow } from "../store/workflow";
import { PseNodeView } from "./PseNodeView";

// Tipo próprio: o tipo "default" do React Flow aplica borda, largura e padding no invólucro.
const NODE_TYPES: NodeTypes = { pse: PseNodeView }; // ver PseNode em store/workflow.ts
const INITIAL_VIEWPORT = loadSession()?.viewport ?? EMPTY_VIEWPORT;

export function Canvas() {
  const { nodes, edges, rejectedLinks, onNodesChange, onEdgesChange, onConnect, addNode } = useWorkflow();
  const { screenToFlowPosition } = useReactFlow();
  const setViewport = useWorkflow((s) => s.setViewport);
  const running = useWorkflow((s) => s.running);
  const execute = useWorkflow((s) => s.execute);

  // Ligações recusadas pelo backend ficam em vermelho, com o motivo no tooltip.
  const shownEdges = useMemo(
    () =>
      edges.map((e) => {
        const rejected = rejectedLinks.find((r) => sameLink(r, edgeToLink(e)));
        return rejected ? { ...e, className: "rejected", label: rejected.error } : e;
      }),
    [edges, rejectedLinks],
  );

  // Recusa ligações que formariam ciclo (o backend também recusa).
  const isValidConnection = (conn: Connection | Edge) => !createsCycle(edges, conn);

  const onDragOver = (event: DragEvent) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
  };

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    const key = event.dataTransfer.getData(DND_MIME);
    if (key) addNode(key, screenToFlowPosition({ x: event.clientX, y: event.clientY }));
  };

  return (
    <div className="canvas" onDragOver={onDragOver} onDrop={onDrop}>
      <ReactFlow
        nodes={nodes}
        edges={shownEdges}
        nodeTypes={NODE_TYPES}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        isValidConnection={isValidConnection}
        deleteKeyCode={["Delete", "Backspace"]}
        defaultViewport={INITIAL_VIEWPORT} // sem fitView: o 1º bloco não dá zoom de 2x
        onMoveEnd={(_, viewport) => setViewport(viewport)}
      >
        <Background />
        <Controls />
        <MiniMap pannable zoomable />
        <Panel position="bottom-center">
          <button type="button" className="run-button" disabled={running} onClick={() => void execute()}>
            {running ? "Executando…" : "▶ Executar"}
          </button>
        </Panel>
      </ReactFlow>
    </div>
  );
}
