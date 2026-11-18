export function MachinesPage() {
  return (
    <section className="space-y-4">
      <header>
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
          Macchine
        </h1>
        <p className="mt-1 text-sm text-[#94A3B8]">
          Dispositivi locali e remoti disponibili.
        </p>
      </header>
      <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
        Nessuna macchina visualizzata. L&apos;inventario hardware sarà collegato nei prossimi passi.
      </div>
    </section>
  );
}
