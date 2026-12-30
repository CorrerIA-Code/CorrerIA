// As fotos e os PDFs das tarefas: guardar, mostrar e baixar.
import { default as fs } from "node:fs";
import { default as crypto } from "node:crypto";
import { default as path } from "node:path";
import { readRaw } from "../shared/voice.js";
import { fileKind, MAX_ATTACHMENT } from "../data/data.js";
import { sendJson } from "../shared/http.js";
import { store, PHOTO_DIR, ATTACHMENT_KIND } from "../services/context.js";

const MAX_PHOTO = MAX_ATTACHMENT; // 15 MB

/** POST /api/voice (raw PCM, 16 kHz, 16-bit, mono) -> {text, engine}: Falar, through the speech-to-text of Home Assistant */
/**
 * A photo of a task: POST api/photo (a JPEG, already made small by the screen) -> {file}; GET api/photo/<file>. 2.161.0 (Anexos): a PNG or a PDF too
 * (the PDF as it is), up to 15 MB, known by its first bytes (not by the name); the name it had comes in X-Nome (encodeURIComponent) and stays only
 * in data.anexos, never in the path.
 */
export async function handlePhotoUp(req, res) {
  try {
    const data = await readRaw(req, MAX_PHOTO);
    const kind = data.length >= 100 ? fileKind(data) : null;
    if (!kind) return sendJson(res, 422, { error: "O arquivo não é uma foto (JPG ou PNG) nem um PDF.", code: "invalid_format" });
    fs.mkdirSync(PHOTO_DIR, { recursive: true });
    const file = `${crypto.randomBytes(8).toString("hex")}.${kind}`;
    fs.writeFileSync(path.join(PHOTO_DIR, file), data, { mode: 0o600 });
    let name = "";
    try {
      name = decodeURIComponent(String(req.headers["x-nome"] || ""));
    } catch {
      /* a name that does not decode: none */
    }
    store.setAttachmentMeta(file, { nome: name, em: Date.now() });
    sendJson(res, 200, { file, ...attachmentInfo(file) });
  } catch (err) {
    sendJson(res, err.code === "too_big" ? 413 : 400, { error: err.code === "too_big" ? "O arquivo é grande demais (até 15 MB)." : "Não consegui guardar o arquivo.", code: err.code || "failed" });
  }
}

/** What the screen shows of an attachment: {nome, tipo: "PDF"|"JPG"|"PNG", tam (bytes), em (ms)}. */
export function attachmentInfo(file) {
  const meta = store.attachmentMeta(file);
  let st = null;
  try {
    st = fs.statSync(path.join(PHOTO_DIR, file));
  } catch {
    /* gone */
  }
  const ext = path.extname(file).slice(1);
  return { nome: meta.nome || "", tipo: ext.toUpperCase(), tam: st ? st.size : 0, em: meta.em || (st ? Math.round(st.mtimeMs) : 0) };
}

/** The attachments in use, for the screen: {file: {nome, tipo, tam, em}}. */
export function attachmentsInfo() {
  return Object.fromEntries([...store.photosInUse()].map((f) => [f, attachmentInfo(f)]));
}

/** "boleto.pdf" in a Content-Disposition (the ASCII one for old browsers, the UTF-8 one for the others). */
function contentDisposition(name, file) {
  const ext = path.extname(file);
  const base = (name || `anexo-${file.slice(0, 6)}`).replace(/\.[a-z0-9]{2,5}$/i, "");
  const full = `${base}${ext}`;
  const ascii = full.normalize("NFD").replace(/[^\x20-\x7e]/g, "").replace(/["\\]/g, "") || `anexo${ext}`;
  return `attachment; filename="${ascii}"; filename*=UTF-8''${encodeURIComponent(full)}`;
}

export function handlePhotoGet(file, req, res, download = false) {
  let data;
  try {
    data = fs.readFileSync(path.join(PHOTO_DIR, file));
  } catch {
    return res.writeHead(404).end("Not found");
  }
  const head = { "Content-Type": ATTACHMENT_KIND[path.extname(file).slice(1)] || "application/octet-stream", "Content-Length": data.length, "Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff" };
  // Baixar: com o nome que o arquivo tinha
  if (download) head["Content-Disposition"] = contentDisposition(store.attachmentMeta(file).nome, file);
  res.writeHead(200, head);
  res.end(req.method === "HEAD" ? undefined : data);
}
