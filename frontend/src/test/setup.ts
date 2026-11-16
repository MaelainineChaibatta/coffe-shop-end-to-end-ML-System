import "@testing-library/jest-dom/vitest";

// Recharts observes the size of its responsive containers. jsdom does not
// implement ResizeObserver, so this small browser-compatible stub lets the
// charts mount while the test focuses on the dashboard data contract.
class ResizeObserverStub implements ResizeObserver {
  constructor(private readonly callback: ResizeObserverCallback) {}

  observe(target: Element): void {
    this.callback(
      [
        {
          target,
          contentRect: {
            x: 0,
            y: 0,
            top: 0,
            right: 800,
            bottom: 400,
            left: 0,
            width: 800,
            height: 400,
            toJSON: () => ({}),
          },
          borderBoxSize: [],
          contentBoxSize: [],
          devicePixelContentBoxSize: [],
        },
      ],
      this,
    );
  }

  unobserve(): void {}
  disconnect(): void {}
}

globalThis.ResizeObserver = ResizeObserverStub;
