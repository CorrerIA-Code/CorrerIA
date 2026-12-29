// A folha que sai de uma conversa gravada (data/recordings.js): o Resumo, O que fazer (cada linha com a caixa) e Quem falou o quê. A janela O que
// fazer da tela lê as linhas daqui: o dia e a hora ficam no fim da linha, e o texto da folha é tudo o que se guarda. Serve ao servidor e à tela.
import { CHECK_RE, checkOf, setCheck } from "../helpers/writing.js";

export const RESUMO = "Resumo";
export const O_QUE_FAZER = "O que fazer";
export const QUEM_FALOU = "Quem falou o quê";
/** Para onde uma linha foi, pelo tipo da janela do outro app (evento e remedio, da CronologIA; item, do ResolvIA). */
export const FOI = { evento: "na agenda", remedio: "nos remédios", item: "nas tarefas" };

const titulo = (t) => `**${t}**`;
const semMarca = (l) => String(l || "").replace(/\*\*/g, "").trim();
const DIA = /^(\d{4})-(\d{2})-(\d{2})$/;

/** AAAA-MM-DD que existe no calendário? */
export function diaCerto(v) {
  const m = DIA.exec(String(v || ""));
  const d = m && new Date(+m[1], +m[2] - 1, +m[3], 12);
  return !!d && d.getMonth() === +m[2] - 1 && d.getDate() === +m[3];
}
export const horaCerta = (v) => /^([01]\d|2[0-3]):[0-5]\d$/.test(String(v || ""));

/** "Voltar na consulta: 08/01/2027 às 15:30". */
export function linhaDeFazer({ texto, data = "", hora = "" }) {
  const dia = diaCerto(data) ? data.split("-").reverse().join("/") : "";
  return `${texto}${dia ? `: ${dia}${horaCerta(hora) ? ` às ${hora}` : ""}` : ""}`;
}

/** O texto da folha: {titulo, resumo, fazer: [{texto, data, hora}], falas: [{nome, texto}]}. */
export function montarFolha({ titulo: nome, resumo, fazer = [], falas = [] }) {
  return [
    nome,
    ...(resumo ? ["", titulo(RESUMO), resumo] : []),
    ...(fazer.length ? ["", titulo(O_QUE_FAZER), ...fazer.map((f) => `☐ ${linhaDeFazer(f)}`)] : []),
    ...(falas.length ? ["", titulo(QUEM_FALOU), ...falas.map((f) => `**${f.nome}:** ${f.texto}`)] : []),
  ].join("\n");
}

/** As linhas embaixo de O que fazer: [{n (a linha na folha), linha (o que ela diz, sem a caixa), nome, data, hora, feito, foi}]. */
export function fazerDaFolha(text) {
  const linhas = String(text || "").split("\n");
  const i = linhas.findIndex((l) => semMarca(l).toLowerCase() === O_QUE_FAZER.toLowerCase());
  const out = [];
  if (i < 0) return out;
  for (let n = i + 1; n < linhas.length && CHECK_RE.test(linhas[n]); n++) {
    const c = checkOf(linhas[n]);
    const linha = linhas[n].slice(c.len);
    const foi = Object.values(FOI).find((f) => linha.endsWith(` (${f})`)) || "";
    const m = /^(.*?)(?:: (\d{2})\/(\d{2})\/(\d{4})(?: às (\d{2}:\d{2}))?)?$/.exec(foi ? linha.slice(0, -foi.length - 3) : linha);
    const data = m[4] ? `${m[4]}-${m[3]}-${m[2]}` : "";
    out.push({ n, linha, nome: m[1].trim(), data: diaCerto(data) ? data : "", hora: diaCerto(data) && horaCerta(m[5]) ? m[5] : "", feito: c.done, foi });
  }
  return out;
}

/** A linha marcada, dizendo para onde foi ("(na agenda)"); null se ela mudou em outro aparelho (a conta é a do setCheck). */
export function linhaFoi(text, n, linha, tipo) {
  const novo = setCheck(text, n, linha, true);
  if (novo == null) return null;
  const linhas = novo.split("\n");
  let at = -1;
  linhas.forEach((l, i) => {
    const c = checkOf(l);
    if (c && c.done && l.slice(c.len) === linha && (at < 0 || Math.abs(i - n) < Math.abs(at - n))) at = i;
  });
  linhas[at] += ` (${FOI[tipo]})`;
  return linhas.join("\n");
}
