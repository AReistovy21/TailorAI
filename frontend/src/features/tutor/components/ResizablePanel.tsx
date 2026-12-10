// The one side panel shared by the plan, progress and report views: a dialog whose left edge can be dragged.
import { forwardRef, useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { useT } from '@/lib/i18n';
import { DEFAULT_WIDTH, MIN_WIDTH, clampWidth, isNarrow, loadWidth, maxWidth, saveWidth, widthForKey } from '../lib/panel-width';

interface ResizablePanelProps {
  label: string;
  onClose: () => void;
  children: ReactNode;
}

export const ResizablePanel = forwardRef<HTMLElement, ResizablePanelProps>(function ResizablePanel({ label, onClose, children }, ref) {
  const t = useT();
  const asideRef = useRef<HTMLElement | null>(null);
  const [narrow, setNarrow] = useState(() => isNarrow(window.innerWidth));
  const [width, setWidth] = useState(DEFAULT_WIDTH);
  const [max, setMax] = useState(() => maxWidth(window.innerWidth));
  const drag = useRef<{ startX: number; startW: number; w: number; raf: number } | null>(null);

  const container = () => asideRef.current?.parentElement?.clientWidth ?? window.innerWidth;
  const apply = (w: number) => asideRef.current?.style.setProperty('--panel-w', `${w}px`);

  const commit = useCallback((w: number) => {
    const next = clampWidth(w, window.innerWidth, container());
    apply(next);
    setWidth(next);
    saveWidth(localStorage, next);
  }, []);

  // load the saved width once and keep it inside the limits when the window changes
  useEffect(() => {
    const sync = () => {
      const vw = window.innerWidth;
      setNarrow(isNarrow(vw));
      setMax(maxWidth(vw, container()));
      const next = loadWidth(localStorage, vw, container());
      setWidth(next);
      apply(next);
    };
    sync();
    window.addEventListener('resize', sync);
    return () => window.removeEventListener('resize', sync);
  }, []);

  const setRefs = (node: HTMLElement | null) => {
    asideRef.current = node;
    if (typeof ref === 'function') ref(node);
    else if (ref) ref.current = node;
  };

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { startX: e.clientX, startW: width, w: width, raf: 0 };
    document.body.style.userSelect = 'none';
  };
  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    d.w = clampWidth(d.startW + (d.startX - e.clientX), window.innerWidth, container());
    if (!d.raf) {
      d.raf = requestAnimationFrame(() => {
        d.raf = 0;
        apply(d.w);
      });
    }
  };
  const endDrag = () => {
    const d = drag.current;
    if (!d) return;
    cancelAnimationFrame(d.raf);
    drag.current = null;
    document.body.style.userSelect = '';
    commit(d.w);
  };

  return (
    <aside
      ref={setRefs}
      role="dialog"
      aria-label={label}
      tabIndex={-1}
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose();
      }}
      style={{ '--panel-w': `${width}px` } as React.CSSProperties}
      className="fixed inset-0 z-40 bg-background text-sm focus:outline-none md:relative md:inset-auto md:z-auto md:w-[var(--panel-w)] md:shrink-0 md:border-l"
    >
      {narrow ? null : (
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label={t.tutor.panelResize}
          aria-valuenow={width}
          aria-valuemin={MIN_WIDTH}
          aria-valuemax={max}
          tabIndex={0}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={endDrag}
          onPointerCancel={endDrag}
          onDoubleClick={() => commit(DEFAULT_WIDTH)}
          onKeyDown={(e) => {
            const next = widthForKey(e.key, e.shiftKey, width, window.innerWidth, container());
            if (next === null) return;
            e.preventDefault();
            e.stopPropagation();
            commit(next);
          }}
          className="group absolute inset-y-0 left-0 z-10 flex w-2 cursor-col-resize touch-none items-center justify-center focus-visible:outline-none"
        >
          <span className="h-10 w-1 rounded-full bg-border opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:bg-ring group-focus-visible:opacity-100" />
        </div>
      )}
      <div className="h-full overflow-y-auto p-4">{children}</div>
    </aside>
  );
});
