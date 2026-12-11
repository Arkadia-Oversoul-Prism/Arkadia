/**
 * jsdom does not implement matchMedia; the canonical console shell hooks read
 * it. Arkadia One's mission panel does not, but the shared providers are
 * mounted in the shell tests, so the stub keeps those tests hermetic.
 */
if (typeof window !== "undefined" && !window.matchMedia) {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false,
    }) as MediaQueryList;
}
