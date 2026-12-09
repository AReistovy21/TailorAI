import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { ErrorLine } from '@/components/ui/page-kit';
import { getLocale, useLanguage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { getStudyStats, type AreaStat, type HardCard } from '../api';
import { BAND_COLOR, readinessBand } from '../lib';
import { ExamLine } from './charts';

const pct = (v: number) => `${Math.round(v * 100)}%`;

function Bar({ value, color, label }: { value: number; color: string; label: string }) {
  return (
    <div role="img" aria-label={label} className="h-1.5 w-full overflow-hidden rounded-full" style={{ background: 'var(--muted)' }}>
      <div className="h-full" style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: color }} />
    </div>
  );
}

function StatsBody({ area, hardCards }: { area: AreaStat | undefined; hardCards: HardCard[] }) {
  const t = useT();
  const { language } = useLanguage();
  if (!area) return <p className="text-xs text-muted-foreground">{t.stats.noData}</p>;
  const x = t.stats;
  const band = readinessBand(area.readiness);
  const total = area.newCards + area.learning + area.mature;
  const seg = (n: number) => (total === 0 ? 0 : (n / total) * 100);
  const next = area.nextExamDate
    ? new Intl.DateTimeFormat(getLocale(language), { day: 'numeric', month: 'long' }).format(new Date(`${area.nextExamDate}T00:00:00`))
    : null;
  return (
    <div className="space-y-4">
      {area.reviews === 0 ? <p className="text-xs text-muted-foreground">{x.noReviews}</p> : area.lowData ? <p className="text-xs text-muted-foreground">{x.lowData}</p> : null}

      <div className="space-y-1.5">
        <div className="flex items-baseline justify-between text-sm">
          <span>{x.readiness}</span>
          <span className="font-mono tabular-nums" style={{ color: BAND_COLOR[band] }}>{area.readiness === null || area.readiness === undefined ? '—' : `${area.readiness}/100`}</span>
        </div>
        <Bar value={area.readiness ?? 0} color={BAND_COLOR[band]} label={`${x.readiness}: ${area.readiness ?? '—'}`} />
        <p className="text-xs tabular-nums text-muted-foreground">
          {x.accuracy}: {pct(area.accuracy)} · {area.reviews} {x.reviews} · {area.cards} {x.cardsLabel}
          {next ? ` · ${x.nextExam}: ${next}` : ''}
        </p>
      </div>

      {total > 0 ? (
        <div className="space-y-1">
          <div role="img" aria-label={`${x.newCards} ${area.newCards}, ${x.learning} ${area.learning}, ${x.mature} ${area.mature}`} className="flex h-2 overflow-hidden rounded-full">
            <div style={{ width: `${seg(area.newCards)}%`, background: 'var(--muted-foreground)' }} />
            <div style={{ width: `${seg(area.learning)}%`, background: BAND_COLOR.mid }} />
            <div style={{ width: `${seg(area.mature)}%`, background: BAND_COLOR.high }} />
          </div>
          <p className="text-xs tabular-nums text-muted-foreground">{x.newCards} {area.newCards} · {x.learning} {area.learning} · {x.mature} {area.mature}</p>
        </div>
      ) : null}

      {area.examScores.length > 0 ? (
        <div className="space-y-1">
          <p className="text-xs text-muted-foreground">{x.examScores}</p>
          <ExamLine data={area.examScores} label={x.examScores} />
        </div>
      ) : null}

      {area.topics.length > 0 ? (
        <div className="space-y-1.5">
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{x.topics}</p>
          <ul className="space-y-2">
            {area.topics.map((tp) => {
              const weak = !tp.lowData && tp.accuracy < 0.6;
              return (
                <li key={tp.tag} className="space-y-1 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate">{tp.tag}{weak || tp.overdue > 0 ? <span className="ml-2 text-xs" style={{ color: BAND_COLOR.low }}>{x.attention}</span> : null}</span>
                    <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{pct(tp.accuracy)} · {tp.reviews} {x.reviews}</span>
                  </div>
                  <Bar value={tp.accuracy * 100} color={BAND_COLOR[readinessBand(tp.accuracy * 100)]} label={`${tp.tag}: ${pct(tp.accuracy)}`} />
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {hardCards.length > 0 ? (
        <div className="space-y-1.5">
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{x.hardCards}</p>
          <ul className="space-y-1 text-sm">
            {hardCards.map((c) => (
              <li key={c.id} className="flex justify-between gap-2">
                <span className="min-w-0 truncate">{c.front}</span>
                <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{c.againCount} {x.againTimes}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <Link to={`/flashcards?area=${area.areaFolderId ?? 'none'}`} className="text-xs underline underline-offset-2">{x.openFlashcards}</Link>
    </div>
  );
}

/** "Statistiche" section of the area side panel. */
export function AreaStats({ areaFolderId }: { areaFolderId: string }) {
  const t = useT();
  const q = useLabQuery(useCallback(() => getStudyStats(areaFolderId), [areaFolderId]), t.errors.forbidden, t.stats.loadError);
  return (
    <section aria-labelledby="area-stats" className="space-y-2">
      <h3 id="area-stats" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t.stats.tab}</h3>
      {q.status === 'error' ? (
        <ErrorLine message={q.errorMessage ?? ''} retryLabel={t.common.retry} onRetry={() => void q.refresh()} />
      ) : q.data === null ? (
        <p role="status" className="text-xs text-muted-foreground/70">{t.study.pickLoading}</p>
      ) : (
        <StatsBody area={q.data.areas.find((a) => a.areaFolderId === areaFolderId)} hardCards={q.data.hardCards} />
      )}
    </section>
  );
}
