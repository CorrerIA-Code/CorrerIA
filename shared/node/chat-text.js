// As peças da Conversa que são iguais nos três apps: aparar o que a tela manda, conferir as mensagens e tirar o texto da resposta da IA.
import { fileNames } from "./ai-attachments.js";
import { TEXT } from "./text-sizes.js";

const WEEKDAY = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const MONTH = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const ROOM = 120000; // letras da conversa que a IA relê a cada pergunta (o mesmo do shared/python/chat_turns.py)
const MESSAGE = 60000; // só contra um texto que nenhuma IA leria de uma vez

/** A mensagem de agora, inteira. A comprida demais é recusada, e não cortada. */
function whole(value) {
  const text = cleanText(value, Infinity);
  if (text.length > MESSAGE) throw Object.assign(new Error("A mensagem é comprida demais. Mande em partes."), { code: "invalid_format" });
  return text;
}

/** Uma mensagem de antes: o começo, e a IA sabe que há mais. */
const begin = (value) => {
  const text = cleanText(value, Infinity);
  return text.length > TEXT ? `${text.slice(0, TEXT)} […]` : text;
};

/** As últimas que cabem em room letras. As mais velhas saem primeiro, e a última vai sempre. */
export function lastThatFit(messages, letters, room = ROOM) {
  let used = 0, first = messages.length;
  while (first && (first === messages.length || used + letters(messages[first - 1]) <= room)) used += letters(messages[--first]);
  return messages.slice(first);
}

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

/** As últimas mensagens da conversa que cabem, [{role: "user"|"ia", text, anexos?}]. Uma da pessoa pode ser só os arquivos: vão os nomes, e os arquivos, só com a última. */
export function cleanMessages(raw) {
  const all = (Array.isArray(raw) ? raw : [])
    .filter((m) => m && (m.role === "user" || m.role === "ia") && ((typeof m.text === "string" && m.text.trim()) || (m.role === "user" && fileNames(m.anexos).length)))
    .map((m, i, list) => {
      const names = m.role === "user" ? fileNames(m.anexos) : [];
      const text = i === list.length - 1 ? whole(m.text) : begin(m.text);
      return names.length ? { role: m.role, text, anexos: names } : { role: m.role, text };
    });
  return lastThatFit(all, (m) => m.text.length + (m.anexos || []).join("").length);
}

/** O texto da resposta: a IA às vezes manda tudo como um texto só. */
export function replyOf(data) {
  if (typeof data === "string") return cleanText(data, Infinity);
  return data && typeof data.resposta === "string" ? cleanText(data.resposta, Infinity) : "";
}
