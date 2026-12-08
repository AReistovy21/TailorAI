// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { PanelLeftOpenIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Hint } from '@/components/ui/hint';
import { cn } from '@/lib/utils';
import { useT } from '@/lib/i18n';
import { useSidebar } from './sidebar-context';

/** The sidebar reopen button: a zero-width slot while open, so resting layouts do not shift. */
export function SidebarToggle() {
  const { open, toggle } = useSidebar();
  const t = useT();
  return (
    <span className={cn('relative flex h-9 shrink-0 overflow-hidden transition-[width,margin] duration-200', open ? '-mr-3 w-0' : 'mr-0 w-9')}>
      <Hint label={t.nav.openSidebar}>
        <Button
          variant="ghost"
          size="icon"
          aria-label={t.nav.openSidebar}
          aria-hidden={open}
          tabIndex={open ? -1 : 0}
          onClick={toggle}
          className={cn('transition-all duration-200', open ? 'pointer-events-none opacity-0' : 'opacity-100')}
        >
          <PanelLeftOpenIcon className="size-4" />
        </Button>
      </Hint>
    </span>
  );
}
