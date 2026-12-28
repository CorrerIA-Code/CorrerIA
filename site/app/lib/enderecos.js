// Os 8 apps e os endereços do site (/correria/<app>): o mesmo arquivo no servidor e no navegador (a casca.js).
export const RAIZ = "/correria";
/** O que vem antes do slug no nome da máquina (correria-resolvia): os apps tiram daí o /app/correria_resolvia deles. */
export const PREFIXO = "correria";

export const APPS = [
  { id: "correria", nome: "CorrerIA", slug: "correria" },
  { id: "cronologia", nome: "CronologIA", slug: "cronologia" },
  { id: "resolvia", nome: "ResolvIA", slug: "resolvia" },
  { id: "memoria", nome: "MemorIA", slug: "memoria" },
  { id: "gerencia", nome: "GerencIA", slug: "gerencia" },
  { id: "inventario", nome: "InventarIA", slug: "inventario" },
  { id: "economia", nome: "EconomIA", slug: "ofertas_do_bairro" },
  { id: "odisseia", nome: "OdisseIA", slug: "odisseia" },
];

const PAINEL = /^\/(?:app|hassio\/ingress)\/[a-z0-9]+_([a-z0-9_]+)(?=$|[/?#])/;

/** /app/<prefixo>_<slug>/<resto> (o endereço no Home Assistant) → /correria/<app>/<resto>; null quando não é de um app. */
export function doPainel(href) {
  const m = PAINEL.exec(String(href || ""));
  const app = m && APPS.find((a) => a.slug === m[1]);
  return app ? casca(app.id) + href.slice(m[0].length) : null;
}

/** O endereço de um app no site: o CorrerIA é a própria raiz. */
export const casca = (id) => (id === "correria" ? RAIZ : `${RAIZ}/${id}`);

/** /correria[/<app>][/<resto>] → {id, resto}; null fora daí. O que não é nome de app é um lugar dentro do CorrerIA. */
export function daCasca(caminho) {
  const m = /^\/correria(?:\/([^/]*)(\/.*)?)?$/.exec(caminho);
  if (!m) return null;
  const outro = APPS.find((a) => a.id !== "correria" && a.id === m[1]);
  if (outro) return { id: outro.id, resto: m[2] || "" };
  return { id: "correria", resto: caminho.slice(RAIZ.length).replace(/^\/$/, "") };
}
