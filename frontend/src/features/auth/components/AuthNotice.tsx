import { AlertCircle, CheckCircle2 } from 'lucide-react';
import { forwardRef } from 'react';
import type { AuthNoticeData } from '../notice-mapping';

export interface AuthNoticeProps {
  notice: AuthNoticeData;
  onAction?: () => void;
  actionDisabled?: boolean;
  footnote?: string;
}

export const AuthNotice = forwardRef<HTMLDivElement, AuthNoticeProps>(function AuthNotice(
  { notice, onAction, actionDisabled = false, footnote },
  ref,
) {
  const isWarn = notice.variant === 'warn';
  const isSuccess = notice.variant === 'success';

  const containerClasses = isSuccess
    ? 'border-ok/35 bg-ok/10'
    : isWarn
      ? 'border-bannerWarnBorder bg-bannerWarnBg'
      : 'border-bannerErrorBorder bg-bannerErrorBg';

  const titleClasses = isSuccess
    ? 'text-ok'
    : isWarn
      ? 'text-bannerWarnTitle'
      : 'text-bannerErrorTitle';

  return (
    <div
      ref={ref}
      role="alert"
      aria-live="polite"
      tabIndex={-1}
      className={`flex items-center justify-between gap-3 rounded-field border px-3.5 py-3 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-ring ${containerClasses}`}
    >
      <div className="flex items-start gap-2.5">
        {isSuccess ? (
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ok" aria-hidden="true" />
        ) : (
          <AlertCircle
            className={`mt-0.5 h-4 w-4 shrink-0 ${isWarn ? 'text-warn' : 'text-danger'}`}
            aria-hidden="true"
          />
        )}
        <div className="space-y-0.5">
          <p className={`text-[13px] font-semibold ${titleClasses}`}>
            {notice.title}
          </p>
          <p className="text-[12px] leading-snug text-muted-foreground">{notice.description}</p>
          {footnote ? (
            <p className="font-mono text-[11.5px] tabular-nums text-muted-foreground">{footnote}</p>
          ) : null}
        </div>
      </div>

      {notice.actionLabel && onAction ? (
        <button
          type="button"
          disabled={actionDisabled}
          onClick={onAction}
          className="shrink-0 rounded-control px-2.5 py-1 text-[12.5px] font-medium text-foreground transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
        >
          {notice.actionLabel}
        </button>
      ) : null}
    </div>
  );
});
