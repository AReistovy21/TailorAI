import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/http';
import { useT } from '@/lib/i18n';
import { createFlashcardsFromExam } from '../api';

/** Result page of a submitted exam: flashcards from the wrong questions. */
export function FromExamButton({ examId }: { examId: string }) {
  const t = useT();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [created, setCreated] = useState(false);
  const run = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const r = await createFlashcardsFromExam(examId);
      setCreated(r.created > 0);
      setMessage(r.created > 0 ? t.stats.fromExamCreated.replace('{n}', String(r.created)) : t.stats.fromExamNone);
    } catch (e) {
      setMessage(e instanceof ApiError && e.status === 409 ? t.stats.fromExamNotSubmitted : t.stats.fromExamError);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-1">
      <Button size="sm" variant="outline" disabled={busy} onClick={() => void run()}>{t.stats.fromExam}</Button>
      {message ? (
        <p role="status" className="text-xs text-muted-foreground">
          {message} {created ? <Link to="/flashcards" className="underline underline-offset-2">{t.stats.openFlashcards}</Link> : null}
        </p>
      ) : null}
    </div>
  );
}
