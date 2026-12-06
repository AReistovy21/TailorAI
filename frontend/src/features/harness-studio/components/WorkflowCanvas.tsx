import { Background, Controls, type Edge, type OnConnect, type OnEdgesChange, type OnNodesChange, ReactFlow, useNodesInitialized, useReactFlow } from '@xyflow/react';
import { useEffect, useRef } from 'react';
import '@xyflow/react/dist/style.css';
import { useT } from '@/lib/i18n';
import { STUDIO_NODE, type StudioFlowNode } from '../graph';
import { StudioNode } from './StudioNode';

// Defined outside the component: React Flow re-mounts every node when this object changes.
const NODE_TYPES = { [STUDIO_NODE]: StudioNode };
const FIT = { padding: '10%', maxZoom: 1 } as const; // a number would be pixels
const DELETE_KEYS = ['Backspace', 'Delete'];
const EDGE_STYLE = { stroke: 'var(--color-accent)', strokeWidth: 1.5 };

export interface WorkflowCanvasProps {
  nodes: StudioFlowNode[];
  edges: Edge[];
  onNodesChange: OnNodesChange<StudioFlowNode>;
  onEdgesChange: OnEdgesChange;
  onConnect: OnConnect;
}

// The `fitView` prop measures before the nodes have their real size; fit once they do.
function FitOnLoad() {
  const initialized = useNodesInitialized();
  const { fitView } = useReactFlow();
  const done = useRef(false);
  useEffect(() => {
    if (!initialized || done.current) return;
    done.current = true;
    void fitView(FIT);
  }, [initialized, fitView]);
  return null;
}

export function WorkflowCanvas({ nodes, edges, onNodesChange, onEdgesChange, onConnect }: WorkflowCanvasProps) {
  const t = useT();
  return (
    <div role="region" aria-label={t.studio.workspace.canvasLabel} className="quant-glass-panel h-[640px] overflow-hidden rounded-[28px]">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        deleteKeyCode={DELETE_KEYS}
        defaultEdgeOptions={{ style: EDGE_STYLE }}
        className="dark !bg-transparent"
        fitView
        fitViewOptions={FIT}
      >
        <Background gap={24} />
        <Controls showInteractive={false} />
        <FitOnLoad />
      </ReactFlow>
    </div>
  );
}
