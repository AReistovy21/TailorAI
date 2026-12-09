/** The TailorAI mark (the T with the measuring tape), drawn in the strong line ink. Sizing is the caller's job. */
export function TailorMark({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="10 10 60 60" className={className} fill="none" aria-hidden="true">
      <path
        d="M18 16 H62 L58 24 H45 V33.2 M45 39.2 V47.8 M45 53.8 V63 H35 V51.2 M35 45.2 V36.5 M35 30.5 V24 H22 L18 16 Z"
        stroke="var(--lh-line-strong)"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M29.5 28.3 C 29.5 31.1, 50.5 33.1, 50.5 36.1 M28.5 42.2 C 28.5 45.3, 51.5 47.5, 51.5 50.6 C 51.5 53.4, 44.2 55.1, 34 55.7 C 25.8 56.1, 19.8 58.1, 16.2 61.5"
        stroke="rgb(148,148,148)"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
