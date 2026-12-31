// Importar arquivos de texto (.txt e .md), no servidor e na tela (que mostra antes o que vai entrar): cada arquivo vira um bloco e cada título ##,
// uma folha. O arquivo de texto que o app exporta (data.js toMarkdown) volta com a categoria, de quem é, os horários e a data de cada folha. Sem
// nada do Node: a tela também usa.
import { normTime } from "./schedule.js";
import { linksToText } from "../helpers/links.js";
import { CHECK_DONE, CHECK_TODO, splitText, folded } from "../helpers/writing.js";
import { NAME } from "../shared/text-sizes.js";

const SHEET_RE = /^## Folha \d+ · (\d{2})\/(\d{2})\/(\d{4}) (\d{2}):(\d{2})(?: · às (.+))?$/;
const DAY_RE = /^(\d{2})\/(\d{2})\/(\d{4})/;
const DATE_RANGES = { manhã: "manha", tarde: "tarde", noite: "noite" };

/** O texto de um arquivo (os bytes dele): UTF-8, UTF-16 ou a letra antiga do Windows. null: não é um arquivo de texto. */
export function textOf(bytes) {
  const b = new Uint8Array(bytes);
  const le = (letter, fatal = false) => new TextDecoder(letter, { fatal }).decode(b);
  let text;
  if (b[0] === 0xff && b[1] === 0xfe) text = le("utf-16le");
  else if (b[0] === 0xfe && b[1] === 0xff) text = le("utf-16be");
  else {
    try {
      text = le("utf-8", true);
    } catch {
      text = le("windows-1252");
    }
  }
  return text.includes("\u0000") ? null : text;
}

const hourList = (s) => [...new Set(String(s || "").split(",").map((t) => normTime(t.trim())).filter(Boolean))].sort();
const data = (day, month, year, h = 0, min = 0) => new Date(+year, +month - 1, +day, +h, +min).getTime() || 0;

/** O começo do arquivo do app: a categoria, de quem é, quando foi arquivado e quando o bloco abre sozinho. */
function header(rows) {
  const out = { categoria: "", dono: "", arquivado: 0, periodos: [], horarios: [] };
  for (const l of rows) {
    const [, field, value] = /^(Categoria: |De quem é: |Arquivado em |Abre sozinho: )(.+)$/.exec(l) || [];
    if (field === "Categoria: ") out.categoria = value.trim();
    else if (field === "De quem é: ") out.dono = value.trim();
    else if (field === "Arquivado em ") out.arquivado = data(...(DAY_RE.exec(value) || []).slice(1));
    else if (field) {
      const parts = value.split(",").map((x) => x.trim());
      out.periodos = parts.map((x) => DATE_RANGES[x.replace(/ \(.*$/, "")]).filter(Boolean);
      out.horarios = hourList(value);
    }
  }
  return out;
}

/** As linhas em folhas: antes do primeiro título e uma para cada um. `titulo(linha)` dá o que é a folha dali (ou nada); codigo: um ``` começa um trecho de código. */
function distribute(rows, title, { codigo: hasCode = true } = {}) {
  const out = [{ de: null, linhas: [] }];
  let code = false; // entre ```, um ## é parte do texto
  for (const l of rows) {
    if (hasCode && /^\s*(```|~~~)/.test(l)) code = !code;
    const src = code ? null : title(l);
    if (src) out.push({ de: src, linhas: [] });
    else out.at(-1).linhas.push(l);
  }
  return out;
}

const noBorders = (rows) => rows.join("\n").replace(/^(?:[ \t]*\n)+/, "").trimEnd();

/** Um arquivo: {nome, categoria, dono, arquivado, periodos, horarios, folhas: [{texto, criada, horarios}]}; null: em branco. */
export function readText(file, text) {
  // A foto do .md de um backup volta a ser a marca da folha
  const rows = String(text || "").replace(/\r\n?/g, "\n").replace(/!\[Foto\]\(\.\.\/fotos\/([a-z0-9]{7}[hvq])\.jpg\)/g, "[Foto $1]").split("\n");
  const first = rows.findIndex((l) => l.trim());
  const name = first < 0 ? null : /^#\s+(.+?)(?:\s+#+)?\s*$/.exec(rows[first]);
  const rest = name ? rows.slice(first + 1) : rows;
  let sheets;
  let hdr = header([]);
  if (name && rest.some((l) => SHEET_RE.test(l))) {
    const [before, ...parts] = distribute(rest, (l) => SHEET_RE.exec(l), { codigo: false }); // numa folha daqui, «~~~~» é só um risco
    hdr = header(before.linhas);
    sheets = parts.map(({ de: src, linhas: ls }, i) => {
      // entre uma folha e a outra, o app escreve uma linha com ---
      const t = noBorders(ls);
      return { texto: i < parts.length - 1 ? t.replace(/(?:^|\n)---$/, "").trimEnd() : t, criada: data(...src.slice(1, 6)), horarios: hourList(src[6]) };
    });
  } else {
    sheets = distribute(rest, (l) => /^##\s+(.+?)(?:\s+#+)?\s*$/.exec(l)).map(({ de: src, linhas: ls }) => {
      const t = noBorders(ls).replace(/^([ \t]*)[-*+][ \t]+\[([ xX])\][ \t]?/gm, (_, gap, x) => `${gap}${x === " " ? CHECK_TODO : CHECK_DONE} `);
      return { texto: [src ? src[1] : "", t].filter(Boolean).join("\n"), criada: 0, horarios: [] };
    });
  }
  sheets = sheets.filter((f) => f.texto.trim() || f.horarios.length).flatMap((f) => splitText(f.texto).map((p, i) => ({ ...f, texto: p.texto, horarios: i ? [] : f.horarios })));
  if (!sheets.length) return null;
  const ofFile = String(file || "").replace(/^.*[\\/]/, "").replace(/\.[^.]*$/, "");
  return { nome: linksToText((name && name[1].trim()) || ofFile).replace(/\s+/g, " ").trim().slice(0, NAME) || "Sem nome", ...hdr, folhas: sheets };
}

/** Os arquivos ([{nome, texto}]) como vão entrar na casa. Um nome que ela já tem ganha um número: «Mercado 2». */
export function readTexts(texts, home) {
  const usedItems = new Set(home.blocks.map((b) => folded(b.name)));
  const out = [];
  for (const t of texts) {
    const b = t && readText(t.nome, t.texto);
    if (!b) continue;
    const base = b.nome;
    for (let n = 2; usedItems.has(folded(b.nome)); n++) b.nome = `${base.slice(0, NAME - 1 - String(n).length)} ${n}`;
    usedItems.add(folded(b.nome));
    out.push(b);
  }
  return out;
}
