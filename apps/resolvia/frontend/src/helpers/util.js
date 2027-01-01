// Pure helpers: features, palette, dates, links, names.
import { holiday } from "../../../rootfs/app/shared/holidays.js";
import { FAILED_MSG, NO_CONNECTION } from "../shared/phrases.js";
import { PALETTE, hexToRgba, fold, ymd, hm, fromYmd, inColumns } from "../shared/basics.js";
export { PALETTE, hexToRgba, fold, foldKeepLength, brands, clip, ymd, hm, fromYmd, greeting, prepareImage, inColumns } from "../shared/basics.js";
export { visibleHeight } from "../shared/frame-height.js";
export { FAILED_MSG, NO_CONNECTION, NO_ANSWER, noSentence } from "../shared/phrases.js";

export const F = {
  CREATE: 1,
  DELETE: 2,
  UPDATE: 4,
  MOVE: 8,
  DUE_DATE: 16,
  DUE_DATETIME: 32,
  DESCRIPTION: 64,
};

export const has = (features, flag) => ((features || 0) & flag) === flag;
// Lists without a chosen color cycle through these (the warm ones first).
const AUTO_COLORS = ["vermelho", "coral", "rosa", "laranja", "lilas", "ouro"];
// Colors saved before that left the palette: by their fill, to find the nearest one
const OLD_COLORS = { framboesa: "#E8508A" };

