import type { KeyboardEvent } from 'react';
import { useT } from '@/lib/i18n';
import type { ChainRead, NodeRead } from '../api';
import { computeLayeredLayout, NODE_HEIGHT, NODE_WIDTH } from '../layout';

export interface GraphCanvasProps {
  nodes: NodeRead[];
  chains: ChainRead[];
  selectedNodeId: string | null;
  selectedChainId: string | null;
  onSelectNode: (node: NodeRead) => void;
  onSelectChain: (chain: ChainRead) => void;
}

function handleActivateKey(
  event: KeyboardEvent<SVGGElement>,
  action: () => void,
) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault();
    action();
  }
}

export function GraphCanvas({
  nodes,
  chains,
  selectedNodeId,
  selectedChainId,
  onSelectNode,
  onSelectChain,
}: GraphCanvasProps) {
  const t = useT();
  const layout = computeLayeredLayout(nodes, chains);

  return (
    <div
      role="region"
      aria-label={t.graph.graphAriaLabel}
      className="overflow-x-auto rounded-panel border border-border bg-page p-2"
    >
      <svg
        width={layout.width}
        height={layout.height}
        viewBox={`0 0 ${layout.width} ${layout.height}`}
        className="block min-w-full"
      >
        <defs>
          <marker
            id="graph-arrow-idle"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569" />
          </marker>
          <marker
            id="graph-arrow-active"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#38BDF8" />
          </marker>
        </defs>

        {layout.edges.map((edge) => {
          const isEdgeActive =
            selectedChainId === edge.chain.id ||
            selectedNodeId === edge.premiseId ||
            selectedNodeId === edge.conclusionId;
          return (
            <g
              key={edge.id}
              role="button"
              tabIndex={0}
              aria-label={`${t.graph.edgeAriaPrefix}: ${edge.chain.justification}`}
              onClick={() => onSelectChain(edge.chain)}
              onMouseEnter={() => onSelectChain(edge.chain)}
              onKeyDown={(event) => handleActivateKey(event, () => onSelectChain(edge.chain))}
              className="cursor-pointer focus:outline-none"
            >
              <title>{edge.chain.justification}</title>
              <path
                d={edge.path}
                fill="none"
                stroke="transparent"
                strokeWidth={14}
              />
              <path
                d={edge.path}
                fill="none"
                stroke={isEdgeActive ? '#38BDF8' : '#475569'}
                strokeWidth={isEdgeActive ? 2.5 : 1.5}
                markerEnd={isEdgeActive ? 'url(#graph-arrow-active)' : 'url(#graph-arrow-idle)'}
              />
            </g>
          );
        })}

        {layout.nodes.map(({ node, x, y }) => {
          const isSelected = selectedNodeId === node.id;
          return (
            <g
              key={node.id}
              role="button"
              tabIndex={0}
              aria-label={`${t.graph.nodeAriaPrefix}: ${node.text}`}
              aria-pressed={isSelected}
              onClick={() => onSelectNode(node)}
              onKeyDown={(event) => handleActivateKey(event, () => onSelectNode(node))}
              className="cursor-pointer focus:outline-none"
            >
              <rect
                x={x}
                y={y}
                width={NODE_WIDTH}
                height={NODE_HEIGHT}
                rx={12}
                fill="#181a20"
                stroke={isSelected ? '#38BDF8' : '#262932'}
                strokeWidth={isSelected ? 2 : 1}
              />
              <foreignObject x={x + 10} y={y + 8} width={NODE_WIDTH - 20} height={NODE_HEIGHT - 16}>
                <div className="flex h-full items-center text-[12px] leading-snug text-ink">
                  <p className="line-clamp-3 break-words">{node.text}</p>
                </div>
              </foreignObject>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
