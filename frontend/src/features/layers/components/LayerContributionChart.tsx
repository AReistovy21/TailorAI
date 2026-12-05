import { useMemo, useState } from 'react';
import { GLASS_INSET_CLASS } from '@/components/ui/GlassPanel';
import { getLocale, useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { getLayersCopy } from '../i18n';
import type { LayerContribution } from '../schemas';

export interface LayerContributionChartProps {
  layers: LayerContribution[];
  lowPlanLayers?: Set<number>;
}

const SVG_WIDTH = 680;
const SVG_HEIGHT = 220;
const PAD_LEFT = 46;
const PAD_RIGHT = 16;
const PAD_TOP = 16;
const PAD_BOTTOM = 30;

export function LayerContributionChart({
  layers,
  lowPlanLayers,
}: LayerContributionChartProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getLayersCopy(language), [language]);
  const locale = getLocale(language);
  const [selectedLayerIndex, setSelectedLayerIndex] = useState<number | null>(null);

  const maxVal = useMemo(() => {
    let peak = 0.01;
    for (const item of layers) {
      if (item.contribution > peak) {
        peak = item.contribution;
      }
    }
    return Math.min(2, Math.max(peak * 1.1, 0.1));
  }, [layers]);

  const activeLayer = useMemo(() => {
    if (layers.length === 0) {
      return null;
    }
    if (selectedLayerIndex !== null) {
      return layers.find((l) => l.layer === selectedLayerIndex) ?? layers[0] ?? null;
    }
    return layers[0] ?? null;
  }, [layers, selectedLayerIndex]);

  const plotWidth = SVG_WIDTH - PAD_LEFT - PAD_RIGHT;
  const plotHeight = SVG_HEIGHT - PAD_TOP - PAD_BOTTOM;
  const barStep = layers.length > 0 ? plotWidth / layers.length : plotWidth;
  const barWidth = Math.max(4, Math.min(34, barStep * 0.72));

  const gridTicks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => ({
    ratio,
    value: maxVal * ratio,
    y: PAD_TOP + plotHeight * (1 - ratio),
  }));

  const labelInterval = layers.length > 24 ? Math.ceil(layers.length / 12) : 1;

  return (
    <div className={cn(GLASS_INSET_CLASS, 'space-y-3 p-4')}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-xs font-semibold text-ink">{copy.analysis.chartHeading}</h3>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#2563EB]" aria-hidden="true" />
            <span>{copy.analysis.chartLegendDefault}</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#38BDF8]" aria-hidden="true" />
            <span>{copy.analysis.chartLegendSelected}</span>
          </span>
          {lowPlanLayers && lowPlanLayers.size > 0 ? (
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#F59E0B]" aria-hidden="true" />
              <span>{copy.analysis.chartLegendLowPlan}</span>
            </span>
          ) : null}
        </div>
      </div>

      <div className="w-full overflow-x-auto">
        <svg
          role="img"
          aria-label={copy.analysis.chartAriaLabel}
          viewBox={`0 0 ${SVG_WIDTH} ${SVG_HEIGHT}`}
          className="h-56 w-full min-w-[440px]"
        >
          {gridTicks.map((tick) => (
            <g key={tick.ratio}>
              <line
                x1={PAD_LEFT}
                y1={tick.y}
                x2={SVG_WIDTH - PAD_RIGHT}
                y2={tick.y}
                stroke="#1E2433"
                strokeDasharray="3 3"
                strokeWidth="1"
              />
              <text
                x={PAD_LEFT - 8}
                y={tick.y + 3}
                textAnchor="end"
                fill="#64748B"
                fontSize="10"
                fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
              >
                {tick.value.toFixed(2)}
              </text>
            </g>
          ))}

          {layers.map((item, idx) => {
            const clamped = Math.max(0, Math.min(maxVal, item.contribution));
            const height = (clamped / maxVal) * plotHeight;
            const x = PAD_LEFT + idx * barStep + (barStep - barWidth) / 2;
            const y = PAD_TOP + plotHeight - height;
            const isSelected = activeLayer?.layer === item.layer;
            const isLowPlan = lowPlanLayers?.has(item.layer) ?? false;
            const fill = isSelected ? '#38BDF8' : isLowPlan ? '#F59E0B' : '#2563EB';

            return (
              <g key={item.layer}>
                <rect
                  x={x}
                  y={y}
                  width={barWidth}
                  height={Math.max(2, height)}
                  rx={3}
                  fill={fill}
                  tabIndex={0}
                  role="button"
                  aria-label={`${copy.analysis.chartTooltipLayer} ${item.layer}: ${item.contribution.toFixed(4)}`}
                  onClick={() => setSelectedLayerIndex(item.layer)}
                  onMouseEnter={() => setSelectedLayerIndex(item.layer)}
                  onFocus={() => setSelectedLayerIndex(item.layer)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault();
                      setSelectedLayerIndex(item.layer);
                    }
                  }}
                  className="cursor-pointer transition-opacity hover:opacity-90 focus-visible:outline-none"
                />
                {idx % labelInterval === 0 ? (
                  <text
                    x={x + barWidth / 2}
                    y={SVG_HEIGHT - 10}
                    textAnchor="middle"
                    fill="#64748B"
                    fontSize="10"
                    fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                  >
                    {item.layer}
                  </text>
                ) : null}
              </g>
            );
          })}
        </svg>
      </div>

      {activeLayer ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-[#1E2433] bg-[#181D2A] px-3 py-2 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-mono font-semibold text-ink">
              {copy.analysis.chartTooltipLayer} {activeLayer.layer}
            </span>
            <span className="font-mono tabular-nums text-accent">
              {copy.analysis.chartTooltipContribution}:{' '}
              {new Intl.NumberFormat(locale, {
                minimumFractionDigits: 4,
                maximumFractionDigits: 4,
              }).format(activeLayer.contribution)}
            </span>
          </div>
          {activeLayer.expertFrequency && activeLayer.expertFrequency.length > 0 ? (
            <span className="font-mono text-[11px] tabular-nums text-muted">
              {copy.analysis.chartTooltipMoE}:{' '}
              {activeLayer.expertFrequency
                .map((share, idx) => `${copy.analysis.expertPrefix}${idx}=${Math.round(share * 100)}%`)
                .join(' ')}
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
