import { useCallback, useEffect, useRef, useState, type PointerEvent } from 'react';
import { Button } from '@/components/ui/button';
import { Notice } from '@/components/ui/page-kit';
import { logSession } from '@/features/study/api';
import { useT } from '@/lib/i18n';
import { reviewCard, type Flashcard, type Grade } from '../api';
import { keyToGrade, SWIPE_GRADE_PX, SWIPE_TINT_PX, swipeGrade } from '../lib';

// Inline styles: the global `* { border-color }` rule in index.css beats Tailwind's border utilities.
const GRADE_STYLE: Record<Grade, { borderColor: string; boxShadow: string }> = {
  good: { borderColor: '#22c55e', boxShadow: '0 0 28px rgba(34,197,94,0.45)' },
  again: { borderColor: '#ef4444', boxShadow: '0 0 28px rgba(239,68,68,0.45)' },
  hard: { borderColor: '#facc15', boxShadow: '0 0 28px rgba(250,204,21,0.45)' },
  easy: { borderColor: 'var(--color-border)', boxShadow: 'none' },
};
const FLY_MS = 200;
const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/** One card at a time: flip (click or Space), then grade (buttons or 1-4). Logs a study session at the end for an area deck. */
export function StudyMode({ cards, areaFolderId, onExit }: { cards: Flashcard[]; areaFolderId: string | null; onExit: () => void }) {
  const t = useT();
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [drag, setDrag] = useState<{ dx: number; dy: number } | null>(null);
  const [leaving, setLeaving] = useState<Grade | null>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const moved = useRef(false);
  const done = index >= cards.length;
  const card = cards[index];

  const grade = useCallback(
    async (g: Grade) => {
      if (!card || busy) return;
      setBusy(true);
      setError(false);
      try {
        await reviewCard(card.id, g);
        setFlipped(false);
        setIndex((i) => i + 1);
      } catch {
        setError(true);
      } finally {
        setLeaving(null);
        setDrag(null);
        setBusy(false);
      }
    },
    [card, busy],
  );

  const onPointerDown = (e: PointerEvent<HTMLButtonElement>) => {
    if (busy || leaving) return;
    start.current = { x: e.clientX, y: e.clientY };
    moved.current = false;
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e: PointerEvent<HTMLButtonElement>) => {
    if (!start.current) return;
    const dx = e.clientX - start.current.x;
    const dy = e.clientY - start.current.y;
    if (Math.hypot(dx, dy) >= 5) moved.current = true;
    if (moved.current) setDrag({ dx, dy });
  };
  const onPointerUp = () => {
    const d = drag;
    start.current = null;
    const g = d ? swipeGrade(d.dx, d.dy, SWIPE_GRADE_PX) : null;
    if (!g) {
      setDrag(null);
      return;
    }
    if (prefersReducedMotion()) {
      void grade(g);
      return;
    }
    setLeaving(g);
    window.setTimeout(() => void grade(g), FLY_MS);
  };

  useEffect(() => {
    if (done) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
      if (e.key === ' ') {
        e.preventDefault();
        setFlipped((f) => !f);
      } else if (flipped) {
        const g = keyToGrade(e.key);
        if (g) void grade(g);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [done, flipped, grade]);

  useEffect(() => {
    if (done && cards.length > 0 && areaFolderId) void logSession(areaFolderId, 'manual', t.flashcards.sessionLabel).catch(() => undefined);
  }, [done, cards.length, areaFolderId, t]);

  if (done || !card) {
    return (
      <div className="space-y-4 py-10 text-center">
        <p className="font-title text-xl">{t.flashcards.finished}</p>
        <p className="text-sm text-muted-foreground">{t.flashcards.reviewed.replace('{n}', String(cards.length))}</p>
        <Button onClick={onExit}>{t.flashcards.backToDecks}</Button>
      </div>
    );
  }

  const labels: [Grade, string][] = [
    ['again', t.flashcards.again],
    ['hard', t.flashcards.hard],
    ['good', t.flashcards.good],
    ['easy', t.flashcards.easy],
  ];
  const reduced = prefersReducedMotion();
  const dragging = drag !== null && !leaving;
  const tint = leaving ?? (drag ? swipeGrade(drag.dx, drag.dy, SWIPE_TINT_PX) : null);
  const fly: Record<Grade, [number, number]> = { good: [700, 0], again: [-700, 0], hard: [0, -700], easy: [0, 0] };
  const [fx, fy] = leaving ? fly[leaving] : drag ? [drag.dx, drag.dy] : [0, 0];
  const cardTransform = fx || fy ? `translate(${fx}px, ${fy}px) rotate(${(fx / 20).toFixed(1)}deg)` : undefined;
  return (
    <div className="mx-auto max-w-xl space-y-4">
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <Button variant="ghost" size="sm" onClick={onExit}>{t.flashcards.exit}</Button>
        <span className="tabular-nums" aria-live="polite">{index + 1} / {cards.length}</span>
      </div>
      <button
        key={card.id}
        type="button"
        onClick={() => {
          if (moved.current) {
            moved.current = false;
            return;
          }
          setFlipped((f) => !f);
        }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={() => {
          start.current = null;
          setDrag(null);
        }}
        aria-label={flipped ? t.flashcards.showFront : t.flashcards.showBack}
        style={{ ...(tint ? GRADE_STYLE[tint] : undefined), transform: cardTransform, transition: dragging ? 'none' : reduced ? undefined : `transform ${FLY_MS}ms ease-out` }}
        className={`relative mx-auto flex aspect-[5/7] w-full max-w-[22rem] touch-none select-none flex-col items-center justify-center gap-3 whitespace-pre-wrap rounded-3xl border-2 bg-card p-6 text-center shadow-md focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring`}
      >
        {tint ? <span className="absolute top-4 rounded-full bg-background/80 px-3 py-1 text-sm font-medium">{labels.find(([g]) => g === tint)?.[1]}</span> : null}
        <span className="text-xs uppercase tracking-wide text-muted-foreground">{flipped ? t.flashcards.back : t.flashcards.front}</span>
        <span className="text-lg">{flipped ? card.back : card.front}</span>
        {flipped ? null : <span className="text-xs text-muted-foreground">{t.flashcards.flipHint}</span>}
      </button>
      {flipped ? (
        <div className="grid grid-cols-4 gap-2">
          {labels.map(([g, label], i) => (
            <Button key={g} variant="outline" disabled={busy} onClick={() => void grade(g)}>
              {label} <kbd className="text-xs text-muted-foreground">{i + 1}</kbd>
            </Button>
          ))}
        </div>
      ) : null}
      {error ? <Notice>{t.flashcards.reviewError}</Notice> : null}
    </div>
  );
}
