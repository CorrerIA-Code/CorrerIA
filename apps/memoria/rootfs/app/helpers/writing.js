// The small rules of writing in the notebooks, shared by the screen (frontend) and the tools of the CorrerIA
// (ai/tools.js), so a sheet changed from the WhatsApp, the Claude or the Gemini comes out as if written here.
import { saidOfPhotos, spokenOf, photosOf, markdownLink, photoMark, noPhotos } from "./links.js";
import { fold, foldKeepSpaces } from "../shared/text.js";

/** O máximo de letras de uma folha: o servidor recusa mais, e a tela reparte (splitText). */
export const MAX_TEXT = 50000;

/** O texto como a busca o vê: sem acento nem maiúscula, com os espaços e as linhas juntos. */
export const folded = fold;

/**
 * O texto tem o que se procura? 2: a frase como foi escrita; 1: todas as palavras, em qualquer lugar e ordem («ração rex»
 * acha «Ração do Rex»); 0: falta alguma (ou não há o que procurar).
 */
export const didFind = (text, q) => foundIn(folded(text), folded(q));

/** O mesmo, com os dois já dobrados (a tela Folhas procura em todas as folhas da casa a cada letra). */
export function foundIn(text, sentence) {
  if (!sentence || !sentence.split(" ").every((p) => text.includes(p))) return 0;
  return text.includes(sentence) ? 2 : 1;
}

/**
 * O quanto a folha tem do que se procura, como no Procurar da tela: 3, a frase; 2, todas as palavras (no texto ou no que há nas fotos); 1, só
 * contando o nome do bloco («mercado leite» acha o leite nas folhas do Mercado); 0, falta alguma.
 */
export function sheetRank(p, blockName, q) {
  const text = folded(`${p.text}\n${saidOfPhotos(p)}`);
  const found = didFind(p.text, q) || foundIn(text, folded(q));
  if (found || !String(p.text || "").trim()) return found && found + 1;
  const words = folded(q).split(" ");
  const missing = words.filter((w) => !folded(blockName).includes(w));
  return missing.length < words.length && missing.every((w) => text.includes(w)) ? 1 : 0;
}

/** Onde o resto da folha tem o que se procura, para mostrar o trecho: a frase ou, sem ela, a palavra mais comprida das que o
 *  título não tem; -1: nenhuma. */
export function whereFound(rest, q, title = "") {
  const sentence = fold(q);
  const hay = foldKeepSpaces(rest);
  const inTitle = foldKeepSpaces(title);
  const words = sentence.split(" ").sort((a, b) => inTitle.includes(a) - inTitle.includes(b) || b.length - a.length);
  for (const t of [sentence, ...words]) if (t && hay.includes(t)) return hay.indexOf(t);
  return -1;
}

/** A folha achada pelo que há numa foto dela, e não só pelo texto: «Na foto: …», com a palavra à vista; senão, "". */
export function photoExcerpt(p, q) {
  const spokenList = p.fotos ? Object.values(spokenOf(p)).filter(Boolean) : [];
  if (!spokenList.length || !q || didFind(p.text, q) || !didFind(`${p.text}\n${spokenList.join("\n")}`, q)) return "";
  const text = folded(p.text);
  const onlyInPhoto = folded(q).split(" ").filter((x) => !text.includes(x)).join(" ") || q; // a frase que só fica inteira na foto
  const spoken = spokenList.find((d) => whereFound(d, onlyInPhoto) >= 0);
  const at = whereFound(spoken, onlyInPhoto);
  return `Na foto: ${at > 60 ? `…${spoken.slice(spoken.indexOf(" ", at - 30) + 1)}` : spoken}`;
}

/** The first line with text: the title of a sheet. */
export const firstLine = (text) => ((text || "").split("\n").find((l) => l.trim()) || "").trim();

/** Adds to the end of a sheet, on a new line (the card of the Conversa, Adicionar link). */
export function appendText(text, add) {
  const base = String(text || "").replace(/\s+$/, "");
  return base ? `${base}\n${add}` : String(add);
}

/** Adicionar link: the link (an address already checked by normalizeUrl) at the end of the sheet, with its name. */
export const appendLink = (text, url, name = "") => appendText(text, markdownLink(url, name));

/**
 * Caixas de marcar: a line that starts with ☐ is to do and with ☑ is done (also [ ] and [x], as other apps and the
 * IAs write lists). The box sits after the indent; the text of the item comes after a space.
 */
export const CHECK_RE = /^([ \t]*)(☐|☑|\[ \]|\[[xX]\])[ \t]?/;
export const CHECK_TODO = "☐";
export const CHECK_DONE = "☑";

