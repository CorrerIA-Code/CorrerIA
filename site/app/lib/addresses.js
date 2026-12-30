// Os 8 apps e os endereços do site (/correria/<app>): o mesmo arquivo no servidor e no navegador (a shell.js). Em Python: tools/modules.py.
export const ROOT = "/correria";
/** O que vem antes do slug no nome da máquina (correria-resolvia): os apps tiram daí o /app/correria_resolvia deles. */
export const PREFIX = "correria";

/** id: o nome gravado nas casas (a pasta em dados/ e em share/, o SITE_QUAIS). address: o nome no endereço e a pasta em apps/, quando não é o id. */
export const APPS = [
  { id: "correria", nome: "CorrerIA", slug: "correria" },
  { id: "cronologia", nome: "CronologIA", slug: "cronologia" },
  { id: "resolvia", nome: "ResolvIA", slug: "resolvia" },
  { id: "memoria", nome: "MemorIA", slug: "memoria" },
  { id: "gerencia", nome: "GerencIA", slug: "gerencia" },
  { id: "inventario", address: "inventaria", nome: "InventarIA", slug: "inventario" },
  { id: "economia", nome: "EconomIA", slug: "ofertas_do_bairro" },
  { id: "odisseia", nome: "OdisseIA", slug: "odisseia" },
];

const PANEL_UI = /^\/(?:app|hassio\/ingress)\/[a-z0-9]+_([a-z0-9_]+)(?=$|[/?#])/;
/** Um endereço com o id de um app que hoje abre por outro nome: há atalhos e etiquetas impressas com ele. */
const OLD = /^\/correria\/([a-z]+)(?=$|[/?#])/;

/** /app/<prefixo>_<slug>/<resto> (o endereço no Home Assistant) ou um endereço de antes → /correria/<app>/<resto>; null quando não é um deles. */
export function ofPanel(href) {
  const panel = PANEL_UI.exec(String(href || "")), m = panel || OLD.exec(String(href || ""));
  const app = m && APPS.find((a) => (panel ? a.slug === m[1] : a.address && a.id === m[1]));
  return app ? shellUi(app.id) + href.slice(m[0].length) : null;
}

/** O endereço de um app no site: o CorrerIA é a própria raiz. */
export const shellUi = (id) => (id === "correria" ? ROOT : `${ROOT}/${APPS.find((a) => a.id === id)?.address || id}`);

/** /correria[/<app>][/<resto>] → {id, resto}; null fora daí. O que não é nome de app é um lugar dentro do CorrerIA. */
export function ofShell(path) {
  const m = /^\/correria(?:\/([^/]*)(\/.*)?)?$/.exec(path);
  if (!m) return null;
  const other = m[1] && APPS.find((a) => a.id !== "correria" && [a.id, a.address].includes(m[1]));
  if (other) return { id: other.id, resto: m[2] || "" };
  return { id: "correria", resto: path.slice(ROOT.length).replace(/^\/$/, "") };
}
