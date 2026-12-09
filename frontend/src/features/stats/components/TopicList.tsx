import { useT } from '@/lib/i18n';
import type { AreaStat } from '../api';
import { LEVEL_COLOR, sortTopics, topicLevel } from '../lib';

/** Topics of one area, weakest first, with accuracy bar and a level label. */
export function TopicList({ topics, limit }: { topics: AreaStat['topics']; limit?: number }) {
  const x = useT().stats;
  const label = { weak: x.levelWeak, mid: x.levelMid, strong: x.levelStrong, new: x.levelNew } as const;
  const sorted = sortTopics(topics);
  const shown = limit ? sorted.slice(0, limit) : sorted;
  return (
    <ul className="space-y-2">
      {shown.map((tp) => {
        const level = topicLevel(tp.reviews, tp.accuracy);
        const pct = Math.round(tp.accuracy * 100);
        return (
          <li key={tp.tag} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1">
            <span className="truncate text-sm">{tp.tag}</span>
            <span className="text-xs" style={{ color: LEVEL_COLOR[level] }}>
              {label[level]}{level !== 'new' ? ` · ${pct}%` : ''}{tp.lowData && level !== 'new' ? ` (${x.lowConfidence})` : ''}
            </span>
            <div className="col-span-2 h-1.5 overflow-hidden rounded-full" style={{ background: 'var(--color-muted, #333)' }} aria-hidden>
              <div className="h-full rounded-full" style={{ width: level === 'new' ? 0 : `${pct}%`, background: LEVEL_COLOR[level] }} />
            </div>
            <span className="col-span-2 text-[11px] text-muted-foreground">
              {x.topicLine.replace('{r}', String(tp.reviews)).replace('{c}', String(tp.cards))}
              {tp.overdue > 0 ? ` · ${x.overdueN.replace('{n}', String(tp.overdue))}` : ''}
            </span>
          </li>
        );
      })}
      {limit && sorted.length > limit ? <li className="text-[11px] text-muted-foreground">{x.moreTopics.replace('{n}', String(sorted.length - limit))}</li> : null}
    </ul>
  );
}
