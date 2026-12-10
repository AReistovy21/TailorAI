import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { CARD, ErrorLine } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import type { UseLabQueryResult } from '@/lib/useLabQuery';
import type { StudyStats } from '../api';
import { focusTopicLine, groupFocus } from '../lib';
import { DayBars } from './charts';

/** "Dove studiare adesso": ranked advice from the exam and flashcard statistics, plus the study overview. */
export function FocusBlock({ q }: { q: UseLabQueryResult<StudyStats> }) {
  const t = useT();
  const navigate = useNavigate();
  const x = t.stats;
  const o = q.data?.overview;
  return (
    <section aria-labelledby="focus-heading" className="space-y-3">
      <h2 id="focus-heading" className="text-sm uppercase tracking-widest text-foreground">{x.focusHeading}</h2>
      {q.status === 'error' ? (
        <ErrorLine message={q.errorMessage ?? ''} retryLabel={t.common.retry} onRetry={() => void q.refresh()} />
      ) : !q.data || !o ? (
        <p role="status" className="text-xs text-muted-foreground/70">{t.study.pickLoading}</p>
      ) : (
        <>
          {q.data.focus.length === 0 ? (
            <p className="text-xs text-muted-foreground">{o.totalCards === 0 ? x.noReviews : x.focusEmpty}</p>
          ) : (
            <ul className="grid gap-3 md:grid-cols-2">
              {groupFocus(q.data.focus).map((g) => (
                <li key={g.key} className={`${CARD} flex flex-col justify-between gap-3`}>
                  <div className="space-y-1.5">
                    <p className="text-sm font-medium">{g.areaName}</p>
                    <ul className="space-y-1">
                      {g.items.map((f) => (
                        <li key={f.tag} className="text-sm">
                          {focusTopicLine(f, x)}
                          {f.confidence === 'low' ? <span className="ml-2 text-xs text-muted-foreground">({x.lowConfidence})</span> : null}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <Button size="sm" variant="outline" onClick={() => navigate(`/flashcards?area=${g.key}`)}>{x.studyThese}</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <div className={`${CARD} grid gap-4 md:grid-cols-[auto_1fr]`}>
            <dl className="space-y-1 text-sm tabular-nums">
              <div className="flex justify-between gap-6"><dt className="text-muted-foreground">{x.streak}</dt><dd>{o.streakDays}</dd></div>
              <div className="flex justify-between gap-6"><dt className="text-muted-foreground">{x.dueNow}</dt><dd>{o.dueNow}</dd></div>
              <div className="flex justify-between gap-6"><dt className="text-muted-foreground">{x.dueNext7}</dt><dd>{o.dueNext7.reduce((s, d) => s + d.count, 0)}</dd></div>
            </dl>
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">{x.reviewsPerDay}</p>
              <DayBars data={o.reviewsLast30} label={x.reviewsPerDay} />
            </div>
          </div>
        </>
      )}
    </section>
  );
}
