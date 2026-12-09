// Recharts is not installed (the spec said it was), so these are two small SVG charts.
export function DayBars({ data, label }: { data: { date: string; count: number }[]; label: string }) {
  const max = Math.max(1, ...data.map((d) => d.count));
  const short = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
  return (
    <div role="img" aria-label={label} className="flex flex-col gap-1">
      <div className="flex h-24 items-end gap-[2px] border-b" style={{ borderColor: 'var(--color-border)' }}>
        {data.map((d) => (
          <div key={d.date} className="flex h-full min-w-[3px] flex-1 flex-col items-center justify-end" title={`${d.date}: ${d.count}`}>
            {d.count > 0 ? <span className="mb-0.5 text-[9px] leading-none text-muted-foreground">{d.count}</span> : null}
            <div className="w-full rounded-t-sm" style={{ height: `${(d.count / max) * 80}%`, minHeight: d.count > 0 ? 3 : 0, background: 'var(--color-primary, #e5e5e5)' }} />
          </div>
        ))}
      </div>
      <div className="flex justify-between text-[10px] text-muted-foreground">
        <span>{data.length > 0 ? short(data[0].date) : ''}</span>
        <span>max {max}</span>
        <span>{data.length > 0 ? short(data[data.length - 1].date) : ''}</span>
      </div>
    </div>
  );
}

export function ExamLine({ data, label }: { data: { examId?: string; date: string; score: number }[]; label: string }) {
  const x = (i: number) => (data.length === 1 ? 50 : 5 + (i / (data.length - 1)) * 90);
  const y = (s: number) => 36 - s * 32;
  return (
    <svg role="img" aria-label={label} viewBox="0 0 100 40" className="h-24 w-full">
      {[0, 0.5, 1].map((g) => (
        <g key={g}>
          <line x1="0" x2="100" y1={y(g)} y2={y(g)} stroke="var(--border)" strokeWidth="0.3" />
          <text x="0" y={y(g) - 0.8} fontSize="3" fill="var(--muted-foreground)">{g * 100}</text>
        </g>
      ))}
      <polyline fill="none" stroke="var(--primary)" strokeWidth="0.8" points={data.map((d, i) => `${x(i)},${y(d.score)}`).join(' ')} />
      {data.map((d, i) => (
        <circle key={d.examId ?? d.date} cx={x(i)} cy={y(d.score)} r="1.2" fill="var(--primary)">
          <title>{`${d.date}: ${Math.round(d.score * 100)}%`}</title>
        </circle>
      ))}
    </svg>
  );
}
