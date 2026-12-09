import { useT } from '@/lib/i18n';
import type { AreaStat } from '../api';
import { BAND_COLOR, readinessBand } from '../lib';
import { TopicList } from './TopicList';

/** Right side of an area tile: mock exams done, how it is going, and the weakest topics. */
export function AreaTrail({ stat }: { stat: AreaStat | undefined }) {
  const x = useT().stats;
  if (!stat) return null;
  const scores = stat.examScores;
  const last = scores[scores.length - 1];
  const prev = scores[scores.length - 2];
  const trend = last && prev ? (last.score > prev.score + 0.02 ? x.trendUp : last.score < prev.score - 0.02 ? x.trendDown : x.trendFlat) : null;
  const band = readinessBand(stat.readiness ?? null);
  return (
    <div className="min-w-0 flex-1 space-y-4 border-t pt-4 lg:border-l lg:border-t-0 lg:pl-5 lg:pt-0">
      <div className="space-y-1.5">
        <div className="flex items-baseline justify-between gap-3">
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{x.examsDone}</p>
          {stat.readiness !== null && stat.readiness !== undefined ? (
            <span className="text-xs tabular-nums" style={{ color: BAND_COLOR[band] }}>{x.readinessLabel} {stat.readiness}/100</span>
          ) : null}
        </div>
        {scores.length === 0 ? (
          <p className="text-xs text-muted-foreground">{x.noExamsYet}</p>
        ) : (
          <div className="flex flex-wrap items-center gap-1.5">
            {scores.map((s) => {
              const pct = Math.round(s.score * 100);
              return (
                <span key={s.examId} title={s.date} className="rounded-md border px-2 py-0.5 text-xs tabular-nums" style={{ borderColor: BAND_COLOR[readinessBand(pct)], color: BAND_COLOR[readinessBand(pct)] }}>
                  {pct}%
                </span>
              );
            })}
            {trend ? <span className="text-xs text-muted-foreground">{trend}</span> : null}
          </div>
        )}
      </div>
      <div className="space-y-1.5">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{x.mapHeading}</p>
        {stat.topics.length === 0 ? <p className="text-xs text-muted-foreground">{x.mapEmpty}</p> : <TopicList topics={stat.topics} limit={4} />}
      </div>
    </div>
  );
}
