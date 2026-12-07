/**
 * jsdom does not implement `window.matchMedia`.
 *
 * `WorkspaceShell` uses it to decide where the inspector lives (inline region
 * on wide viewports, sheet on narrow ones). A component that renders normally
 * in a browser throws `window.matchMedia is not a function` under jsdom, which
 * fails every test that mounts a page containing the workspace layout.
 *
 * The stub reports no match. That is the desktop composition for the queries
 * this shell issues, and no test asserts the inspector's viewport placement.
 */
if (typeof window !== "undefined" && typeof window.matchMedia !== "function") {
  window.matchMedia = (query: string): MediaQueryList =>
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

/**
 * jsdom does not implement `Element.scrollIntoView`. The conversation canvas
 * scrolls its tail into view after each turn, so the same jsdom gap that breaks
 * `matchMedia` also breaks every page that mounts the conversation.
 */
if (typeof Element !== "undefined" && typeof Element.prototype.scrollIntoView !== "function") {
  Element.prototype.scrollIntoView = () => undefined;
}
