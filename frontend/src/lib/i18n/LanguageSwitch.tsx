import { type KeyboardEvent, useRef } from 'react';
import { type Language, useLanguage } from './context';

export function LanguageSwitch() {
  const { language, setLanguage, t } = useLanguage();
  const itRef = useRef<HTMLButtonElement | null>(null);
  const enRef = useRef<HTMLButtonElement | null>(null);

  const handleKeyDown = (current: Language, event: KeyboardEvent<HTMLButtonElement>) => {
    if (
      event.key === 'ArrowRight' ||
      event.key === 'ArrowDown' ||
      event.key === 'ArrowLeft' ||
      event.key === 'ArrowUp'
    ) {
      event.preventDefault();
      const next: Language = current === 'it' ? 'en' : 'it';
      setLanguage(next);
      if (next === 'it') {
        itRef.current?.focus();
      } else {
        enRef.current?.focus();
      }
    }
  };

  return (
    <div
      role="radiogroup"
      aria-label={t.languageSwitch.groupLabel}
      className="inline-flex items-center rounded-full border border-border bg-surface/80 p-0.5 backdrop-blur-sm"
    >
      <button
        ref={itRef}
        type="button"
        role="radio"
        aria-checked={language === 'it'}
        tabIndex={language === 'it' ? 0 : -1}
        onClick={() => setLanguage('it')}
        onKeyDown={(event) => handleKeyDown('it', event)}
        className={`rounded-full px-2.5 py-1 text-[11.5px] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
          language === 'it' ? 'bg-raised text-ink' : 'text-muted-foreground hover:text-ink'
        }`}
      >
        {t.languageSwitch.itLabel}
      </button>
      <button
        ref={enRef}
        type="button"
        role="radio"
        aria-checked={language === 'en'}
        tabIndex={language === 'en' ? 0 : -1}
        onClick={() => setLanguage('en')}
        onKeyDown={(event) => handleKeyDown('en', event)}
        className={`rounded-full px-2.5 py-1 text-[11.5px] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
          language === 'en' ? 'bg-raised text-ink' : 'text-muted-foreground hover:text-ink'
        }`}
      >
        {t.languageSwitch.enLabel}
      </button>
    </div>
  );
}
