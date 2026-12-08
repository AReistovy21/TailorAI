/** Blurred colour lights behind a page; panels with `quant-glass-panel` sit over it. */
export function GlassBackdrop() {
  return (
    <div className="quant-glass-blobs quant-glass-blobs--page" aria-hidden="true">
      <div className="quant-glass-blob -left-16 top-10 h-80 w-80 bg-glowSky opacity-30" />
      <div className="quant-glass-blob left-[30%] top-[38%] h-96 w-96 bg-glowEmerald opacity-25" />
      <div className="quant-glass-blob -right-12 top-16 h-80 w-80 bg-glowRose opacity-25" />
      <div className="quant-glass-blob bottom-10 right-[18%] h-80 w-80 bg-glowIndigo opacity-35" />
    </div>
  );
}