const rgb = (hex) => {
  const n = parseInt(hex.replace("#", ""), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
};

/** The color of the palette nearest to a hex color (by the distance of red, green and blue). */
export function nearestColor(hex) {
  const [r, g, b] = rgb(hex);
  let best = PALETTE[0];
  let dist = Infinity;
  for (const c of PALETTE) {
    const [r2, g2, b2] = rgb(c.fill);
    const d = (r - r2) ** 2 + (g - g2) ** 2 + (b - b2) ** 2;
    if (d < dist) [best, dist] = [c, d];
  }
  return best;
}

/** A color of the palette by its id; a saved color that is no longer in it (or a hex) becomes the nearest one. */
export const colorById = (id) => {
  const c = PALETTE.find((x) => x.id === id);
  if (c || typeof id !== "string") return c;
  const hex = OLD_COLORS[id] || (/^#[0-9a-f]{6}$/i.test(id) ? id : null);
  return hex ? nearestColor(hex) : undefined;
};
export const autoColor = (index) => colorById(AUTO_COLORS[index % AUTO_COLORS.length]);

/** Sem cor (Personalizar): the list in the colors of the theme, no palette color. */
export const NO_COLOR = { id: "sem", label: "Sem cor", fill: "", ink: "", none: true };

export function colorVars(color, dark, prefix = "c") {
  if (color && color.none) return `--${prefix}:var(--rv-text-2);--${prefix}i:var(--rv-text-2);--${prefix}s:var(--rv-surface-2);`;
  // No escuro também 0,15 (era 0,17): o vermelho na etiqueta de uma lista tinha 4,4:1, e a letra precisa de 4,5
  return `--${prefix}:${color.fill};--${prefix}i:${dark ? color.claro || color.fill : color.ink};--${prefix}s:${hexToRgba(color.fill, 0.15)};`;
}

export const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

// ---------- Tarefa ou item

/** De que tipo são as listas (uma ou várias): "item", "tarefa" ou "", com os dois tipos ou sem saber. */
const kindOf = (lists) => {
  const kinds = new Set([].concat(lists || []).filter(Boolean).map((l) => (l.shopping ? "item" : "tarefa")));
  return kinds.size === 1 ? [...kinds][0] : "";
};

/** A lista de compras tem itens; as outras, tarefas. Com listas dos dois tipos, a frase que serve para as duas (both). */
export const taskOrItem = (lists, task, item, both = task) => ({ tarefa: task, item })[kindOf(lists)] || both;

/** «3 tarefas» ou «3 itens»; did diz o que houve («3 tarefas apagadas», «3 itens apagados»). Com os dois tipos, «3 marcados» (both) ou «3 apagados». */
export function countOf(lists, n, did = "", both = did || "marcado") {
  const [one, many] = { tarefa: ["tarefa", "tarefas"], item: ["item", "itens"] }[kindOf(lists)] || ["", ""];
  const verb = !one ? both : one === "tarefa" ? did.replace(/o$/, "a") : did;
  return [n, n === 1 ? one : many, verb && `${verb}${n === 1 ? "" : "s"}`].filter((x) => x !== "").join(" ");
}

// ---------- Agrupar por De quem é

/** The groups of Minhas listas: [{key, name, icon, lists, off}], in order. how: "quem" (each person A–Z, then De todos),
 *  "dispositivo" (the device with more pending first, the local lists last) or "nenhum" (one card, Listas). The lists
 *  turned off (off) go in the card of their group; without that card, in the last one. */
export function groupLists(lists, off, how) {
  const groups = [];
  const keyOf = (l) => (how === "quem" ? (l.owner ? fold(l.owner.trim()) : "") : l.group || "");
  if (how === "quem" || how === "dispositivo") {
    const people = new Map();
    if (how === "quem") for (const l of [...lists, ...off]) if (l.owner && !people.has(keyOf(l))) people.set(keyOf(l), l.owner.trim());
    for (const l of lists) {
      const k = keyOf(l);
      let g = groups.find((x) => x.key === k);
      if (!g) groups.push((g = { key: k, lists: [] }));
      g.lists.push(l);
    }
    for (const g of groups) {
      g.name = how === "quem" ? people.get(g.key) || "De todos" : g.key || (groups.length > 1 ? "Listas locais" : "Listas");
      g.icon = how === "quem" ? (g.key ? "user-round" : "users") : g.key ? "layout-list" : "list-checks";
    }
    const pend = (g) => g.lists.reduce((n, l) => n + (l.pending || 0), 0);
    if (how === "quem") groups.sort((a, b) => (a.key ? 0 : 1) - (b.key ? 0 : 1) || a.name.localeCompare(b.name, "pt-BR"));
    else groups.sort((a, b) => pend(b) - pend(a) || (a.key ? 1 : 0) - (b.key ? 1 : 0));
  } else if (lists.length) groups.push({ key: "", name: "Listas", icon: "list-checks", lists });
  for (const g of groups) g.off = [];
  if (off.length && !groups.length) groups.push({ key: "", name: "Listas", icon: "list-checks", lists: [], off: [] });
  for (const l of off) (groups.find((x) => how !== "nenhum" && x.key === keyOf(l)) || groups[groups.length - 1]).off.push(l);
  return groups;
}

/** The hits of Buscar by whose list they are in: [{id, name, icon, rows: [{l, i}]}], each person (A–Z), then De todos.
 *  results: [{l, hits}] (the lists, each with the items found in it). */
export function whoseGroups(results, whose = (l) => l.owner || "") {
  const by = new Map();
  const names = new Map();
  for (const { l, hits } of results) {
    for (const i of hits) {
      const name = whose(l, i).trim(); // A tarefa dividida é da pessoa dela; as outras, do dono da lista
      const k = name ? fold(name) : "";
      if (k && !names.has(k)) names.set(k, name);
      (by.has(k) ? by.get(k) : by.set(k, []).get(k)).push({ l, i });
    }
  }
  const people = [...names.entries()].sort((a, b) => a[1].localeCompare(b[1], "pt-BR"));
  return [
    ...people.map(([k, n]) => ({ id: `quem:${k}`, name: n, icon: "user-round", rows: by.get(k) })),
    ...(by.has("") ? [{ id: "quem:", name: "De todos", icon: "users", rows: by.get("") }] : []),
  ];
}

/** O campo de número: um campo de texto com inputmode="numeric"; o que não é número sai ao digitar. e: o evento input; devolve só os dígitos. */
export const numberOnly = (e) => {
  const v = e.target.value.replace(/\D/g, "");
  if (v !== e.target.value) e.target.value = v;
  return v;
};

/** A chave de um item na lista: o uid ou, sem ele, o nome. */
export const keyOf = (item) => item.uid || item.summary;
export const isDone = (item) => item.status === "completed";
/** A alça de arrastar só aparece com mais de um item pendente para trocar de lugar. */
export const hasOrder = (items) => items.filter((i) => !isDone(i)).length > 1;

// ---------- O pedido que não deu certo ----------

/** O pedido não chegou (o TypeError é o do navegador: «Failed to fetch» nunca vai para a tela). */
export const noConnection = (err) => err instanceof TypeError || ["disconnected", "ha_fora"].includes(err && err.code);
/** O pedido não chegou, ou a resposta não veio (a fila do offline-queue.js guarda para depois). */
export const fromNet = (err) => noConnection(err) || (err && err.code) === "timeout";
/** O número de um pedido: mandado de novo, o servidor sabe que é o mesmo (services/only-once.js). */
export const number = () => [...globalThis.crypto.getRandomValues(new Uint8Array(10))].map((b) => b.toString(16).padStart(2, "0")).join("");
/** O que dizer a quem pediu: sem conexão, a frase da família; senão, o que o servidor respondeu. O erro do navegador (tem um
 *  nome só dele: «NotReadableError») e o sem mensagem viram a frase, e a mensagem vai para o registro do navegador. */
export function why(err, sentence = FAILED_MSG) {
  if (noConnection(err)) return NO_CONNECTION;
  if (err && err.message && (!err.name || err.name === "Error")) return err.message;
  console.warn(err);
  return sentence;
}
/** As respostas que já dizem tudo (o que houve e o que fazer): vão para a tela como vieram. */
const WHOLE = ["timeout", "unauthorized", "unavailable", "no_copy", "nao_abriu", "sessao", "app_fora"];
/** O que não foi e o porquê: «Os pontos não foram. Sem conexão…»; sem um porquê, «Os pontos não foram. Tente de novo.» */
export function withWhy(before, err) {
  const sentence = why(err);
  return `${before} ${sentence === FAILED_MSG ? "Tente de novo." : sentence}`;
}
/** O aviso do que não foi: «Não consegui importar.» e o porquê; ou só a frase, quando ela já diz tudo (sem conexão, quem
 *  administra). */
export const failedMsg = (before, err) => (noConnection(err) || WHOLE.includes(err && err.code) ? why(err) : withWhy(before, err));
/** No meio de um salvar (save.js), o que não foi (oque: «os pontos») entra na conta dele, que diz tudo junto; fora de um,
 *  o aviso de baixo diz na hora (texto). */
export function didNotSave(host, err, what = "", text = "") {
  if (host._salvando) host._salvando.faltou.push({ oque: what, porque: why(err), rede: fromNet(err) });
  else host._showToast(text || why(err));
}

// ---------- lists ----------

export function listMeta(hass, entityId) {
  const st = hass.states[entityId];
  const friendly = (st && st.attributes && st.attributes.friendly_name) || entityId.split(".")[1].replace(/_/g, " ");
  const ent = hass.entities && hass.entities[entityId];
  const dev = ent && ent.device_id && hass.devices ? hass.devices[ent.device_id] : undefined;
  const devName = dev ? dev.name_by_user || dev.name : undefined;
  let name = friendly;
  let group = devName || null;
  if (devName && friendly.toLowerCase().startsWith(devName.toLowerCase() + " ")) {
    name = friendly.slice(devName.length + 1);
  }
  name = name.charAt(0).toUpperCase() + name.slice(1);
  return { name, group };
}

const ICON_RULES = [
  [/shopping|compra|mercado|supermerc|feira/, "shopping-cart"],
  [/problem|erro|alerta|falha/, "triangle-alert"],
  [/update|atualiza/, "download"],
  [/hacs|addon|add-on|integra/, "package"],
  [/casa|home|lar\b/, "house"],
  [/conserto|manuten|reparo|obra/, "wrench"],
  [/trabalho|work|job|cliente/, "briefcase"],
  [/estudo|curso|faculdade|escola/, "graduation-cap"],
  [/leitura|livro|book/, "book-open"],
  [/viagem|trip|travel|ferias|férias/, "plane"],
  [/remedio|remédio|saude|saúde|farmacia/, "pill"],
  [/treino|academia|gym|exerc/, "dumbbell"],
  [/presente|gift|aniversar/, "gift"],
  [/ideia|idea/, "lightbulb"],
  [/receita|comida|jantar|almoço|almoco/, "utensils"],
  [/jardim|planta|horta/, "flower-2"],
  [/carro|auto/, "car"],
  [/\bpets?\b|cachorro|dog\b/, "dog"],
  [/gato|cat\b/, "cat"],
  [/filme|serie|série|tv/, "tv"],
  [/jogo|game/, "gamepad-2"],
  [/conta|financ|dinheiro|pagar/, "wallet"],
];

export function guessIcon(text) {
  const t = fold(text);
  for (const [re, icon] of ICON_RULES) if (re.test(t)) return icon;
  return "list-checks";
}

export const LIST_ICONS = [
  "list-checks", "shopping-cart", "house", "wrench", "package", "download",
  "triangle-alert", "briefcase", "graduation-cap", "book-open", "lightbulb", "star",
  "heart", "gift", "plane", "pill", "dumbbell", "utensils", "flower-2", "car",
  "dog", "cat", "tv", "gamepad-2", "headphones", "wallet", "baby", "cpu",
  "monitor", "sparkles", "flame", "zap",
];
// o nome de cada ícone, para quem lê a tela e para o campo fechado («Ícone · Lista»), em português
export const ICON_NAMES = {
  "list-checks": "Lista", "shopping-cart": "Carrinho", house: "Casa", wrench: "Ferramenta", package: "Pacote", download: "Baixar",
  "triangle-alert": "Alerta", briefcase: "Trabalho", "graduation-cap": "Estudos", "book-open": "Livro", lightbulb: "Ideia", star: "Estrela",
  heart: "Coração", gift: "Presente", plane: "Viagem", pill: "Remédio", dumbbell: "Academia", utensils: "Cozinha", "flower-2": "Flor", car: "Carro",
  dog: "Cachorro", cat: "Gato", tv: "Televisão", "gamepad-2": "Jogos", headphones: "Música", wallet: "Carteira", baby: "Bebê", cpu: "Tecnologia",
  monitor: "Computador", sparkles: "Brilho", flame: "Fogo", zap: "Energia",
};

// ---------- dates ----------

const WEEKDAYS = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];
const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

export function addDays(date, n) {
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  d.setDate(d.getDate() + n);
  return d;
}

/** Normalize an item's `due` (date or ISO datetime) into local parts. */
export function parseDue(due) {
  if (!due) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(due)) {
    const d = fromYmd(due);
    return { date: due, time: null, at: new Date(d.getFullYear(), d.getMonth(), d.getDate(), 23, 59, 59) };
  }
  const at = new Date(due);
  if (isNaN(at)) return null;
  return { date: ymd(at), time: hm(at), at };
}