/** The box of a line: {indent, done, len (of the indent, the box and the space)}, or null. */
export function checkOf(line) {
  const m = CHECK_RE.exec(String(line || ""));
  return m ? { indent: m[1], done: m[2] === CHECK_DONE || /x/i.test(m[2]), len: m[0].length } : null;
}

/** Whether the sheet has a box. */
export const hasChecks = (text) => String(text || "").split("\n").some((l) => CHECK_RE.test(l));

/** Marks (or unmarks) the box of the line n of the sheet; a line without a box stays as it is. */
export function toggleCheck(text, n) {
  const lines = String(text || "").split("\n");
  const c = lines[n] != null ? checkOf(lines[n]) : null;
  if (!c) return String(text || "");
  lines[n] = `${c.indent}${c.done ? CHECK_TODO : CHECK_DONE} ${lines[n].slice(c.len)}`;
  return lines.join("\n");
}

/**
 * Marca (ou desmarca) a caixa da linha `n`, se ela ainda diz `texto` (o texto dela, sem a caixa); com linhas novas em cima, a
 * caixa mais perto que diz isso. Nenhuma diz mais: null.
 */
export function setCheck(text, n, message, done) {
  const lines = String(text || "").split("\n");
  let at = -1;
  lines.forEach((l, i) => {
    const c = checkOf(l);
    if (c && l.slice(c.len) === message && (at < 0 || Math.abs(i - n) < Math.abs(at - n))) at = i;
  });
  if (at < 0) return null;
  return checkOf(lines[at]).done === !!done ? lines.join("\n") : toggleCheck(text, at);
}

/** A folha sem as linhas já marcadas (o Limpar marcados): {text, n (quantas saíram)}. */
export function withoutMarked(text) {
  const rows = String(text || "").split("\n");
  const theyStay = rows.filter((l) => !(checkOf(l) || {}).done);
  return { text: theyStay.join("\n"), n: rows.length - theyStay.length };
}

/** O texto com todas as caixas por marcar: o que foi escrito, sem o que foi marcado. */
export const uncheckAll = (text) =>
  String(text || "")
    .split("\n")
    .map((l) => {
      const c = checkOf(l);
      return c ? `${c.indent}${CHECK_TODO} ${l.slice(c.len)}` : l;
    })
    .join("\n");

/**
 * Um texto em pedaços que cabem numa folha, cada um cortado no fim de uma linha (numa linha maior que a folha, entre duas
 * palavras): [{de, texto}], em que `de` é a letra em que o pedaço começa. Só a quebra de linha (ou o espaço) do corte não vai.
 */
export function splitText(text, max = MAX_TEXT) {
  const out = [];
  let src = 0;
  while (text.length - src > max) {
    const dialog = text.slice(src, src + max + 1);
    let cutoff = dialog.lastIndexOf("\n");
    if (cutoff <= 0) cutoff = dialog.lastIndexOf(" ");
    let skips = 1;
    if (cutoff <= 0) {
      skips = 0;
      cutoff = /[\uD800-\uDBFF]/.test(dialog[max - 1]) ? max - 1 : max; // um emoji (duas letras no computador) não se parte
    }
    out.push({ de: src, texto: text.slice(src, src + cutoff) });
    src += cutoff + skips;
  }
  if (!out.length || text.slice(src).trim()) out.push({ de: src, texto: text.slice(src) });
  return out;
}

/** The first color of the palette nobody uses yet (a new block, a new category), or the fallback. */
export function freeColor(items, ids, fallback) {
  const used = new Set((items || []).map((x) => x.color));
  return ids.find((id) => !used.has(id)) || fallback;
}

/** As fotos (os ids) na linha do cursor (pos), se ela está em branco; na linha que já é de fotos, ao lado; nas outras, embaixo dela. */
export function putPhotos(text, pos, ids) {
  const s = String(text || "");
  const at = Math.max(0, Math.min(pos, s.length));
  const ini = at ? s.lastIndexOf("\n", at - 1) + 1 : 0;
  const lineBreak = s.indexOf("\n", at);
  const end = lineBreak < 0 ? s.length : lineBreak;
  const row = s.slice(ini, end);
  const brands = ids.map(photoMark).join(" ");
  if (!row.trim()) return s.slice(0, ini) + brands + s.slice(end);
  return `${s.slice(0, end)}${photosOf(row).length && !noPhotos(row) ? " " : "\n"}${brands}${s.slice(end)}`;
}

/** O texto sem uma foto; a linha que só tinha ela sai. */
export function takePhoto(text, id) {
  const m = photoMark(id);
  return String(text || "")
    .split("\n")
    .flatMap((l) => {
      if (!l.includes(m)) return [l];
      const r = l.split(` ${m}`).join("").split(`${m} `).join("").split(m).join("");
      return r.trim() ? [r] : [];
    })
    .join("\n");
}
