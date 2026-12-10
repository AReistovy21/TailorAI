import { useState } from 'react';
import { ChevronDown, ChevronUp, Clock } from 'lucide-react';
import { useT } from '@/lib/i18n';
import { formatTimeInput, isValidTime, shiftTime } from '../lib';

const BTN = 'rounded p-0.5 text-muted-foreground hover:bg-accent hover:text-foreground focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring';

/** A text field that formats digits as HH:MM, plus a small popover with hour and minute steppers (no native picker). */
export function TimeField({ value, onChange, className }: { value: string; onChange: (v: string) => void; className: string }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const invalid = value !== '' && !isValidTime(value);
  const [h, m] = isValidTime(value) ? value.split(':') : ['--', '--'];
  const stepper = (label: string, text: string, step: number) => (
    <div className="flex flex-col items-center">
      <button type="button" aria-label={`${label} +`} onClick={() => onChange(shiftTime(value, step))} className={BTN}><ChevronUp aria-hidden className="size-4" /></button>
      <span className="w-8 text-center text-sm tabular-nums">{text}</span>
      <button type="button" aria-label={`${label} −`} onClick={() => onChange(shiftTime(value, -step))} className={BTN}><ChevronDown aria-hidden className="size-4" /></button>
    </div>
  );
  return (
    <div className="relative">
      <input
        inputMode="numeric"
        placeholder="HH:MM"
        maxLength={5}
        value={value}
        aria-invalid={invalid}
        onChange={(e) => onChange(formatTimeInput(e.target.value))}
        className={`${className} pr-8 tabular-nums ${invalid ? 'border-error' : ''}`}
      />
      <button type="button" aria-label={t.study.eventTimePicker} aria-expanded={open} onClick={() => setOpen((v) => !v)} className={`${BTN} absolute right-1.5 top-1/2 -translate-y-1/2`}>
        <Clock aria-hidden className="size-4" />
      </button>
      {open ? (
        <div className="absolute right-0 z-10 mt-1 flex items-center gap-1 rounded-xl border bg-card p-2 shadow-xl">
          {stepper(t.study.eventHour, h!, 60)}
          <span aria-hidden>:</span>
          {stepper(t.study.eventMinute, m!, 5)}
          <button type="button" onClick={() => setOpen(false)} className="ml-2 rounded-lg border px-2 py-1 text-xs hover:bg-accent">{t.study.eventTimeDone}</button>
        </div>
      ) : null}
    </div>
  );
}
