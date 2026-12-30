// Onde cada app atende, na rede de dentro, e o endereço da tela dele.
import crypto from "node:crypto";
import { APPS, PREFIX } from "./addresses.js";

export * from "./addresses.js";

export const machine = (app) => `${PREFIX}-${app.slug.replaceAll("_", "-")}`;

/** Os apps deste site, cada um com o endereço dele na rede de dentro e a parte secreta do endereço da tela. demo: os da casa inventada, que são páginas prontas (demo.js). */
export function build({ segredo: secret, enderecos: addresses = {}, quais: whichOnes = null, demo = false }) {
  return APPS.filter((a) => !whichOnes || whichOnes.includes(a.id) || whichOnes.includes(a.address)).map((a) => ({
    ...a,
    demo,
    url: demo ? "" : String(addresses[a.id] || `http://${machine(a)}:8099`).replace(/\/+$/, ""),
    // o formato do ingress do Home Assistant (/api/hassio_ingress/<token>), que os apps conferem antes de usar
    tela: `/api/hassio_ingress/${crypto.createHmac("sha256", secret).update(`${demo ? "demo" : "tela"} ${a.id}`).digest("base64url")}`,
  }));
}
