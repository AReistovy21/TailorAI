import { SuiteProvider } from '@/app/SuiteProvider';
import { JobProgressTracker } from '@/features/jobs/components/JobProgressTracker';

function getJobIdFromLocation(): string | null {
  const jobId = new URLSearchParams(window.location.search).get('jobId');
  return jobId && jobId.trim().length > 0 ? jobId.trim() : null;
}

export function App() {
  return (
    <SuiteProvider>
      <main className="mx-auto max-w-2xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <header>
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-[#F8FAFC]">
            Stato esecuzione job
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Monitoraggio in tempo reale tramite stream Suite.
          </p>
        </header>
        <JobProgressTracker jobId={getJobIdFromLocation()} />
      </main>
    </SuiteProvider>
  );
}
