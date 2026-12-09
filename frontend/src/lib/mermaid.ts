// Mermaid is loaded only when a diagram exists. securityLevel 'strict' makes it sanitise the SVG.
let loader: Promise<typeof import('mermaid').default> | null = null;
let counter = 0;

function load() {
  loader ??= import('mermaid').then(({ default: m }) => {
    m.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'dark' });
    return m;
  });
  return loader;
}

/** Draws `source` into `el`; on invalid source shows `errorLabel` and the parser message as plain text. */
export async function renderMermaidInto(el: HTMLElement, source: string, errorLabel: string): Promise<void> {
  el.classList.remove('text-xs', 'text-destructive');
  try {
    const m = await load();
    await m.parse(source);
    const { svg } = await m.render(`lh-mermaid-${(counter += 1)}`, source);
    el.innerHTML = svg;
  } catch (e) {
    el.textContent = `${errorLabel}: ${e instanceof Error ? e.message : String(e)}`;
    el.classList.add('text-xs', 'text-destructive');
  }
}
