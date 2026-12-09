import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { clampMenuPosition } from '../dnd';

export interface MenuEntry {
  id: string;
  label: string;
  danger?: boolean;
}

/** Right-click menu: arrows move, Enter picks, Esc and outside click close; focus goes back to the opener. */
export function ContextMenu({ x, y, label, items, onPick, onClose }: {
  x: number;
  y: number;
  label: string;
  items: MenuEntry[];
  onPick: (id: string) => void;
  onClose: () => void;
}) {
  const ref = useRef<HTMLUListElement>(null);
  const opener = useRef<Element | null>(document.activeElement);
  const [pos, setPos] = useState({ x, y });

  useLayoutEffect(() => {
    const r = ref.current?.getBoundingClientRect();
    if (r) setPos(clampMenuPosition(x, y, r.width, r.height, window.innerWidth, window.innerHeight));
    ref.current?.querySelector<HTMLElement>('[role=menuitem]')?.focus();
  }, [x, y]);

  useEffect(() => {
    const away = (e: Event) => !ref.current?.contains(e.target as Node) && onClose();
    document.addEventListener('pointerdown', away);
    window.addEventListener('blur', onClose);
    window.addEventListener('resize', onClose);
    return () => {
      document.removeEventListener('pointerdown', away);
      window.removeEventListener('blur', onClose);
      window.removeEventListener('resize', onClose);
      if (opener.current instanceof HTMLElement) opener.current.focus();
    };
  }, [onClose]);

  const onKeyDown = (e: React.KeyboardEvent) => {
    const els = Array.from(ref.current?.querySelectorAll<HTMLElement>('[role=menuitem]') ?? []);
    const i = els.indexOf(document.activeElement as HTMLElement);
    const go = (n: number) => { e.preventDefault(); els[(n + els.length) % els.length]?.focus(); };
    if (e.key === 'ArrowDown') go(i + 1);
    else if (e.key === 'ArrowUp') go(i - 1);
    else if (e.key === 'Home') go(0);
    else if (e.key === 'End') go(els.length - 1);
    else if (e.key === 'Escape' || e.key === 'Tab') { e.preventDefault(); onClose(); }
  };

  return (
    <ul
      ref={ref}
      role="menu"
      aria-label={label}
      onKeyDown={onKeyDown}
      style={{ left: pos.x, top: pos.y }}
      className="fixed z-50 min-w-44 rounded-lg border border-border bg-popover/90 p-1 text-sm shadow-lg backdrop-blur-md"
    >
      {items.map((it) => (
        <li key={it.id} role="none">
          <button
            type="button"
            role="menuitem"
            tabIndex={-1}
            onClick={() => onPick(it.id)}
            className={`w-full rounded-md px-3 py-1.5 text-left outline-none hover:bg-accent focus-visible:bg-accent ${it.danger ? 'text-error' : ''}`}
          >
            {it.label}
          </button>
        </li>
      ))}
    </ul>
  );
}
