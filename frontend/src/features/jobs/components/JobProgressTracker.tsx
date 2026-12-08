import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';

export interface JobProgressTrackerProps {
  jobId: string | null | undefined;
}

export function JobProgressTracker({ jobId }: JobProgressTrackerProps) {
  const stream = useJobStream(jobId);

  return (
    <JobProgressCard
      jobId={jobId}
      status={stream.status}
      progress={stream.progress}
      message={stream.message}
      bytesPerSecond={stream.bytesPerSecond}
      etaSeconds={stream.etaSeconds}
      error={stream.error}
      isLoading={stream.isLoading}
      isComplete={stream.isComplete}
      isError={stream.isError}
      isEmpty={stream.isEmpty}
    />
  );
}
