import { type ReactNode, useCallback, useEffect, useState } from 'react';
import { SessionErrorBanner } from '@/components/ui/SessionErrorBanner';
import {
  CSRF_SESSION_ERROR_MESSAGE,
  refreshCsrfToken,
  subscribeCsrfError,
} from '@/lib/suite-http';

export interface SuiteProviderProps {
  children: ReactNode;
  onReloadPage?: () => void;
}

type StartupStatus = 'loading' | 'ready' | 'error';

function defaultReloadPage(): void {
  window.location.reload();
}

export function SuiteProvider({
  children,
  onReloadPage = defaultReloadPage,
}: SuiteProviderProps) {
  const [startupStatus, setStartupStatus] = useState<StartupStatus>('loading');
  const [csrfErrorMessage, setCsrfErrorMessage] = useState<string | null>(null);

  const initializeCsrf = useCallback(async () => {
    setStartupStatus('loading');
    try {
      await refreshCsrfToken();
      setCsrfErrorMessage(null);
      setStartupStatus('ready');
    } catch {
      setStartupStatus('error');
      setCsrfErrorMessage(CSRF_SESSION_ERROR_MESSAGE);
    }
  }, []);

  useEffect(() => {
    let active = true;

    const runInit = async () => {
      try {
        await refreshCsrfToken();
        if (active) {
          setStartupStatus('ready');
        }
      } catch {
        if (active) {
          setStartupStatus('error');
          setCsrfErrorMessage(CSRF_SESSION_ERROR_MESSAGE);
        }
      }
    };

    void runInit();

    const unsubscribe = subscribeCsrfError((message) => {
      if (active) {
        setCsrfErrorMessage(message);
      }
    });

    return () => {
      active = false;
      unsubscribe();
    };
  }, []);

  return (
    <div className="min-h-screen bg-canvas text-[#F8FAFC]">
      {csrfErrorMessage !== null ? (
        <div className="mx-auto max-w-5xl px-4 pt-4">
          <SessionErrorBanner
            message={csrfErrorMessage}
            onReload={onReloadPage}
            onDismiss={() => setCsrfErrorMessage(null)}
          />
        </div>
      ) : null}

      {startupStatus === 'loading' ? (
        <div
          role="status"
          aria-live="polite"
          className="flex min-h-[40vh] items-center justify-center px-4 text-sm text-[#94A3B8]"
        >
          Inizializzazione sessione…
        </div>
      ) : null}

      {startupStatus === 'error' ? (
        <div className="mx-auto flex min-h-[40vh] max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
          <p className="text-sm text-[#94A3B8]">
            Impossibile inizializzare la protezione della sessione.
          </p>
          <button
            type="button"
            onClick={() => void initializeCsrf()}
            className="rounded-lg border border-borderSubtle bg-elevated px-4 py-2 text-sm font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-suiteBright"
          >
            Riprova
          </button>
        </div>
      ) : null}

      {startupStatus === 'ready' ? children : null}
    </div>
  );
}
