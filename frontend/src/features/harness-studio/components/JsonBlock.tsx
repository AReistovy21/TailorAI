import { useState } from 'react';
import { useT } from '@/lib/i18n';

const LIMIT = 1500;

// Read-only monospace JSON with a copy button; long payloads are cut until "show all".
export function JsonBlock({ label, value, empty }: { label: string; value: unknown; empty: string }) {
  const t = useT();
  const [all, setAll] = useState(false);
  const [copied, setCopied] = useState(false);
  const text = value === undefined ? '' : JSON.stringify(value, null, 2);
  const cut = !all && text.length > LIMIT;

  const copy = async () => {
    await navigator.clipboard?.writeText(text);
    setCopied(true);
  };

  return (
    <div className="min-w-0">
      <div className="flex items-center justify-between">
        <h4 className="text-[11px] font-semibold uppercase tracking-wider text-accent">{label}</h4>
        {text ? (
          <button type="button" onClick={() => void copy()} className="text-[11px] text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
            {copied ? t.studio.inspector.copied : t.studio.inspector.copy}
          </button>
        ) : null}
      </div>
      <pre aria-label={label} tabIndex={0} className="quant-glass-inset mt-1.5 max-h-56 overflow-auto whitespace-pre-wrap break-words p-3 font-mono text-[11px] text-ink">
        {text ? (cut ? `${text.slice(0, LIMIT)}…` : text) : <span className="text-faint">{empty}</span>}
      </pre>
      {cut ? (
        <button type="button" onClick={() => setAll(true)} className="mt-1 text-[11px] text-accent underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
          {t.studio.inspector.showAll}
        </button>
      ) : null}
    </div>
  );
}
