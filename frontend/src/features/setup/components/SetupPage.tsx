export function SetupPage() {
  return (
    <section className="space-y-4">
      <header>
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
          Setup
        </h1>
        <p className="mt-1 text-sm text-[#94A3B8]">
          Configurazione iniziale e catalogo modelli.
        </p>
      </header>
      <div className="rounded-2xl border border-borderSubtle bg-surface p-6 text-sm text-[#94A3B8]">
        Nessun modello configurato. Il catalogo sarà disponibile nei prossimi passi.
      </div>
    </section>
  );
}
