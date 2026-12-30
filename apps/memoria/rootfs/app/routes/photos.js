// As fotos das folhas e os desenhos dos emojis do relatório.
import { readRaw } from "../shared/voice.js";
import { hiddenItems } from "../services/private.js";
import { photoMark } from "../helpers/links.js";
import { MAX_PHOTO, jpegSize } from "../data/photos.js";
import { log, SEC_HEADERS, sendJson } from "../shared/http.js";
import { store, emojis, photos, accountOf, say } from "../services/context.js";
import { pages } from "./ai.js";

/** A foto da receita que o CorrerIA pediu, sem a tela para reduzir: só um JPEG entra. O id, ou "". */
export async function recipePhoto(address) {
  const f = address ? await pages.imagem(address, "image/jpeg") : null;
  const d = f && Buffer.from(f.data, "base64");
  return d && jpegSize(d) && d.length <= MAX_PHOTO ? photos.guardar(d) : "";
}

/** POST /api/foto (os bytes de um JPEG, já reduzido pela tela) -> {id}. */
export async function handleNewPhoto(req, res) {
  try {
    const id = photos.guardar(await readRaw(req, MAX_PHOTO));
    sendJson(res, 200, { id });
  } catch (err) {
    const big = err.code === "too_big";
    if (!big) log.warn(`Foto: ${err.message}`);
    sendJson(res, big ? 413 : 400, { error: big ? "A foto é grande demais." : say(err), code: err.code || "failed" });
  }
}

/** GET /foto/<id>: uma foto nunca muda (outra tem outro id): fica no aparelho. */
export function handlePhoto(id, req, res) {
  const no = hiddenItems(store.data, accountOf(req.headers));
  const theyUse = no.size ? store.data.pages.filter((p) => p.text.includes(photoMark(id))) : [];
  const d = theyUse.length && theyUse.every((p) => no.has(p.block)) ? null : photos.ler(id); // só numa folha que este login não vê
  if (!d) return res.writeHead(404, { "Cache-Control": "no-store" }).end("Not found");
  res.writeHead(200, { "Content-Type": "image/jpeg", "Content-Length": d.length, "Cache-Control": "private, max-age=31536000, immutable", ...SEC_HEADERS });
  res.end(req.method === "HEAD" ? undefined : d);
}

/**
 * Mais › Relatório: the blocks (?categoria=, ?bloco=) and their sheets, as a page (?tema=claro|escuro, ?cor=#rrggbb,
 * the ones of the app) or as a PDF to download (the app Home Assistant on the phone doesn't print a page).
 */
/** The page of the Relatório sends the pictures of the emojis the PDF has not yet: {glifos: {emoji: base64}}. */
export function handleEmojis(req, res) {
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on("error", () => {});
  req.on("data", (c) => {
    size += c.length;
    if (aborted) { if (size > 12_000_000) req.destroy(); return; }
    if (size > 3_000_000) {
      aborted = true;
      sendJson(res, 413, { error: "Grande demais" });
      return;
    }
    chunks.push(c);
  });
  req.on("end", () => {
    if (aborted) return;
    try {
      const body = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
      sendJson(res, 200, { guardados: emojis.save(body && body.glifos) });
    } catch {
      sendJson(res, 400, { error: "Não entendi o que veio." });
    }
  });
}