export function dayDiff(dateStr, now = new Date()) {
  const a = fromYmd(dateStr);
  const b = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((a - b) / 86400000);
}

export function shortDate(dateStr, now = new Date()) {
  const d = fromYmd(dateStr);
  const base = `${d.getDate()} ${MONTHS[d.getMonth()]}`;
  return d.getFullYear() === now.getFullYear() ? base : `${base} ${d.getFullYear()}`;
}

/** Human label + tone for a due value. */
export function dueInfo(due, now = new Date()) {
  const p = parseDue(due);
  if (!p) return null;
  const diff = dayDiff(p.date, now);
  const overdue = p.at < now;
  let text;
  if (diff === 0) text = "Hoje";
  else if (diff === 1) text = "Amanhã";
  else if (diff === -1) text = "Ontem";
  else if (diff > 1 && diff < 7) text = WEEKDAYS[fromYmd(p.date).getDay()];
  // O que venceu há pouco não leva o ano (em janeiro, o «30 dez 2026» era cortado ao lado do Adiar)
  else text = shortDate(p.date, diff < 0 && diff > -120 ? fromYmd(p.date) : now);
  if (p.time) text += `, ${p.time}`;
  // O prazo num feriado nacional diz qual (o que já passou, não; o nome cortava a data na linha do Adiar)
  const holidayDay = holiday(p.date);
  if (holidayDay && diff >= 0) text += ` · ${holidayDay}`;
  const tone = overdue ? "late" : diff === 0 ? "today" : diff <= 2 ? "soon" : "later";
  return { ...p, diff, overdue, text, tone, holiday: holidayDay };
}

