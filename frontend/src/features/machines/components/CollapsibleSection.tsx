import { ChevronDown } from 'lucide-react';
import { useId, useState } from 'react';
import type { ReactNode } from 'react';

interface CollapsibleSectionProps {
  headingId: string;
  heading: string;
  subtitle: string;
  actions?: ReactNode;
  children: ReactNode;
}

// The body is hidden, not unmounted, so forms and lists keep their state while closed.
export function CollapsibleSection({
  headingId,
  heading,
  subtitle,
  actions,
  children,
}: CollapsibleSectionProps) {
  const [isOpen, setIsOpen] = useState(true);
  const bodyId = useId();

  return (
    <section aria-labelledby={headingId} className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id={headingId} className="text-balance text-lg font-semibold tracking-tight text-ink">
            <button
              type="button"
              aria-expanded={isOpen}
              aria-controls={bodyId}
              onClick={() => setIsOpen((open) => !open)}
              className="inline-flex items-center gap-2 rounded-control text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <ChevronDown
                className={`h-4 w-4 shrink-0 text-muted transition-transform ${
                  isOpen ? '' : '-rotate-90'
                }`}
                aria-hidden="true"
              />
              <span>{heading}</span>
            </button>
          </h2>
          <p className="mt-0.5 text-sm text-muted">{subtitle}</p>
        </div>
        {actions}
      </div>
      <div id={bodyId} hidden={!isOpen} className="space-y-4">
        {children}
      </div>
    </section>
  );
}
