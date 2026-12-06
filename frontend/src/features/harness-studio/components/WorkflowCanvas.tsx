import { Background, Controls, type Edge, type OnConnect, type OnEdgesChange, type OnNodesChange, ReactFlow } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { useT } from '@/lib/i18n';
import { STUDIO_NODE, type StudioFlowNode } from '../graph';
import { StudioNode } from './StudioNode';

// Defined outside the component: React Flow re-mounts every node when this object changes.
const NODE_TYPES = { [STUDIO_NODE]: StudioNode };
const DELETE_KEYS = ['Backspace', 'Delete'];
const EDGE_STYLE = { stroke: 'var(--color-accent)', strokeWidth: 1.5 };

export interface WorkflowCanvasProps {
  nodes: StudioFlowNode[];
  edges: Edge[];
  onNodesChange: OnNodesChange<StudioFlowNode>;
  onEdgesChange: OnEdgesChange;
  onConnect: OnConnect;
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
        fitViewOptions={{ padding: 0.3, maxZoom: 1 }}
      >
        <Background gap={24} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
