import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { cloneElement } from "react";
import type { ReactElement } from "react";
import { afterEach, vi } from "vitest";

// Slower machines (and the first import of a lazily loaded page) can take more than the
// default 1 s before a page appears; wait up to 5 s before a findBy/waitFor gives up.
configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

// jsdom has no layout, so Recharts' ResponsiveContainer would measure 0 x 0 and print a warning.
// In tests the charts get a fixed size instead; tests read the text, the table view and the cards.
vi.mock("recharts", async (importOriginal) => {
  const recharts = await importOriginal<typeof import("recharts")>();
  return {
    ...recharts,
    ResponsiveContainer: ({
      children,
    }: {
      children: ReactElement<{ width?: number; height?: number }>;
    }) => cloneElement(children, { width: 320, height: 240 }),
  };
});

// jsdom has no ResizeObserver either; nothing in the tests depends on it firing.
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver;
