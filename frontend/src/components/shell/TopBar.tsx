// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import type { ReactNode } from 'react';
import { SidebarToggle } from './SidebarToggle';

/** The one top bar: h-15 (matches the sidebar's mark band), one border line, toggle first. */
export function TopBar({ children }: { children?: ReactNode }) {
  return (
    <header className="flex h-15 shrink-0 select-none items-center gap-3 border-b border-border px-3">
      <SidebarToggle />
      {children}
    </header>
  );
}
