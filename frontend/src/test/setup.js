// Runs once before the test suite (wired up in vite.config.js).

// Adds matchers like toBeVisible() and toHaveTextContent() to expect().
import '@testing-library/jest-dom'

// jsdom does not implement window.matchMedia, but several antd components call
// it to decide responsive layout. Without this stub they throw on render.
if (!window.matchMedia) {
  window.matchMedia = (query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {}, // deprecated, still used by some libraries
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  })
}

// jsdom does not implement ResizeObserver either, and antd's Select/dropdown
// components use it to position themselves. Without this stub they throw.
if (!window.ResizeObserver) {
  window.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
}

// antd leaves short timers running after a component unmounts (a Form.Item's
// 10 ms error debounce, for one). If the last test in a file ends first, the
// timer fires after the browser environment is gone, and the whole run fails
// with "window is not defined" although every test passed. Waiting a moment
// here lets them fire while the environment still exists. The real timer is
// taken now, so a test that fakes timers can't leave this waiting for ever.
const realSetTimeout = globalThis.setTimeout
afterAll(() => new Promise((resolve) => realSetTimeout(resolve, 50)))
