// Os endereços que chegam de fora (um aviso, o CorrerIA, o painel do Home Assistant), no ResolvIA e no CronologIA.

/**
 * Inside the Home Assistant (2026.2 or newer), the panel of the app (/app/<slug>/<the rest>) passes the rest of the address by message, at the start
 * and whenever it changes, also to a screen that was already open (the ?aba= is only read when the screen loads). onPath gets each new rest once (""
 * is the app itself). Returns the function that stops.
 */
export function watchHaPath(onPath, win = typeof window === "undefined" ? null : window) {
  if (!win || !win.parent || win.parent === win) return () => {};
  let seen = null;
  const on = (e) => {
    if (e.source !== win.parent || (win.location && e.origin && e.origin !== win.location.origin) || !e.data || e.data.type !== "home-assistant/properties") return;
    const p = String((e.data.route && e.data.route.path) || "").replace(/\/+$/, "");
    if (p === seen) return;
    seen = p;
    if (p) onPath(p);
  };
  win.addEventListener("message", on);
  try {
    win.parent.postMessage({ type: "home-assistant/subscribe-properties" }, "*");
  } catch {
    /* outside the Home Assistant */
  }
  return () => win.removeEventListener("message", on);
}