export function quickDates(now = new Date()) {
  const dow = now.getDay();
  const toSat = (6 - dow + 7) % 7 || 7;
  const toMon = (1 - dow + 7) % 7 || 7;
  const picks = [
    { label: "Hoje", date: ymd(now) },
    { label: "Amanhã", date: ymd(addDays(now, 1)) },
  ];
  if (toSat > 1) picks.push({ label: "Sábado", date: ymd(addDays(now, toSat)) });
  if (toMon > 1) picks.push({ label: "Próx. semana", date: ymd(addDays(now, toMon)) });
  return picks;
}

/**
 * The times of a box of choice, from half to half an hour ("00:00" … "23:30"), 24 hours, without AM/PM (the window
 * of the phone shows it). `cur`, a time out of that step (07:15, from before), goes in its place.
 */
export function timeSlots(cur = null) {
  const out = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, "0")}:${k % 2 ? "30" : "00"}`);
  if (/^([01]\d|2[0-3]):[0-5]\d$/.test(cur || "") && !out.includes(cur)) {
    out.push(cur);
    out.sort();
  }
  return out;
}

// ---------- links ----------

const URL_RE = /\bhttps?:\/\/[^\s<>"'`]+/gi;

export function prettyUrl(url) {
  let u;
  try {
    u = new URL(url);
  } catch {
    return { label: url, icon: "link" };
  }
  const host = u.hostname.replace(/^www\./, "");
  const parts = u.pathname.split("/").filter(Boolean);
  if (host === "github.com" && parts.length >= 2) {
    return { label: `${parts[0]}/${parts[1]}`, icon: "git-fork" };
  }
  let last = parts.length ? parts[parts.length - 1] : "";
  try {
    last = decodeURIComponent(last);
  } catch {
    /* keep raw */
  }
  last = last.replace(/\.(html?|php|aspx?)$/i, "").replace(/[-_+]+/g, " ").trim();
  if (last && last.length > 2 && !/^\d+$/.test(last)) {
    return { label: `${host} › ${last}`, icon: "link" };
  }
  return { label: host, icon: "link" };
}

