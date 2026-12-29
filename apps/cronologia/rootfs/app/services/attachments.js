// Os anexos das contas, das manutenções e dos remédios: de quem é cada um, a pasta de agora e os que ficaram sem dono.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { foldText } from "./kinds.js";
import { ROTULOS, hashDe, notebookEstado, slugDe } from "../data/attached-files.js";
import { log } from "../shared/http.js";
import { SHARE_DIR, store, arquivos, coded } from "./context.js";
import { home } from "./wiring.js";
import { isCal } from "./calendars.js";

export const sweep = { timer: null };

// ------------------------------------------------------------------ Anexos

/**
 * As séries de um item: a dele e, num remédio, as dos outros horários (cada horário é um evento: o mesmo nome e quem
 * toma, no mesmo calendário), para a receita aparecer em todos.
 */
export function chavesDoItem(chave) {
  const cal = chave.split("|")[0];
  const daqui = new Map();
  for (const o of home.occurrences()) {
    if (o.cal === cal && o.k.kind === "remedio") daqui.set(`${o.cal}|${o.raw.uid || o.raw.summary}`, o);
  }
  const alvo = daqui.get(chave);
  if (!alvo) return [chave];
  const igual = (o) => foldText(o.raw.summary) === foldText(alvo.raw.summary) && foldText(o.k.who || "") === foldText(alvo.k.who || "");
  return [chave, ...[...daqui].filter(([c, o]) => c !== chave && igual(o)).map(([c]) => c)];
}

export const semCaminho = (a) => ({ hash: a.hash, id: a.id, nome: a.nome, mime: a.mime, tamanho: a.tamanho, em: a.em, ...(a.rotulo ? { rotulo: a.rotulo } : {}), ...(a.dia ? { dia: a.dia } : {}) });

/** GET /api/anexos?chave=: os arquivos do item (sem o conteúdo), o estado do Gemini Notebook e a chave das receitas. */
export function anexosDe(chave) {
  const nb = notebookEstado(SHARE_DIR);
  const entrada = path.join(SHARE_DIR, "cronologia", "notebook", "entrada");
  const anexos = chavesDoItem(chave)
    .flatMap((c) => arquivos.lista(c))
    .sort((a, b) => b.em.localeCompare(a.em))
    .map((a) => {
      const out = semCaminho(a);
      const slug = slugDe(a.hash, a.id);
      const u = nb.ultimo[`cronologia/${slug}`];
      if (fs.existsSync(path.join(entrada, `${slug}.${a.arquivo.split(".").pop()}`))) out.notebook = { estado: "na_fila" };
      else if (u && typeof u === "object") out.notebook = { estado: String(u.estado || ""), em: String(u.em || ""), ...(u.motivo ? { motivo: String(u.motivo).slice(0, 200) } : {}) };
      return out;
    });
  return { anexos, notebook: nb.conectado, receitas: store.data.app.notebook_receitas === true };
}

const isDia = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || ""));
const soTexto = (s) => String(s || "").replace(/\r\n?/g, "\n").trim();
const mesmoInicio = (a, b) => (isDia(a) || isDia(b) ? String(a).slice(0, 10) === String(b).slice(0, 10) : Math.abs(Date.parse(a) - Date.parse(b)) < 60000);

/**
 * O item novo do formulário (os anexos escolhidos antes de salvar): o Home Assistant não devolve o uid do evento criado, então ele é achado pelo
 * calendário, o título e o início. descricao: entre dois iguais nisso (o remédio da Ana e o do Beto, na mesma hora), o que a tem.
 */
export async function acharChave(cal, titulo, inicio, descricao) {
  if (!isCal(cal) || !titulo || !inicio || Number.isNaN(Date.parse(inicio))) throw coded("invalid_format", "Item inválido.");
  const t = Date.parse(isDia(inicio) ? `${inicio}T12:00:00` : inicio);
  const de = new Date(t - 2 * 86400000).toISOString();
  const ate = new Date(t + 2 * 86400000).toISOString();
  for (let i = 0; i < 5; i++) {
    const evs = await home.fetchRange(cal, de, ate).catch(() => []);
    const iguais = evs.filter((x) => x.summary === titulo && mesmoInicio(x.start, inicio) && x.uid);
    const e = iguais.find((x) => descricao === undefined || soTexto(x.description) === soTexto(descricao)) || (i === 4 && iguais[0]);
    if (e) return `${cal}|${e.uid}`;
    await new Promise((r) => setTimeout(r, 300 * (i + 1)));
  }
  throw coded("not_found", "Não achei o item no calendário: abra-o e anexe de novo.");
}

/** A pasta de agora dos anexos que uma janela ainda aberta chama pela de antes (o item trocou de uid). */
export function pastaDeAgora(hash) {
  const c = store.data.caminho.find((x) => hashDe(x.de) === hash);
  return c && !c.parte ? hashDe(home.trocas.chave(c.de)) : hash;
}

/** A faxina dos anexos: as séries de conta, manutenção e remédio dos calendários lidos (o último dia de cada uma). */
export function varrerAnexos() {
  try {
    const vistas = {};
    for (const o of home.occurrences()) {
      if (!ROTULOS[o.k.kind]) continue;
      const c = `${o.cal}|${o.raw.uid || o.raw.summary}`;
      const dia = String(o.raw.start).slice(0, 10);
      if (!vistas[c] || vistas[c].dia < dia) vistas[c] = { dia, tipo: o.k.kind, titulo: o.raw.summary || "" };
    }
    const d = new Date(Date.now() - 190 * 86400000);
    const desde = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    // E com as de longe lidas (a manutenção de 3 em 3 anos, feita, perdia os anexos em 30 dias)
    arquivos.varrer({ vistas, lidos: (cal) => home.leu(cal) && home.longe.sabe(cal), desde });
  } catch (err) {
    log.warn(`Anexos: a faxina falhou: ${err.message}`);
  }
}
