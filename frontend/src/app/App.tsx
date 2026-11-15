import { SuiteProvider } from '@/app/SuiteProvider';

export function App() {
  return (
    <SuiteProvider>
      <main className="mx-auto flex min-h-[60vh] max-w-5xl flex-col items-center justify-center px-6 py-12 text-center">
        <div className="rounded-2xl border border-borderSubtle bg-surface px-8 py-10">
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            TailorAI Suite
          </h1>
          <p className="mt-2 text-sm text-[#94A3B8]">
            Sessione attiva. Nessuna schermata selezionata.
          </p>
        </div>
      </main>
    </SuiteProvider>
  );
}
