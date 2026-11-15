import { JobProgressTracker } from '@/features/jobs/components/JobProgressTracker';

function getJobIdFromLocation(): string | null {
  if (typeof window === 'undefined') {
    return null;
  }
  const params = new URLSearchParams(window.location.search);
  const jobId = params.get('jobId');
  return jobId && jobId.trim().length > 0 ? jobId.trim() : null;
}

export function App() {
  const jobId = getJobIdFromLocation();

  return (
    <main className="min-h-screen bg-canvas px-4 py-8 text-slate-50 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-2xl space-y-6">
        <header>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-50">
            Stato esecuzione job
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Monitoraggio in tempo reale tramite stream Suite.
          </p>
        </header>
        <JobProgressTracker jobId={jobId} />
      </div>
    </main>
  );
}
