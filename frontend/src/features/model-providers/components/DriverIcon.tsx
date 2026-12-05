import { Globe } from 'lucide-react';
import type { ModelProviderDriver } from '../schemas';

export interface DriverIconProps {
  driver: ModelProviderDriver;
  className?: string;
}

export function DriverIcon({ driver, className = 'h-4 w-4 shrink-0' }: DriverIconProps) {
  switch (driver) {
    case 'openai':
      return (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
          strokeLinejoin="round"
          className={className}
          aria-hidden="true"
        >
          <path d="M12 3a4.5 4.5 0 0 1 3.9 2.25 4.5 4.5 0 0 1 3.6 5.95 4.5 4.5 0 0 1-1.95 6.65 4.5 4.5 0 0 1-5.55 3.15 4.5 4.5 0 0 1-5.55-3.15A4.5 4.5 0 0 1 4.5 11.2a4.5 4.5 0 0 1 3.6-5.95A4.5 4.5 0 0 1 12 3Z" />
          <circle cx="12" cy="12" r="2.5" />
        </svg>
      );
    case 'anthropic':
      return (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          className={className}
          aria-hidden="true"
        >
          <path d="M14.5 4 20 20h-2.8l-1.2-3.5H10L8.8 20H6L11.5 4h3Z" />
          <path d="M10.8 14h4.4L13 7.5 10.8 14Z" />
        </svg>
      );
    case 'gemini':
      return (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
          strokeLinejoin="round"
          className={className}
          aria-hidden="true"
        >
          <path d="M12 3c.9 4.5 4.5 8.1 9 9-4.5.9-8.1 4.5-9 9-.9-4.5-4.5-8.1-9-9 4.5-.9 8.1-4.5 9-9Z" />
        </svg>
      );
    case 'openrouter':
      return (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.75"
          strokeLinecap="round"
          strokeLinejoin="round"
          className={className}
          aria-hidden="true"
        >
          <circle cx="5" cy="12" r="2" />
          <circle cx="19" cy="6" r="2" />
          <circle cx="19" cy="18" r="2" />
          <path d="M7 12h4l6-6" />
          <path d="M11 12l6 6" />
        </svg>
      );
    case 'custom':
      return <Globe className={className} aria-hidden="true" />;
  }
}
