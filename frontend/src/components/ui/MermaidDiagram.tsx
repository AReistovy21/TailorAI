import { useEffect, useRef } from 'react';
import { useT } from '@/lib/i18n';
import { renderMermaidInto } from '@/lib/mermaid';

export function MermaidDiagram({ source }: { source: string }) {
  const t = useT();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (ref.current) void renderMermaidInto(ref.current, source, t.files.mermaidError);
  }, [source, t]);
  return <div ref={ref} className="flex justify-center overflow-x-auto py-2" />;
}
