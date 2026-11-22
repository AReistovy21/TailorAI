import { useLanguage } from '@/lib/i18n';
import { formatBytes } from '../format';
import type { WeightFile } from '../schemas';

export interface QuantizationAnalysisCardProps {
  weightFiles: WeightFile[];
  selectedWeightFile: string;
  onSelectWeightFile: (fileName: string) => void;
}

export function QuantizationAnalysisCard({
  weightFiles,
  selectedWeightFile,
  onSelectWeightFile,
}: QuantizationAnalysisCardProps) {
  const { language, t } = useLanguage();

  return (
    <section
      aria-labelledby="quant-analysis-heading"
      className="space-y-5 rounded-panel border border-border bg-surface p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="quant-analysis-heading" className="text-[15px] font-semibold text-ink">
            {t.setup.quantization.heading}
          </h2>
          <p className="mt-0.5 text-[12px] text-muted">{t.setup.quantization.subtitle}</p>
        </div>
        <span className="rounded-full border border-borderRaised bg-raised px-2.5 py-0.5 text-[11px] font-medium text-muted">
          {t.setup.quantization.p3Badge}
        </span>
      </div>

      {/* Static placeholder preview for P3 KLD & Top-1 charts (zero network requests) */}
      <div className="grid gap-3 sm:grid-cols-2" aria-label={t.setup.quantization.p3Badge}>
        <div className="rounded-field border border-border bg-page p-3.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11.5px] font-medium text-muted">
              {t.setup.quantization.kldTitle}
            </p>
            <span className="text-[10.5px] text-faint">{t.setup.quantization.p3Preview}</span>
          </div>
          <svg viewBox="0 0 220 64" className="mt-2 h-16 w-full" aria-hidden="true">
            <polyline
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="text-accent opacity-80"
              points="8,12 52,22 96,34 140,46 184,54 212,56"
            />
          </svg>
        </div>

        <div className="rounded-field border border-border bg-page p-3.5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[11.5px] font-medium text-muted">
              {t.setup.quantization.top1Title}
            </p>
            <span className="text-[10.5px] text-faint">{t.setup.quantization.p3Preview}</span>
          </div>
          <svg viewBox="0 0 220 64" className="mt-2 h-16 w-full" aria-hidden="true">
            <polyline
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="text-ok opacity-80"
              points="8,54 52,40 96,26 140,18 184,14 212,12"
            />
          </svg>
        </div>
      </div>

      <div className="space-y-2">
        <div className="grid grid-cols-12 gap-2 px-3 text-[11.5px] font-medium text-muted">
          <span className="col-span-5">{t.setup.quantization.colFile}</span>
          <span className="col-span-3">{t.setup.quantization.colSize}</span>
          <span className="col-span-2">{t.setup.quantization.colMeanKld}</span>
          <span className="col-span-2 text-right">{t.setup.quantization.colTop1}</span>
        </div>

        {weightFiles.length === 0 ? (
          <p className="rounded-field border border-border bg-page px-3.5 py-3 text-xs text-muted">
            {t.setup.quantization.noWeightFiles}
          </p>
        ) : (
          <ul className="space-y-2">
            {weightFiles.map((file) => {
              const isSelected = file.name === selectedWeightFile;
              return (
                <li key={file.name}>
                  <button
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => onSelectWeightFile(file.name)}
                    className={`grid w-full grid-cols-12 items-center gap-2 rounded-field border px-3 py-2.5 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                      isSelected
                        ? 'border-accent bg-page text-ink'
                        : 'border-border bg-page text-muted hover:border-borderRaised hover:text-ink'
                    }`}
                  >
                    <span
                      translate="no"
                      className="col-span-5 truncate font-mono font-medium text-accent"
                    >
                      {file.name}
                    </span>
                    <span className="col-span-3 font-mono tabular-nums text-ink">
                      {formatBytes(file.sizeBytes, language, t)}
                    </span>
                    <span className="col-span-2 font-mono tabular-nums text-faint">
                      {t.setup.quantization.p3Cell}
                    </span>
                    <span className="col-span-2 text-right font-mono tabular-nums text-faint">
                      {t.setup.quantization.p3Cell}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}
