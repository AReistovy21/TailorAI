import { useId, useMemo, useState } from 'react';
import { cn } from '@/lib/utils';

export interface ComboOption {
  value: string;
  label: string;
  hint?: string;
}

export interface ComboboxProps {
  label: string;
  placeholder: string;
  emptyText: string;
  options: ComboOption[];
  value: string;
  onChange: (value: string) => void;
  invalid?: boolean;
}

const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

// Searchable single-choice list (ARIA 1.2 combobox with a listbox popup). Escape closes the list first.
export function Combobox({ label, placeholder, emptyText, options, value, onChange, invalid }: ComboboxProps) {
  const id = useId();
  const listId = `${id}-list`;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState<string | null>(null);
  const [active, setActive] = useState(0);

  const selected = options.find((o) => o.value === value);
  const text = query ?? selected?.label ?? '';
  const shown = useMemo(() => {
    const q = (query ?? '').trim().toLowerCase();
    return q ? options.filter((o) => o.label.toLowerCase().includes(q)) : options;
  }, [options, query]);

  const pick = (option: ComboOption) => {
    onChange(option.value);
    setQuery(null);
    setOpen(false);
  };

  return (
    <div className="relative">
      <label htmlFor={id} className="text-xs font-semibold text-accent">
        {label}
      </label>
      <input
        id={id}
        role="combobox"
        type="text"
        autoComplete="off"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={open && shown[active] ? `${id}-${active}` : undefined}
        aria-invalid={invalid ? 'true' : undefined}
        placeholder={placeholder}
        value={text}
        className={cn(FIELD, invalid && 'border-rose-400')}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onBlur={() => {
          setOpen(false);
          setQuery(null);
        }}
        onChange={(e) => {
          setQuery(e.target.value);
          setActive(0);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setOpen(true);
            setActive((a) => Math.min(a + 1, shown.length - 1));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setActive((a) => Math.max(a - 1, 0));
          } else if (e.key === 'Enter' && open && shown[active]) {
            e.preventDefault();
            pick(shown[active]);
          } else if (e.key === 'Escape' && open) {
            e.preventDefault();
            e.stopPropagation();
            setOpen(false);
          }
        }}
      />
      <ul
        id={listId}
        role="listbox"
        aria-label={label}
        hidden={!open}
        className="absolute z-30 mt-1 max-h-48 w-full overflow-y-auto rounded-xl border border-white/15 bg-slate-900 p-1 text-xs shadow-2xl"
      >
        {shown.length === 0 ? <li className="px-3 py-2 text-muted">{emptyText}</li> : null}
        {shown.map((o, i) => (
          <li
            key={o.value}
            id={`${id}-${i}`}
            role="option"
            aria-selected={o.value === value}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => pick(o)}
            className={cn('cursor-pointer rounded-lg px-3 py-2 text-ink hover:bg-white/10', i === active && 'bg-white/10')}
          >
            {o.label}
            {o.hint ? <span className="ml-2 text-muted">{o.hint}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
