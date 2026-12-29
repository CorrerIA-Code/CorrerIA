// Onde cada app atende, na rede de dentro, e o endereço da tela dele.
import crypto from "node:crypto";
import { APPS, PREFIXO } from "./addresses.js";

export * from "./addresses.js";

export const maquina = (app) => `${PREFIXO}-${app.slug.replaceAll("_", "-")}`;

/** Os apps deste site, cada um com o endereço dele na rede de dentro e a parte secreta do endereço da tela. demo: os da casa inventada, que são páginas prontas (demo.js). */
export function montar({ segredo, enderecos = {}, quais = null, demo = false }) {
  return APPS.filter((a) => !quais || quais.includes(a.id) || quais.includes(a.address)).map((a) => ({
    ...a,
    demo,
    url: demo ? "" : String(enderecos[a.id] || `http://${maquina(a)}:8099`).replace(/\/+$/, ""),
    // o formato do ingress do Home Assistant (/api/hassio_ingress/<token>), que os apps conferem antes de usar
    tela: `/api/hassio_ingress/${crypto.createHmac("sha256", segredo).update(`${demo ? "demo" : "tela"} ${a.id}`).digest("base64url")}`,
  }));
}
