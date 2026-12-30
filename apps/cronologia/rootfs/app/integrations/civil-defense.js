// Os alertas da Defesa Civil para a cidade da casa: a lista pública do IDAP, do governo federal. Ela passa de 15 MB, por causa do desenho das áreas:
// é lida aos pedaços, um alerta por vez, e só fica o que vale para a casa. O grau, o nome, o texto e o link saem do próprio alerta, no formato CAP 1.2.
import bundled from "../tables/disaster-names.json" with { type: "json" };
import { UnknownFormat, stripHtml } from "./inmet.js";
import { foldKeepSpaces } from "../shared/text.js";

export const ADDRESS = "civil_defense_alerts"; // na service-addresses.json
export const DOMAIN = "mdr.gov.br";
const MAX_LIST = 150 * 1024 * 1024;
const MAX_ALERT = 40 * 1024 * 1024;
const END = "</entry>";
// as gravidades do CAP; a que não está aqui (Unknown, ou uma nova) aparece como alta: melhor avisar do que calar
const SEVERITY = { Minor: 1, Moderate: 1, Severe: 2, Extreme: 3 };
const FIELDS = ["identifier", "event", "severity", "expires"];

/** Confere a tabela dos nomes ({nomes: [[trecho, nome]]}); lança no primeiro erro. */
export function checkNames(data) {
  const rows = data && data.nomes;
  if (!Array.isArray(rows) || !rows.length || rows.length > 200) throw new Error("os nomes dos desastres");
  for (const row of rows) if (!Array.isArray(row) || row.length !== 2 || !row.every((x) => typeof x === "string" && x.length > 2 && x.length <= 60) || row[0] !== foldKeepSpaces(row[0])) throw new Error(`os nomes dos desastres: ${row}`);
}
let names = [];
export function useNames(data) {
  names = data.nomes;
}
useNames(bundled.data);

/** A Defesa Civil usa o nome técnico do desastre («CORRIDAS DE MASSA - SOLO/LAMA»); aqui, o de todo dia. Sem ele na tabela, o que veio. */
export function eventName(raw) {
  const text = foldKeepSpaces(raw);
  const known = names.find(([piece]) => text.includes(piece));
  if (known) return known[1];
  const last = raw.split(" - ").at(-1).trim().toLowerCase();
  return (last.charAt(0).toUpperCase() + last.slice(1)).slice(0, 60);
}

/** O link do alerta, só num site do governo. */
function officialLink(address) {
  const url = URL.canParse(address) ? new URL(address) : null;
  return url && url.protocol === "https:" && url.hostname.endsWith(".gov.br") && !url.username ? url.href.slice(0, 300) : "";
}

/** O ponto está dentro do desenho? shape: «lat,lon lat,lon …». */
export function isInside(shape, { lat, lon }) {
  let inside = false;
  let previous = null;
  const corners = shape.trim().split(/\s+/);
  for (const corner of [corners.at(-1), ...corners]) {
    const [y, x] = corner.split(",").map(Number);
    if (previous && y > lat !== previous.y > lat && lon < ((previous.x - x) * (lat - y)) / (previous.y - y) + x) inside = !inside;
    previous = { x, y };
  }
  return inside;
}

/** place: {ibge, points: [{lat, lon}]}. O alerta com o código das cidades vale só para elas; o do estado todo não traz código, e quem diz é o
 *  desenho da área. */
function reaches(entry, place) {
  const codes = [...entry.matchAll(/<valueName>IBGE<\/valueName>\s*<value>(\d+)<\/value>/g)].map(([, code]) => code);
  if (codes.length) return codes.includes(place.ibge);
  for (const [, shape] of entry.matchAll(/<polygon>([^<]*)<\/polygon>/g)) if (place.points.some((point) => isInside(shape, point))) return true;
  return false;
}

/** Um alerta da lista, ou null: o de outro lugar, o de teste, o cancelado e o que veio pela metade. */
function parseAlert(entry, place) {
  if (!reaches(entry, place)) return null;
  const slim = entry.replace(/<polygon>[^<]*<\/polygon>/g, "");
  const field = (name) => stripHtml((new RegExp(`<${name}>([^<]*)</${name}>`).exec(slim) || [])[1]);
  const [id, event, degree] = [field("identifier"), field("event"), SEVERITY[field("severity")] || 2];
  const [start, end] = [Date.parse(field("onset") || field("sent")), Date.parse(field("expires"))];
  if (!id || !event || !(end > start) || field("status") !== "Actual" || field("msgType") === "Cancel") return null;
  const link = officialLink(field("web"));
  const headline = field("headline").replace(/^Defesa Civil:\s*/i, "");
  return {
    id: id.replace(/\D+/g, "-"),
    fonte: "defesa",
    evento: eventName(event),
    grau: degree,
    inicio: start,
    fim: end,
    texto: (field("description") || headline).slice(0, 400),
    fazer: field("instruction").slice(0, 400),
    quem: field("senderName").slice(0, 80) || "Defesa Civil",
    ...(link ? { link } : {}),
  };
}

/** Os alertas da lista que valem para a casa. chunks: os pedaços da resposta, na ordem; size(bytes): o tamanho dela inteira. */
export async function readAlerts(chunks, place, size = () => {}) {
  const decoder = new TextDecoder();
  const found = [];
  let [pending, tail, total, all, known] = [[], "", 0, 0, 0];
  for await (const chunk of chunks) {
    total += chunk.length;
    let text = decoder.decode(chunk, { stream: true });
    // o fim de um alerta pode vir partido entre dois pedaços: a procura começa no finzinho do anterior
    for (let at; (at = (tail + text).indexOf(END)) >= 0; tail = "") {
      const cut = at + END.length - tail.length;
      const entry = pending.join("") + text.slice(0, cut);
      all += 1;
      if (FIELDS.every((name) => entry.includes(`<${name}>`))) known += 1;
      const alert = parseAlert(entry, place);
      if (alert) found.push(alert);
      pending = [];
      text = text.slice(cut);
    }
    pending.push(text);
    tail = (tail + text).slice(1 - END.length);
    if (total > MAX_LIST || pending.reduce((sum, part) => sum + part.length, 0) > MAX_ALERT) throw new Error("a lista veio grande demais");
  }
  const end = pending.join("");
  if (!/<\/feed>\s*$/.test(end.slice(-40))) throw /<\/(?!html>)[\w:]+>\s*$/i.test(end.slice(-60)) ? new UnknownFormat("a lista veio em outro formato") : new Error("a lista veio pela metade");
  size(total);
  if (known < all / 2) throw new UnknownFormat(`a lista mudou: ${all - known} de ${all} alertas sem ${FIELDS.join(", ")}`);
  return found;
}
