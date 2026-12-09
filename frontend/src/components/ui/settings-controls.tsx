// Ported from LearnHarness components/settings/controls.tsx (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
// Thin settings primitives: sections > groups > rows. Trimmed to what TailorAI uses.
import { useId, useState, type ComponentPropsWithRef, type ReactNode } from 'react';
import { ChevronDown } from 'lucide-react';
import { cn } from '@/lib/utils';

/** A section block: heading with a chevron toggle + collapsible content. Open state is kept per section id. */
export function SettingsSection({
  title,
  hint,
  children,
  testid,
  id,
}: {
  title: string;
  hint?: string;
  children: ReactNode;
  testid?: string;
  id?: string;
}) {
  const autoId = useId();
  const headingId = id ?? `${autoId}-h`;
  const panelId = `${headingId}-panel`;
  const storageKey = `settings-section-open:${headingId}`;
  const [open, setOpen] = useState(() => {
    try {
      return localStorage.getItem(storageKey) !== '0';
    } catch {
      return true;
    }
  });
  const toggle = () => {
    setOpen(!open);
    try {
      localStorage.setItem(storageKey, open ? '0' : '1');
    } catch {
      // storage unavailable: the state stays in memory only
    }
  };
  return (
    <section data-testid={testid} aria-labelledby={headingId} className="px-6 py-5">
      <h2 id={headingId} className="text-sm uppercase tracking-widest text-foreground">
        <button
          type="button"
          onClick={toggle}
          aria-expanded={open}
          aria-controls={panelId}
          className="flex w-full items-center justify-between gap-2 rounded-sm text-left uppercase tracking-widest focus-visible:outline focus-visible:outline-2 focus-visible:outline-ring"
        >
          <span>{title}</span>
          <ChevronDown aria-hidden className={cn('h-4 w-4 shrink-0 transition-transform', !open && '-rotate-90')} />
        </button>
      </h2>
      {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
      <div id={panelId} hidden={!open} className="mt-4 flex flex-col gap-3">
        {children}
      </div>
    </section>
  );
}

/** A labeled sub-group inside a section. */
export function SettingsGroup({ label, children, testid }: { label: string; children: ReactNode; testid?: string }) {
  return (
    <div data-testid={testid} className="mt-5 border-t border-border/60 pt-4 first:mt-0 first:border-t-0 first:pt-0">
      <p className="mb-2 text-xs uppercase tracking-widest text-muted-foreground">{label}</p>
      <div className="flex flex-col gap-2">{children}</div>
    </div>
  );
}

/** One label + one control. Label left (with optional muted hint), control right. */
export function SettingsRow({
  label,
  hint,
  children,
  testid,
  htmlFor,
}: {
  label: string;
  hint?: ReactNode;
  children: ReactNode;
  testid?: string;
  htmlFor?: string;
}) {
  return (
    <div data-testid={testid} className="flex items-center justify-between gap-4 py-1">
      <span className="min-w-0">
        {htmlFor ? (
          <label htmlFor={htmlFor} className="block font-prose text-(length:--lh-prose-size)">
            {label}
          </label>
        ) : (
          <span className="block font-prose text-(length:--lh-prose-size)">{label}</span>
        )}
        {hint && <span className="block text-xs text-muted-foreground/70">{hint}</span>}
      </span>
      {children}
    </div>
  );
}

export function SettingsSegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex rounded-lg border border-border/60 bg-muted/30 p-0.5">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={option.value === value}
          onClick={() => onChange(option.value)}
          className={cn(
            'h-8 rounded-md px-3 text-sm font-medium transition-colors',
            option.value === value ? 'bg-background text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** The on/off switch: a plain button in the switch role. */
export function Toggle({
  checked,
  disabled,
  onChange,
  label,
}: {
  checked: boolean;
  disabled?: boolean;
  onChange: (next: boolean) => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        'relative h-4.5 w-8 shrink-0 rounded-full border border-border transition-colors',
        checked ? 'bg-(--lh-accent)' : 'bg-muted',
        disabled && 'cursor-not-allowed',
      )}
    >
      <span
        className={cn(
          'absolute left-0 top-0.5 size-3 rounded-full transition-transform',
          checked ? 'translate-x-4 bg-foreground' : 'translate-x-0.5 bg-muted-foreground',
        )}
      />
    </button>
  );
}

/** A thin native select. */
export function ThinSelect({
  value,
  onChange,
  children,
  ariaLabel,
  id,
  disabled,
}: {
  value: string;
  onChange: (next: string) => void;
  children: ReactNode;
  ariaLabel?: string;
  id?: string;
  disabled?: boolean;
}) {
  return (
    <select
      id={id}
      value={value}
      aria-label={ariaLabel}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
      className={cn(
        'h-7 rounded-sm border border-border bg-background px-1.5 font-ui text-xs text-foreground outline-none',
        disabled && 'cursor-not-allowed',
      )}
    >
      {children}
    </select>
  );
}

/** The thin text field of the keys table. */
export function ThinInput({ className, ...props }: ComponentPropsWithRef<'input'>) {
  return (
    <input
      {...props}
      className={cn(
        'h-7 min-w-0 rounded-sm border border-border bg-background px-1.5 font-mono text-xs text-foreground outline-none placeholder:text-muted-foreground/60 focus:border-muted-foreground/50',
        className,
      )}
    />
  );
}

/** The quiet underlined action of the keys table ("Save", "Remove"). */
export function LinkButton({ className, tone = 'default', ...props }: ComponentPropsWithRef<'button'> & { tone?: 'default' | 'muted' | 'danger' }) {
  return (
    <button
      type="button"
      {...props}
      className={cn(
        'shrink-0 text-xs underline-offset-2 hover:underline disabled:text-muted-foreground/40 disabled:no-underline',
        tone === 'default' && 'text-foreground',
        tone === 'muted' && 'text-muted-foreground/70 hover:text-foreground',
        tone === 'danger' && 'text-muted-foreground/70 hover:text-error',
        className,
      )}
    />
  );
}
