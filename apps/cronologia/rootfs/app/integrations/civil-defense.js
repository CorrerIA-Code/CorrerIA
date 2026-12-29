// Os alertas da Defesa Civil para a cidade da casa: a lista pública do IDAP, do governo federal. Ela passa de 15 MB, por causa do desenho das áreas:
// é lida aos pedaços, um alerta por vez, e só fica o que vale para a casa. Puro: a tela importa o endereço do que fazer.
import { semHtml } from "./inmet.js";

const MAX_LIST = 150 * 1024 * 1024;
const MAX_ALERT = 40 * 1024 * 1024;
const END = "</entry>";
const SEVERITY = { Minor: 1, Moderate: 1, Severe: 2, Extreme: 3 };
export const ADVICE_URL = "https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/saiba-como-agir";

/** A Defesa Civil usa o nome técnico do desastre («CORRIDAS DE MASSA - SOLO/LAMA»); aqui, o de todo dia. */
const EVENT_NAMES = [
  [/granizo/i, "Granizo"],
  [/tornado/i, "Tornado"],
  [/vendaval/i, "Vendaval"],
  [/chuvas? intensas?/i, "Chuva forte"],
  [/raios/i, "Tempestade de raios"],
  [/inunda/i, "Inundação"],
  [/enxurrada/i, "Enxurrada"],
  [/alagamento/i, "Alagamento"],
  [/deslizamento|corridas? de massa|quedas?, tombamentos?/i, "Deslizamento de terra"],
  [/barrage/i, "Risco em barragem"],
  [/onda de calor/i, "Onda de calor"],
  [/onda de frio|friagem|geada/i, "Onda de frio"],
  [/inc[eê]ndio/i, "Incêndio florestal"],
  [/umidade/i, "Ar muito seco"],
  [/ressaca|mar[eé]s? de tempestade/i, "Ressaca do mar"],
];

export function eventName(raw) {
  const known = EVENT_NAMES.find(([pattern]) => pattern.test(raw));
  if (known) return known[1];
  const last = raw.split(" - ").at(-1).trim().toLowerCase();
  return (last.charAt(0).toUpperCase() + last.slice(1)).slice(0, 60);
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
  const field = (name) => semHtml((new RegExp(`<${name}>([^<]*)</${name}>`).exec(slim) || [])[1]);
  const [id, event, grau] = [field("identifier"), field("event"), SEVERITY[field("severity")]];
  const [inicio, fim] = [Date.parse(field("onset") || field("sent")), Date.parse(field("expires"))];
  if (!id || !event || !grau || !(fim > inicio) || field("status") !== "Actual" || field("msgType") === "Cancel") return null;
  const headline = field("headline").replace(/^Defesa Civil:\s*/i, "");
  return {
    id: id.replace(/\D+/g, "-"),
    fonte: "defesa",
    evento: eventName(event),
    grau,
    inicio,
    fim,
    texto: (field("description") || headline).slice(0, 400),
    fazer: field("instruction").slice(0, 400),
    quem: field("senderName").slice(0, 80) || "Defesa Civil",
  };
}

/** Os alertas da lista que valem para a casa. chunks: os pedaços da resposta, na ordem. */
export async function readAlerts(chunks, place) {
  const decoder = new TextDecoder();
  const found = [];
  let [pending, tail, total] = [[], "", 0];
  for await (const chunk of chunks) {
    total += chunk.length;
    let text = decoder.decode(chunk, { stream: true });
    // o fim de um alerta pode vir partido entre dois pedaços: a procura começa no finzinho do anterior
    for (let at; (at = (tail + text).indexOf(END)) >= 0; tail = "") {
      const cut = at + END.length - tail.length;
      const alert = parseAlert(pending.join("") + text.slice(0, cut), place);
      if (alert) found.push(alert);
      pending = [];
      text = text.slice(cut);
    }
    pending.push(text);
    tail = (tail + text).slice(1 - END.length);
    if (total > MAX_LIST || pending.reduce((sum, part) => sum + part.length, 0) > MAX_ALERT) throw new Error("a lista veio grande demais");
  }
  if (!/<\/feed>\s*$/.test(pending.join("").slice(-40))) throw new Error("a lista veio pela metade");
  return found;
}
