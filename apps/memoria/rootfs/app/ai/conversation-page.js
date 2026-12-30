// A folha que sai de uma conversa gravada (data/recordings.js): o Resumo, O que fazer (cada linha com a caixa) e Quem falou o quê. A janela O que
// fazer da tela lê as linhas daqui: o dia e a hora ficam no fim da linha, e o texto da folha é tudo o que se guarda. Serve ao servidor e à tela.
import { CHECK_RE, checkOf, setCheck } from "../helpers/writing.js";

export const SUMMARY = "Resumo";
export const WHAT_TO_DO = "O que fazer";
export const WHO_SPOKE = "Quem falou o quê";
/** Para onde uma linha foi, pelo tipo da janela do outro app (evento e remedio, da CronologIA; item, do ResolvIA). */
export const WENT = { evento: "na agenda", remedio: "nos remédios", item: "nas tarefas" };

const title = (t) => `**${t}**`;
const noBrand = (l) => String(l || "").replace(/\*\*/g, "").trim();
const DAY = /^(\d{4})-(\d{2})-(\d{2})$/;

/** AAAA-MM-DD que existe no calendário? */
export function validDay(v) {
  const m = DAY.exec(String(v || ""));
  const d = m && new Date(+m[1], +m[2] - 1, +m[3], 12);
  return !!d && d.getMonth() === +m[2] - 1 && d.getDate() === +m[3];
}
export const rightTime = (v) => /^([01]\d|2[0-3]):[0-5]\d$/.test(String(v || ""));

/** "Voltar na consulta: 08/01/2027 às 15:30". */
export function todoRow({ texto: text, data = "", hora: time = "" }) {
  const day = validDay(data) ? data.split("-").reverse().join("/") : "";
  return `${text}${day ? `: ${day}${rightTime(time) ? ` às ${time}` : ""}` : ""}`;
}

/** O texto da folha: {titulo, resumo, fazer: [{texto, data, hora}], falas: [{nome, texto}]}. */
export function buildSheet({ titulo: name, resumo: summary, fazer: make = [], falas: speeches = [] }) {
  return [
    name,
    ...(summary ? ["", title(SUMMARY), summary] : []),
    ...(make.length ? ["", title(WHAT_TO_DO), ...make.map((f) => `☐ ${todoRow(f)}`)] : []),
    ...(speeches.length ? ["", title(WHO_SPOKE), ...speeches.map((f) => `**${f.nome}:** ${f.texto}`)] : []),
  ].join("\n");
}

/** As linhas embaixo de O que fazer: [{n (a linha na folha), linha (o que ela diz, sem a caixa), nome, data, hora, feito, foi}]. */
export function makeFromSheet(text) {
  const rows = String(text || "").split("\n");
  const i = rows.findIndex((l) => noBrand(l).toLowerCase() === WHAT_TO_DO.toLowerCase());
  const out = [];
  if (i < 0) return out;
  for (let n = i + 1; n < rows.length && CHECK_RE.test(rows[n]); n++) {
    const c = checkOf(rows[n]);
    const row = rows[n].slice(c.len);
    const wasDone = Object.values(WENT).find((f) => row.endsWith(` (${f})`)) || "";
    const m = /^(.*?)(?:: (\d{2})\/(\d{2})\/(\d{4})(?: às (\d{2}:\d{2}))?)?$/.exec(wasDone ? row.slice(0, -wasDone.length - 3) : row);
    const data = m[4] ? `${m[4]}-${m[3]}-${m[2]}` : "";
    out.push({ n, linha: row, nome: m[1].trim(), data: validDay(data) ? data : "", hora: validDay(data) && rightTime(m[5]) ? m[5] : "", feito: c.done, foi: wasDone });
  }
  return out;
}

/** A linha marcada, dizendo para onde foi ("(na agenda)"); null se ela mudou em outro aparelho (a conta é a do setCheck). */
export function rowWent(text, n, row, kind) {
  const newItem = setCheck(text, n, row, true);
  if (newItem == null) return null;
  const rows = newItem.split("\n");
  let at = -1;
  rows.forEach((l, i) => {
    const c = checkOf(l);
    if (c && c.done && l.slice(c.len) === row && (at < 0 || Math.abs(i - n) < Math.abs(at - n))) at = i;
  });
  rows[at] += ` (${WENT[kind]})`;
  return rows.join("\n");
}
