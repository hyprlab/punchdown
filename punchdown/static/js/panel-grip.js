/* The panel's left edge, dragged to make it wider: never so wide the page
 * beside it has no room. Kept in this browser, apart for documents, which
 * want more. Arrow keys move it too, and a double click puts it back. */
const STEP = 24; // px an arrow key moves it
const NARROWEST = 400;
const PAGE_LEFT = 380; // px the page keeps

export function widens(panel, grip) {
  const wide = () => panel.hasAttribute("data-wide");
  const name = () => (wide() ? "--panel-wide-w" : "--panel-w");
  const widest = () => Math.max(NARROWEST, window.innerWidth - document.getElementById("content").getBoundingClientRect().left - PAGE_LEFT);
  const store = (property, value) => {
    try {
      if (value) localStorage.setItem(property, value); else localStorage.removeItem(property);
    } catch { /* private browsing: the width just isn't remembered */ }
  };
  const set = (width, save) => {
    const fits = Math.round(Math.min(Math.max(width, NARROWEST), widest()));
    panel.style.setProperty(name(), `${fits}px`);
    grip.setAttribute("aria-valuenow", String(fits));
    if (save) store(name(), `${fits}px`);
  };
  for (const property of ["--panel-w", "--panel-wide-w"]) {
    try {
      const kept = localStorage.getItem(property);
      if (kept) panel.style.setProperty(property, `min(${kept}, 100vw - var(--sidebar-w) - ${PAGE_LEFT}px)`);
    } catch { /* as above */ }
  }
  Object.entries({ role: "separator", tabindex: "0", "aria-orientation": "vertical", "aria-label": "Width of the panel", "aria-valuemin": String(NARROWEST) })
    .forEach(([attribute, value]) => grip.setAttribute(attribute, value));

  grip.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    grip.setPointerCapture(event.pointerId);
    const { right } = panel.getBoundingClientRect();
    const move = (e) => set(right - e.clientX);
    const done = () => {
      grip.removeEventListener("pointermove", move);
      document.documentElement.classList.remove("is-widening");
      set(panel.getBoundingClientRect().width, true);
    };
    document.documentElement.classList.add("is-widening");
    grip.addEventListener("pointermove", move);
    grip.addEventListener("lostpointercapture", done, { once: true });
  });
  grip.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: STEP, ArrowRight: -STEP }[event.key];
    if (!step) return;
    event.preventDefault();
    set(panel.getBoundingClientRect().width + step, true);
  });
  grip.addEventListener("dblclick", () => {
    panel.style.removeProperty(name());
    store(name(), "");
  });
}