/** Split text into plain and link segments. */
export function splitLinks(text) {
  const out = [];
  let last = 0;
  const s = text || "";
  for (const m of s.matchAll(URL_RE)) {
    let url = m[0];
    const trail = url.match(/[.,;:!?)\]}]+$/);
    if (trail) url = url.slice(0, -trail[0].length);
    if (m.index > last) out.push({ text: s.slice(last, m.index) });
    out.push({ url, ...prettyUrl(url) });
    last = m.index + url.length;
  }
  if (last < s.length) out.push({ text: s.slice(last) });
  return out;
}

// ---------- import (no AI) ----------

// a list number ("1.", "2)", "3-") goes; a quantity or a range ("1.5 kg", "2-3 tomates") stays
const BULLET = /^(\s*([-*•·▪◦‣–—>]|\d{1,3}[.)-](?!\d)|\[[ xX✓✔]?\]|[☐☑✅✔️🔲🔳⬜]))+\s*/u;
// WhatsApp exports: "[18/10/26, 20:15] Fulano: texto" or "18/10/2026 20:15 - Fulano: texto"
const CHAT_PREFIX = /^\[?\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?,?\s+\d{1,2}:\d{2}(?::\d{2})?\]?\s*(?:-\s*)?[^:]{1,40}:\s*/;

/** Split a pasted message into items without AI. */
export function parseListText(text) {
  let lines = (text || "")
    .split(/\r?\n/)
    .map((l) => l.replace(CHAT_PREFIX, "").trim())
    .filter(Boolean);
  if (lines.length === 1 && /[,;]|\se\s/i.test(lines[0])) {
    const one = lines[0].replace(/^[^:,;]{0,40}:\s*/, ""); // "compra: leite, ovos e pão"
    lines = one.split(/\s*(?:;|,(?!\d)|(?<!\d),)\s*|\s+e\s+/i); // a vírgula entre dois números é da quantidade: «1,5 kg de carne»
  }
  const seen = new Set();
  const out = [];
  for (let l of lines) {
    if (/^\s*(?:[-*•]\s*)?(?:\[[xX✓✔]\]|[☑✅✔])/u.test(l)) continue; // already done
    l = l.replace(BULLET, "").replace(/[.;,]+$/, "").trim();
    if (!l || l.length < 2 || /^~.*~$/.test(l)) continue; // skip empty and ~struck~ lines
    l = l.charAt(0).toUpperCase() + l.slice(1);
    const k = l.toLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(l); // inteira: a comprida se divide ao entrar na lista (helpers/long-name.js)
  }
  return out;
}
/** A partir de que largura do campo (em px) cabe cada número de colunas: [largura, colunas]. */
const bands = (sel, src) =>
  src.map(([px, n], i) => `@container escolhas (min-width: ${px}px)${src[i + 1] ? ` and (max-width: ${src[i + 1][0] - 0.02}px)` : ""} { ${inColumns(sel, n)} }`).join("\n");
/** 152 px por escolha (106 nos pontos), com 8 px entre elas. Com menos de 312 px, uma embaixo da outra. */
export const CHOICES_CSS = [
  bands(".chip-row.grid:not(.rep-modes, .pts-row)", [[312, 2], [472, 3], [632, 4], [792, 5], [952, 6]]),
  bands(".chip-row.grid.pts-row", [[0, 2], [333, 3], [446, 4]]),
].join("\n");
