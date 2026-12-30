// Os anexos das contas, das manutenções e dos remédios: de quem é cada um, a pasta de agora e os que ficaram sem dono.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { foldText } from "./kinds.js";
import { LABELS, hashOf, notebookStatus, slugOf } from "../data/attached-files.js";
import { log } from "../shared/http.js";
import { SHARE_DIR, store, files, coded } from "./context.js";
import { home } from "./wiring.js";
import { isCal } from "./calendars.js";

export const sweep = { timer: null };

// ------------------------------------------------------------------ Anexos

/**
 * As séries de um item: a dele e, num remédio, as dos outros horários (cada horário é um evento: o mesmo nome e quem
 * toma, no mesmo calendário), para a receita aparecer em todos.
 */
export function itemKeys(key) {
  const cal = key.split("|")[0];
  const fromHere = new Map();
  for (const o of home.occurrences()) {
    if (o.cal === cal && o.k.kind === "remedio") fromHere.set(`${o.cal}|${o.raw.uid || o.raw.summary}`, o);
  }
  const target = fromHere.get(key);
  if (!target) return [key];
  const isEqual = (o) => foldText(o.raw.summary) === foldText(target.raw.summary) && foldText(o.k.who || "") === foldText(target.k.who || "");
  return [key, ...[...fromHere].filter(([c, o]) => c !== key && isEqual(o)).map(([c]) => c)];
}

export const noPath = (a) => ({ hash: a.hash, id: a.id, nome: a.nome, mime: a.mime, tamanho: a.tamanho, em: a.em, ...(a.rotulo ? { rotulo: a.rotulo } : {}), ...(a.dia ? { dia: a.dia } : {}) });

/** GET /api/anexos?chave=: os arquivos do item (sem o conteúdo), o estado do Gemini Notebook e a chave das receitas. */
export function attachmentsOf(key) {
  const nb = notebookStatus(SHARE_DIR);
  const inputData = path.join(SHARE_DIR, "cronologia", "notebook", "entrada");
  const attachments = itemKeys(key)
    .flatMap((c) => files.lista(c))
    .sort((a, b) => b.em.localeCompare(a.em))
    .map((a) => {
      const out = noPath(a);
      const slug = slugOf(a.hash, a.id);
      const u = nb.ultimo[`cronologia/${slug}`];
      if (fs.existsSync(path.join(inputData, `${slug}.${a.arquivo.split(".").pop()}`))) out.notebook = { estado: "na_fila" };
      else if (u && typeof u === "object") out.notebook = { estado: String(u.estado || ""), em: String(u.em || ""), ...(u.motivo ? { motivo: String(u.motivo).slice(0, 200) } : {}) };
      return out;
    });
  return { anexos: attachments, notebook: nb.conectado, receitas: store.data.app.notebook_receitas === true };
}

const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || ""));
const textOnly = (s) => String(s || "").replace(/\r\n?/g, "\n").trim();
const sameStart = (a, b) => (isDay(a) || isDay(b) ? String(a).slice(0, 10) === String(b).slice(0, 10) : Math.abs(Date.parse(a) - Date.parse(b)) < 60000);

/**
 * O item novo do formulário (os anexos escolhidos antes de salvar): o Home Assistant não devolve o uid do evento criado, então ele é achado pelo
 * calendário, o título e o início. descricao: entre dois iguais nisso (o remédio da Ana e o do Beto, na mesma hora), o que a tem.
 */
export async function findKey(cal, title, start, description) {
  if (!isCal(cal) || !title || !start || Number.isNaN(Date.parse(start))) throw coded("invalid_format", "Item inválido.");
  const t = Date.parse(isDay(start) ? `${start}T12:00:00` : start);
  const src = new Date(t - 2 * 86400000).toISOString();
  const until = new Date(t + 2 * 86400000).toISOString();
  for (let i = 0; i < 5; i++) {
    const evs = await home.fetchRange(cal, src, until).catch(() => []);
    const equal = evs.filter((x) => x.summary === title && sameStart(x.start, start) && x.uid);
    const e = equal.find((x) => description === undefined || textOnly(x.description) === textOnly(description)) || (i === 4 && equal[0]);
    if (e) return `${cal}|${e.uid}`;
    await new Promise((r) => setTimeout(r, 300 * (i + 1)));
  }
  throw coded("not_found", "Não achei o item no calendário: abra-o e anexe de novo.");
}

/** A pasta de agora dos anexos que uma janela ainda aberta chama pela de antes (o item trocou de uid). */
export function currentFolder(hash) {
  const c = store.data.caminho.find((x) => hashOf(x.de) === hash);
  return c && !c.parte ? hashOf(home.trocas.chave(c.de)) : hash;
}

/** A faxina dos anexos: as séries de conta, manutenção e remédio dos calendários lidos (o último dia de cada uma). */
export function scanAttachments() {
  try {
    const sights = {};
    for (const o of home.occurrences()) {
      if (!LABELS[o.k.kind]) continue;
      const c = `${o.cal}|${o.raw.uid || o.raw.summary}`;
      const day = String(o.raw.start).slice(0, 10);
      if (!sights[c] || sights[c].dia < day) sights[c] = { dia: day, tipo: o.k.kind, titulo: o.raw.summary || "" };
    }
    const d = new Date(Date.now() - 190 * 86400000);
    const since = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    // E com as de longe lidas (a manutenção de 3 em 3 anos, feita, perdia os anexos em 30 dias)
    files.varrer({ vistas: sights, lidos: (cal) => home.leu(cal) && home.longe.sabe(cal), desde: since });
  } catch (err) {
    log.warn(`Anexos: a faxina falhou: ${err.message}`);
  }
}
