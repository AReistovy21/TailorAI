import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Testing Library only auto-cleans when vitest `globals` is on; it is off here.
afterEach(() => {
  cleanup();
});

// jsdom has no ResizeObserver (the overlay scroller observes its rows).
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
