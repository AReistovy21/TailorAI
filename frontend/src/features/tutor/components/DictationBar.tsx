// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/dictation.tsx (DictationBar); see NOTICE.md.
// The dictation strip under the composer. The words come from our Web Speech hook (it-IT); the meter is a local microphone level.
import { useEffect, useRef, useState } from 'react';
import { MicIcon } from 'lucide-react';
import { Hint } from '@/components/ui/hint';
import { useT } from '@/lib/i18n';
import { useMicLevel } from '../hooks/useMicLevel';

export const METER_TICK_MS = 60;
export const METER_CELLS = 48;

/** RMS (0..1) to a 0..1 bar height: speech sits around 0.02-0.3. */
export function rmsToMeter(rms: number): number {
  return Math.min(1, Math.sqrt(Math.max(0, rms)) * 1.8);
}

export interface DictationControl {
  isSupported: boolean;
  isRecording: boolean;
  toggle: () => void;
}

export function DictationBar({ dictation, disabled = false }: { dictation: DictationControl; disabled?: boolean }) {
  const t = useT();
  const { isSupported, isRecording, toggle } = dictation;
  const levelRef = useMicLevel(isRecording);
  const [levels, setLevels] = useState<number[]>(() => new Array(METER_CELLS).fill(0));
  const [cellCount, setCellCount] = useState(METER_CELLS);
  const meterRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!isRecording) return;
    setLevels(new Array(METER_CELLS).fill(0));
    const id = setInterval(() => setLevels((ring) => [...ring.slice(1), rmsToMeter(levelRef.current)]), METER_TICK_MS);
    return () => clearInterval(id);
  }, [isRecording, levelRef]);

  useEffect(() => {
    if (!isRecording) return;
    const el = meterRef.current;
    if (!el) return;
    const fit = () => setCellCount(Math.max(8, Math.min(METER_CELLS, Math.floor(el.clientWidth / 4))));
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, [isRecording]);

  if (!isRecording) {
    const label = isSupported ? t.tutor.voiceStart : t.tutor.voiceUnsupported;
    return (
      <Hint label={label} side="top">
        <button
          type="button"
          onClick={toggle}
          disabled={disabled || !isSupported}
          aria-label={label}
          data-testid="dictation-toggle"
          className="flex h-7 w-full items-center justify-center gap-1.5 rounded-md border border-border/50 bg-card/50 text-xs text-muted-foreground/70 shadow-lg backdrop-blur transition-colors hover:border-border hover:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-40"
        >
          <MicIcon className="size-3.5" />
          <span className="max-w-full truncate">{t.tutor.dictate}</span>
        </button>
      </Hint>
    );
  }
  return (
    <div className="flex w-full min-w-0 items-center gap-2" data-testid="dictation-bar">
      <Hint label={t.tutor.voiceStop} side="top">
        <button
          type="button"
          onClick={toggle}
          aria-label={t.tutor.voiceStop}
          data-testid="dictation-toggle"
          className="flex h-7 shrink-0 items-center gap-1.5 rounded-md bg-destructive/10 px-2 text-xs font-medium text-destructive transition-colors hover:bg-destructive/20"
        >
          <MicIcon className="size-3.5" />
          {t.tutor.stopStreaming}
        </button>
      </Hint>
      <span className="size-1.5 shrink-0 animate-pulse rounded-full bg-destructive motion-reduce:animate-none" aria-hidden />
      <div ref={meterRef} className="flex h-4 min-w-0 flex-1 items-center gap-[2px]" data-testid="dictation-meter">
        {levels.slice(-cellCount).map((v, i) => (
          <span key={i} className="min-w-0 flex-1 rounded-full bg-foreground/40" style={{ height: `${2 + Math.round(v * 14)}px` }} />
        ))}
      </div>
    </div>
  );
}
