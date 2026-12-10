import { type ReactNode, useEffect, useRef, useState } from 'react';
import { Routes, useLocation } from 'react-router-dom';
import { readPageTransition } from './pagePref';

const DURATION_MS = 900;
const SWAP_MS = Math.round(DURATION_MS * 0.55);
const CLOSE_MS = DURATION_MS + 180;

/** The first message of a new chat moves /tutor to /tutor/<id>: same page, no logo animation. */
function sameTutorPage(from: string, to: string): boolean {
  const inTutor = (path: string) => path === '/tutor' || path.startsWith('/tutor/');
  return inTutor(from) && inTutor(to);
}

function prefersReducedMotion(): boolean {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
}

function TransitionOverlay() {
  return (
    <div className="page-transition-overlay" aria-hidden="true" data-testid="page-transition-overlay">
      <svg width="96" height="96" viewBox="0 0 80 80" fill="none" className="wireframe-animate">
        <path
          d="M35 30.5 C 31.8 30.2, 29.5 29.4, 29.5 28.3 C 29.5 27.3, 31.8 26.8, 35 26.8 M45 30.5 C 48.2 30.2, 50.5 29.4, 50.5 28.3 M35 45.2 C 31.2 44.7, 28.5 43.6, 28.5 42.2 C 28.5 40.9, 31.2 40.1, 35 39.8 M45 45.2 C 48.8 44.7, 51.5 43.6, 51.5 42.2"
          stroke="#0284C7"
          strokeWidth="1.75"
          strokeLinecap="round"
          className="tape-back-outline"
        />
        <path
          d="M18 16 H62 L58 24 H45 V33.2 M45 39.2 V47.8 M45 53.8 V63 H35 V51.2 M35 45.2 V36.5 M35 30.5 V24 H22 L18 16 Z"
          stroke="#FFFFFF"
          strokeWidth="1.95"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="t-outline"
        />
        <path
          d="M29.5 28.3 C 29.5 31.1, 50.5 33.1, 50.5 36.1 C 50.5 38.1, 48 39.1, 45 39.5 M29.5 33.7 C 29.5 36.5, 50.5 38.5, 50.5 41.5 M28.5 42.2 C 28.5 45.3, 51.5 47.5, 51.5 50.6 C 51.5 53.4, 44.2 55.1, 34 55.7 C 25.8 56.1, 19.8 58.1, 16.2 61.5 L 19.4 65.6 C 23.4 62.2, 29.5 60.5, 37.2 60.1 C 46.2 59.5, 51.5 57.5, 51.5 55.1"
          stroke="#38BDF8"
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="tape-front-outline"
        />
        <g stroke="#38BDF8" strokeWidth="1.3" strokeLinecap="round" className="tape-ticks">
          <line x1="34.5" y1="31.3" x2="34.5" y2="33.6" />
          <line x1="40.0" y1="32.4" x2="40.0" y2="35.3" />
          <line x1="45.2" y1="33.8" x2="45.2" y2="36.1" />
          <line x1="34.2" y1="45.3" x2="34.2" y2="47.7" />
          <line x1="40.0" y1="46.5" x2="40.0" y2="49.5" />
          <line x1="45.5" y1="47.9" x2="45.5" y2="50.3" />
          <line x1="30.5" y1="56.2" x2="31.2" y2="59.0" />
          <line x1="23.5" y1="58.2" x2="24.8" y2="61.2" />
        </g>
      </svg>
    </div>
  );
}

/** Routes whose page swaps at 55% of a full-screen logo animation, on pathname changes. */
export function TransitionRoutes({ children }: { children: ReactNode }) {
  const location = useLocation();
  const [shown, setShown] = useState(location);
  const [run, setRun] = useState(0); // 0 = overlay closed; each navigation bumps it to restart the SVG
  const lastPath = useRef(location.pathname);
  const timers = useRef<number[]>([]);

  useEffect(() => {
    if (location.pathname === lastPath.current) {
      setShown(location); // search/hash change: same page, no animation
      return;
    }
    const from = lastPath.current;
    lastPath.current = location.pathname;
    timers.current.forEach(window.clearTimeout);
    timers.current = [];
    if (sameTutorPage(from, location.pathname)) {
      setShown(location);
      setRun(0);
      return;
    }
    if (!readPageTransition() || prefersReducedMotion()) {
      setShown(location);
      setRun(0);
      return;
    }
    setRun((n) => n + 1);
    timers.current = [
      window.setTimeout(() => setShown(location), SWAP_MS),
      window.setTimeout(() => setRun(0), CLOSE_MS),
    ];
  }, [location]);

  useEffect(() => () => timers.current.forEach(window.clearTimeout), []);

  return (
    <>
      <Routes location={shown}>{children}</Routes>
      {run > 0 && <TransitionOverlay key={run} />}
    </>
  );
}
