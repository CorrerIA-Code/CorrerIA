// O toque numa etiqueta de encostar lida pelo aplicativo do Android, com o login de quem encostou. O site pergunta de quem é o código.
import { readRaw } from "../shared/voice.js";
import { log, sendJson } from "../shared/http.js";
import { userName } from "../shared/session.js";
import { accountOf } from "../services/context.js";
import { home } from "../services/wiring.js";

const MAX_BODY = 2048;
const CODE = /^[\w-]{22}$/;
const TOUCH_ID = /^[\w-]{16,40}$/;
export const MAX_AGE = 90 * 24 * 60 * 60 * 1000; // o mesmo do aplicativo do Android (TouchQueue.kt)

/** {codigo, toque, idade_ms} → o que se usa; null quando veio errado. A idade, e não a hora: o relógio do celular pode estar errado. */
export function parseTouch(raw) {
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    return null;
  }
  const { codigo: tag, toque: id, idade_ms: age = 0 } = body && typeof body === "object" ? body : {};
  const fits = typeof tag === "string" && CODE.test(tag) && typeof id === "string" && TOUCH_ID.test(id) && Number.isFinite(age) && age >= 0 && age <= MAX_AGE;
  return fits ? { tag, id, age } : null;
}

/** → {conhece: false}, {conhece: true, titulo, frase} ou {conhece: true, repetido: true}; 503 quando vale mandar de novo. */
export async function handleTagTouch(req, res) {
  if (req.method !== "POST") return sendJson(res, 405, { erro: "Use POST." });
  const touch = parseTouch(await readRaw(req, MAX_BODY).catch(() => ""));
  if (!touch) return sendJson(res, 400, { erro: "Esta etiqueta não é do CorrerIA." });
  const now = Date.now();
  const r = await home.etiquetas.fromApp({ tag: touch.tag, id: touch.id, who: home.personOfUser(accountOf(req.headers), userName(req.headers)), at: now - touch.age, now });
  if (r.retry) {
    log.info("Etiqueta: o toque espera o calendário");
    return sendJson(res, 503, { erro: "O CronologIA ainda está abrindo a agenda." });
  }
  return sendJson(res, 200, { conhece: r.known, ...(r.repeated ? { repetido: true } : {}), ...(r.title ? { titulo: r.title, frase: r.message } : {}) });
}
