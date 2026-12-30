// Os anexos: guardar, mostrar, baixar, apagar, ler com a IA e mandar ao NotebookLM.
import { KINDS } from "../services/kinds.js";
import { MAX_BYTES as MAX_ATTACHMENT, MAX_PER_ITEM, notebookStatus, leaveOnNotebook } from "../data/attached-files.js";
import { readRaw } from "../shared/voice.js";
import { log, SEC_HEADERS, sendJson } from "../shared/http.js";
import { SHARE_DIR, store, say, ai, files, coded } from "../services/context.js";
import { home } from "../services/wiring.js";
import { itemKeys, noPath, attachmentsOf, findKey, currentFolder } from "../services/attachments.js";

function downloadAttachment(res, a, buf) {
  const ascii = a.nome.replace(/[^\x20-\x7e]/g, "_").replace(/["\\]/g, "");
  res.writeHead(200, { ...SEC_HEADERS, "Content-Type": a.mime, "Content-Length": buf.length, "Content-Disposition": `attachment; filename="${ascii}"; filename*=UTF-8''${encodeURIComponent(a.nome)}`, "Cache-Control": "no-store" });
  res.end(buf);
}

/**
 * /api/anexos (só pela tela, com o ingress): GET ?chave= a lista; POST ?chave= (ou ?cal=&titulo=&inicio=, o item novo)
 * &tipo=&rotulo=&dia=&titulo= com o arquivo no corpo; GET e DELETE /<hash>/<id>;
 * POST /<hash>/<id>/ler (a IA lê e devolve sugestões; nada muda sozinho) e /<hash>/<id>/notebook (a pasta de entrada).
 */
export async function handleAttachments(req, res, url) {
  const m = url.pathname.match(/^\/api\/anexos(?:\/([a-f0-9]{16})\/([a-f0-9]{12})(?:\/(ler|notebook))?)?$/);
  if (!m) return sendJson(res, 404, { error: "Não encontrado" });
  const [, was, id, action] = m;
  const hash = was && currentFolder(was);
  const q = url.searchParams;
  const requested = home.trocas.chave(q.get("chave") || "");
  try {
    if (!hash && req.method === "GET") return sendJson(res, 200, attachmentsOf(requested));
    if (!hash && req.method === "POST") {
      let buf;
      try {
        buf = await readRaw(req, MAX_ATTACHMENT);
      } catch (err) {
        return sendJson(res, err.code === "too_big" ? 413 : 400, { error: err.code === "too_big" ? "Arquivo grande demais: até 15 MB." : "Não recebi o arquivo.", code: err.code || "failed" });
      }
      const key = requested || (await findKey(q.get("cal"), q.get("titulo"), q.get("inicio")));
      if (itemKeys(key).flatMap((c) => files.lista(c)).length >= MAX_PER_ITEM) throw coded("limit", `Até ${MAX_PER_ITEM} anexos por item: apague um antes.`);
      let name = "";
      try {
        name = decodeURIComponent(req.headers["x-file-name"] || "");
      } catch {
        /* fica sem nome */
      }
      const kind = String(q.get("tipo") || "");
      const a = files.adicionar(key, { tipo: kind, rotulo: q.get("rotulo") || "", dia: q.get("dia") || "", titulo: q.get("titulo") || "", nome: name, buf });
      log.info(`Anexo guardado: ${kind}${a.rotulo ? ` (${a.rotulo})` : ""}, ${Math.max(1, Math.round(a.tamanho / 1024))} KB`);
      return sendJson(res, 200, { anexo: noPath(a), chave: key });
    }
    if (hash && !action && req.method === "GET") {
      const { a, buf } = files.abrir(hash, id);
      return downloadAttachment(res, a, buf);
    }
    if (hash && !action && req.method === "DELETE") {
      const a = files.apagar(hash, id);
      log.info(`Anexo apagado${a.rotulo ? ` (${a.rotulo})` : ""}`);
      return sendJson(res, 200, { ok: true });
    }
    // A foto de um documento não vai para a IA nem para o Gemini Notebook
    if (action && files.abrir(hash, id).it.tipo === "documento") return sendJson(res, 403, { error: "A foto de um documento fica só no CronologIA.", code: "so_aqui" });
    if (action === "ler" && req.method === "POST") {
      if (store.data.app.ai_off) return sendJson(res, 409, { error: "A IA está desligada em Mais › Configurações › Integrações", code: "ai_off" });
      const { a, it, buf } = files.abrir(hash, id);
      const out = await ai.extract({ images: [{ data: buf.toString("base64"), mime: a.mime }], tipo: it.tipo, kind: "anexo" });
      log.info(`Anexo lido por IA via ${out.provider}: ${out.item ? "sugestões" : "nada"} (${it.tipo})`);
      return sendJson(res, 200, { item: out.item, tipo: it.tipo, provider: out.provider || null });
    }
    if (action === "notebook" && req.method === "POST") {
      if (!notebookStatus(SHARE_DIR).conectado) return sendJson(res, 409, { error: "O Gemini Notebook não está ligado no CorrerIA.", code: "notebook_off" });
      const { a, it, buf } = files.abrir(hash, id);
      // a receita e a bula são dados de saúde: só com Opções › Anexos › Permitir mandar receitas ao Gemini Notebook
      if (it.tipo === "remedio" && store.data.app.notebook_receitas !== true) return sendJson(res, 403, { error: "Ligue em Opções › Anexos › Permitir mandar receitas ao Gemini Notebook.", code: "receitas_off" });
      const slug = leaveOnNotebook(SHARE_DIR, { hash, a, buf, titulo: `${it.titulo || KINDS[it.tipo].label} · ${a.nome}` });
      log.info(`Anexo deixado para o Gemini Notebook (${it.tipo})`);
      return sendJson(res, 200, { slug, notebook: { estado: "na_fila" } });
    }
    return sendJson(res, 405, { error: "Método não permitido" });
  } catch (err) {
    const setup = ["no_ai", "no_vision", "gone", "unavailable", "no_media"].includes(err.code);
    const st = { not_found: 404, too_big: 413, invalid_format: 400, limit: 400, bad_kind: 400 }[err.code] || (setup ? 409 : 502);
    if (st >= 500) log.warn(`Anexos: ${err.message}`);
    return sendJson(res, st, { error: say(err), code: err.code || "failed" });
  }
}
