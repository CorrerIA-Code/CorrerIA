// As peças da Conversa que são iguais nos três apps: aparar o que a tela manda, conferir as mensagens e tirar o texto da resposta da IA.
import { fileNames } from "./ai-attachments.js";

const WEEKDAY = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const MONTH = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const MAX_TURNS = 16;

/** Uma linha só, até max letras, sem o «|», que separa as partes de uma ação. */
export const oneLine = (v, max) => String(v == null ? "" : v).replace(/[\r\n|]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max);

/** O texto com as linhas dele, até max letras. */
export const cleanText = (v, max) => String(v == null ? "" : v).replace(/\r/g, "").trim().slice(0, max);

/** AAAA-MM-DD de um dia que existe (2026-02-30, não). */
export function isDate(s) {
  if (typeof s !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const [y, m, d] = s.split("-").map(Number);
  const t = new Date(y, m - 1, d);
  return t.getFullYear() === y && t.getMonth() === m - 1 && t.getDate() === d;
}

/** «quarta-feira, 30 de dezembro de 2026, 09:05» */
export function whenText(now) {
  const two = (n) => String(n).padStart(2, "0");
  return `${WEEKDAY[now.getDay()]}, ${now.getDate()} de ${MONTH[now.getMonth()]} de ${now.getFullYear()}, ${two(now.getHours())}:${two(now.getMinutes())}`;
}

/** As últimas mensagens da conversa, [{role: "user"|"ia", text, anexos?}]. Uma da pessoa pode ser só os arquivos: vão os nomes, e os arquivos, só com a última. */
export function cleanMessages(raw) {
  return (Array.isArray(raw) ? raw : [])
    .filter((m) => m && (m.role === "user" || m.role === "ia") && ((typeof m.text === "string" && m.text.trim()) || (m.role === "user" && fileNames(m.anexos).length)))
    .slice(-MAX_TURNS)
    .map((m) => {
      const names = m.role === "user" ? fileNames(m.anexos) : [];
      return names.length ? { role: m.role, text: cleanText(m.text, 2000), anexos: names } : { role: m.role, text: cleanText(m.text, 2000) };
    });
}

/** O texto da resposta: a IA às vezes manda tudo como um texto só. */
export function replyOf(data) {
  if (typeof data === "string") return cleanText(data, 4000);
  return data && typeof data.resposta === "string" ? cleanText(data.resposta, 4000) : "";
}
