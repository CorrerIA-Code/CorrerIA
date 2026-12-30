// O endereço do app no Home Assistant, para o Abrir dos avisos e o Atalho no celular.
import os from "node:os";

/** Address of this app in Home Assistant, for the alert's "open" and Opções › Atalho no celular: /app/<slug> since HA
 * 2026.2 (the old /hassio/ingress/<slug> now opens the default dashboard). Hostname a1b2c3d4-cronologia -> slug
 * a1b2c3d4_cronologia (CRONOLOGIA_HOST takes the place of the hostname in the tests); outside Home Assistant, null. */
export function ingressUrl(h = process.env.CRONOLOGIA_HOST || os.hostname()) {
  return /^[a-z0-9]+-cronologia$/.test(h) ? `/app/${h.replace("-", "_")}` : null;
}

/** The app opened on Recompensas (the app reads ?aba= on the page around it). */
export function rewardsUrl() {
  const u = ingressUrl();
  return u ? `${u}?aba=recompensas` : null;
}
