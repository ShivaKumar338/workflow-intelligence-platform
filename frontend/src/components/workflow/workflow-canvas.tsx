"use client";

import "@xyflow/react/dist/style.css";

import {
  Background,
  BackgroundVariant,
  Controls,
  Edge,
  Handle,
  MiniMap,
  Node,
  NodeProps,
  NodeTypes,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
} from "@xyflow/react";
import { motion } from "framer-motion";
import { memo, useCallback, useEffect, useMemo } from "react";

function statusStyles(status: string) {
  switch (status) {
    case "approved":
      return "border-emerald-500/60 bg-emerald-500/15 text-emerald-50 shadow-emerald-500/10";
    case "awaiting_approval":
      return "border-amber-400/50 bg-amber-500/10 text-amber-100";
    case "in_progress":
      return "border-sky-400/70 bg-sky-500/15 text-sky-50 shadow-lg shadow-sky-500/30";
    case "rejected":
      return "border-rose-400/50 bg-rose-500/10 text-rose-100";
    case "blocked":
      return "border-rose-500/80 bg-rose-950/55 text-rose-100 ring-1 ring-rose-500/40";
    case "locked":
      return "border-slate-600 bg-slate-900/70 text-slate-400";
    default:
      return "border-indigo-400/40 bg-indigo-500/10 text-indigo-100";
  }
}

const StageNode = memo(function StageNode({ data }: NodeProps) {
  const st = data.status as string;
  const pulse = st === "in_progress" ? "animate-pulse" : "";
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className={`relative min-w-[200px] rounded-2xl border-2 px-4 py-3 shadow-lg backdrop-blur-xl transition-colors duration-300 ${statusStyles(st)} ${pulse} ${data.delayed ? "ring-2 ring-rose-400/80 ring-offset-2 ring-offset-slate-950" : ""}`}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!h-2 !w-2 !border-0 !bg-indigo-400"
      />
      <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-400">
        {st.replaceAll("_", " ")}
      </div>
      <div className="mt-1 text-sm font-semibold tracking-tight text-white">
        {data.label as string}
      </div>
      <Handle
        type="source"
        position={Position.Bottom}
        className="!h-2 !w-2 !border-0 !bg-violet-400"
      />
    </motion.div>
  );
});

const nodeTypes: NodeTypes = {
  stage: StageNode as never,
};

type GraphPayload = {
  nodes: Array<{
    id: string;
    label: string;
    status: string;
    position: { x: number; y: number };
  }>;
  edges: Array<{ id: string; source: string; target: string }>;
  delayed_task_ids: string[];
};

export function WorkflowCanvas({
  graph,
  onNodeClick,
}: {
  graph: GraphPayload;
  onNodeClick?: (id: string) => void;
}) {
  const initialNodes: Node[] = useMemo(
    () =>
      graph.nodes.map((n) => ({
        id: n.id,
        type: "stage",
        position: n.position,
        data: {
          label: n.label,
          status: n.status,
          delayed: graph.delayed_task_ids?.length > 0,
        },
      })),
    [graph]
  );

  const initialEdges: Edge[] = useMemo(
    () =>
      graph.edges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        animated: true,
        style: { stroke: "#818cf8", strokeWidth: 2 },
      })),
    [graph.edges]
  );

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(initialNodes);
    setEdges(initialEdges);
  }, [graph, initialEdges, initialNodes, setEdges, setNodes]);

  const onNodeClickCb = useCallback(
    (_: unknown, node: Node) => {
      onNodeClick?.(node.id);
    },
    [onNodeClick]
  );

  return (
    <div className="h-[560px] w-full rounded-2xl border border-white/10 bg-slate-950/40">
      <ReactFlowProvider>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          fitView
          minZoom={0.4}
          maxZoom={1.4}
          onNodeClick={onNodeClickCb}
          proOptions={{ hideAttribution: true }}
          defaultEdgeOptions={{
            animated: true,
            style: { stroke: "#6366f1", strokeWidth: 2 },
          }}
        >
          <Background
            variant={BackgroundVariant.Dots}
            gap={20}
            size={1}
            color="#334155"
          />
          <MiniMap
            className="!rounded-lg !border !border-white/10 !bg-slate-900/80"
            nodeColor={(n) => {
              const st = (n.data?.status as string) || "";
              if (st === "approved") return "#10b981";
              if (st === "in_progress") return "#38bdf8";
              if (st === "blocked" || st === "rejected") return "#f43f5e";
              return "#6366f1";
            }}
          />
          <Controls className="!rounded-lg !border !border-white/10 !bg-slate-900/90 !text-slate-200" />
        </ReactFlow>
      </ReactFlowProvider>
    </div>
  );
}
