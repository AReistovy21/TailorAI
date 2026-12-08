// Derived from LearnHarness components/graph-view.tsx canvas wiring (AGPL-3.0, Amos
// Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { useEffect, useMemo, useRef } from 'react';
import { select } from 'd3-selection';
import { zoom, zoomIdentity, type ZoomBehavior } from 'd3-zoom';
import { useT } from '@/lib/i18n';
import type { ChainRead, NodeRead } from '../api';
import { drawGraph, pickNode, type GraphColors } from '../draw';
import { computeGeometry, reachableFrom } from '../force';
import { fitGraphView, fitZoomFor, ZOOM_MAX } from '../pan-zoom';

export interface GraphCanvasProps {
  nodes: NodeRead[];
  chains: ChainRead[];
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string | null) => void;
}

function readColors(el: HTMLElement): GraphColors {
  const css = getComputedStyle(el);
  const get = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
  return {
    node: get('--primary', '#e6e6e6'),
    edge: get('--muted-foreground', '#8d8d8d'),
    label: get('--foreground', '#e6e6e6'),
    selected: get('--lh-warning', '#facc15'),
  };
}

export function GraphCanvas({ nodes, chains, selectedNodeId, onSelectNode }: GraphCanvasProps) {
  const t = useT();
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const geometry = useMemo(() => computeGeometry(nodes, chains), [nodes, chains]);
  const labels = useMemo(() => new Map(nodes.map((n) => [n.id, n.text])), [nodes]);
  const view = useRef({ k: 1, x: 0, y: 0, fitK: 1 });
  const hover = useRef<string | null>(null);
  const live = useRef({ selectedNodeId, onSelectNode });
  live.current = { selectedNodeId, onSelectNode };
  const redraw = useRef<() => void>(() => {});

  useEffect(() => {
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!wrap || !canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let size = { w: 0, h: 0 };

    const paint = () => {
      const sel = live.current.selectedNodeId;
      const reachable = sel ? reachableFrom(sel, chains) : null;
      const dimmedChains = reachable
        ? new Set(chains.filter((c) => !reachable.has(c.conclusionId)).map((c) => c.id))
        : null;
      drawGraph(ctx, size.w, size.h, {
        geometry,
        labels,
        colors: readColors(wrap),
        ...view.current,
        selectedId: sel,
        hoverId: hover.current,
        reachable,
        dimmedChains,
      });
    };
    redraw.current = paint;

    const behavior: ZoomBehavior<HTMLCanvasElement, unknown> = zoom<HTMLCanvasElement, unknown>()
      .scaleExtent([0.02, ZOOM_MAX])
      .on('zoom', (event) => {
        view.current = { ...view.current, k: event.transform.k, x: event.transform.x, y: event.transform.y };
        paint();
      });
    const sel = select(canvas);
    sel.call(behavior);
    sel.on('dblclick.zoom', null);

    const fit = () => {
      const box = { w: geometry.width, h: geometry.height };
      const fitK = fitZoomFor(box, size);
      const v = fitGraphView(box, size, fitK);
      view.current = { ...v, k: v.zoom, fitK };
      behavior.scaleExtent([fitK, ZOOM_MAX]);
      sel.call(behavior.transform, zoomIdentity.translate(v.x, v.y).scale(v.zoom));
    };

    const resize = () => {
      const r = wrap.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      size = { w: r.width, h: r.height };
      canvas.width = Math.max(1, Math.round(r.width * dpr));
      canvas.height = Math.max(1, Math.round(r.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      fit();
    };
    resize();
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(resize);
    observer?.observe(wrap);

    const worldAt = (e: MouseEvent) => {
      const r = canvas.getBoundingClientRect();
      const { k, x, y } = view.current;
      return { wx: (e.clientX - r.left - x) / k, wy: (e.clientY - r.top - y) / k };
    };
    const onMove = (e: MouseEvent) => {
      const { wx, wy } = worldAt(e);
      const id = pickNode(geometry, wx, wy, view.current.k);
      if (id !== hover.current) {
        hover.current = id;
        canvas.style.cursor = id ? 'pointer' : 'grab';
        paint();
      }
    };
    const onClick = (e: MouseEvent) => {
      const { wx, wy } = worldAt(e);
      live.current.onSelectNode(pickNode(geometry, wx, wy, view.current.k));
    };
    canvas.addEventListener('mousemove', onMove);
    canvas.addEventListener('click', onClick);
    return () => {
      observer?.disconnect();
      canvas.removeEventListener('mousemove', onMove);
      canvas.removeEventListener('click', onClick);
      sel.on('.zoom', null);
    };
  }, [geometry, labels, chains]);

  useEffect(() => {
    redraw.current();
  }, [selectedNodeId]);

  return (
    <div ref={wrapRef} className="relative h-full w-full">
      <canvas
        ref={canvasRef}
        role="img"
        aria-label={t.graph.graphAriaLabel}
        className="block h-full w-full cursor-grab touch-none"
      />
    </div>
  );
}
