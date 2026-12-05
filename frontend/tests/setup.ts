import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
  window.localStorage?.clear();
  document.documentElement.setAttribute('data-theme', 'light');
  delete document.body.dataset.activeView;
});

if (typeof window !== 'undefined') {
  window.matchMedia =
    window.matchMedia ||
    (() =>
      ({
        matches: false,
        media: '',
        onchange: null,
        addListener() {},
        removeListener() {},
        addEventListener() {},
        removeEventListener() {},
        dispatchEvent: () => false,
      }) as MediaQueryList);

  window.IntersectionObserver =
    window.IntersectionObserver ||
    (class {
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof IntersectionObserver);

  window.scrollTo = () => {};
  window.Element.prototype.scrollIntoView = () => {};
}

// jsdom has no origin-wide locks. Browser QA exercises the actual lock implementation.
Object.defineProperty(navigator, 'locks', {
  configurable: true, value: { request: async (_: string, work: () => unknown) => work() },
});
