// Os dados pela tela: exportar, importar, versões, backups, apagados e começar do zero.
import { default as crypto } from "node:crypto";
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { pedidoDaTela } from "../shared/ha.js";
import { NAO_ABRIU } from "../shared/dados-aviso.js";
import { VERSION } from "../helpers/version.js";
import { backupZip, toCSV, parseImport, receberArquivo, listVersions, readVersion, fileStamp } from "../data/data.js";
import { bancoPara, escondido, vistos } from "../services/privado.js";
import { download, log, SEC_HEADERS, sendJson } from "../shared/http.js";
import { DEV, DATA_DIR, store, historico, backups, fotos, usuarioDe, soQuemAdministra, dizer } from "../services/context.js";
import { gravarTela, broadcast } from "../services/wiring.js";
import { applySettings, makeBackup, counts, replaced } from "../services/settings.js";

const MAX_IMPORT = (DEV && Number(process.env.MEMORIA_MAX_IMPORT)) || 500 * 1024 * 1024; // Um backup leva as fotos das folhas (o mesmo do ResolvIA)

/** Os dados e as opções: versões, backups, apagados e começar do zero. */
export const dataRoutes = {
  // the card «Os dados não abriram» of Agora, read: it goes away for the whole house
  // 1.128.0: Dados › Apagados: as folhas e os blocos apagados nos últimos 30 dias, e o Trazer de volta de cada um
  "memoria/apagados/list"(id) {
    const uid = this.user.id;
    return this.result(id, store.guardados.lista(store.data).filter((x) => !escondido(store, x.id, uid)));
  },

  "memoria/apagados/voltar"(id, type, msg) {
    const volta = store.restaurar(String(msg.item_id || ""));
    this.result(id, volta);
    return broadcast({ kind: "block_restored", ...volta });
  },

  "memoria/dados/entendi"(id) {
    store.arquivo.entendi();
    return this.result(id);
  },

  "memoria/versions/list"(id) {
    return this.result(id, listVersions(store.versionsDir));
  },

  "memoria/versions/restore"(id, type, msg) {
    const uid = this.user.id;
    const raw = readVersion(store.versionsDir, String(msg.name || ""));
    replaced(store.replaceAll(raw, "antes-de-restaurar", uid), `versão ${msg.name}`);
    return this.result(id, counts(uid));
  },

  "memoria/backups/list"(id) {
    return this.result(id, backups.list());
  },

  async "memoria/backups/create"(id) {
    return this.result(id, await makeBackup());
  },

  "memoria/backups/restore"(id, type, msg) {
    const uid = this.user.id;
    const raw = backups.read(String(msg.name || ""));
    fotos.trazer(raw.fotos_do_zip);
    replaced(store.replaceAll(raw, "antes-de-restaurar", uid), `backup ${msg.name}`);
    return this.result(id, counts(uid));
  },

  "memoria/data/erase"(id) {
    const uid = this.user.id;
    replaced(store.erase(), "começar do zero");
    return this.result(id, counts(uid));
  },

  "memoria/settings/save"(id, type, msg) {
    const settings = applySettings({ periods: msg.periods, app: msg.app });
    this.result(id, settings);
    broadcast({ kind: "settings", ...settings });
    return broadcast(gravarTela()); // O Usar com o CorrerIA liga e desliga o Gravar conversa
  },
};

export function handleExport(fmt, res, uid) {
  const name = `memoria-${fileStamp()}`;
  if (store.arquivo.naoAbriu) return sendJson(res, 502, { error: NAO_ABRIU });
  const data = vistos(store.data, uid);
  if (fmt === "json") return download(res, Buffer.from(JSON.stringify(data, null, 1)), "application/json; charset=utf-8", `${name}.json`);
  if (fmt === "csv") return download(res, toCSV(data), "text/csv; charset=utf-8", `${name}.csv`);
  if (fmt === "zip") return baixarZip(res, backupZip(data, VERSION, fotos.doZip(data)), `${name}.zip`);
  if (fmt === "banco") return baixarBanco(res, uid);
  res.writeHead(404).end("Not found");
}

/** Baixar banco: uma cópia do memoria.db para abrir em outro programa, sem os Só eu vejo dos outros nem a senha do Wi-Fi. */
async function baixarBanco(res, uid) {
  const nao = await pedidoDaTela(() => soQuemAdministra(uid, "banco"));
  if (nao) return sendJson(res, nao.status, { error: nao.message, code: nao.code });
  // o que está na memória vai antes para o banco
  store.flush();
  historico.gravar();
  return download(res, store.banco.baixar(bancoPara(store, uid)), "application/vnd.sqlite3", `memoria-${fileStamp().slice(0, 10)}.db`);
}

/** O .zip sai à medida que é feito, uma foto por vez: nada se junta na memória, nem com um celular lento lendo. */
async function baixarZip(res, zip, name) {
  res.writeHead(200, { "Content-Type": "application/zip", "Content-Length": zip.size, "Content-Disposition": `attachment; filename="${name}"`, "Cache-Control": "no-store", ...SEC_HEADERS });
  try {
    await zip.write(
      (b) =>
        new Promise((ok, nao) => {
          const saiu = () => nao(new Error("a tela fechou no meio do arquivo"));
          if (res.destroyed) return saiu();
          res.once("close", saiu);
          res.write(b, () => (res.off("close", saiu), ok()));
        }),
    );
    res.end();
  } catch (err) {
    log.warn(`Exportar: ${err.message}`);
    res.destroy(); // meio arquivo: o navegador diz que não baixou
  }
}

/** Importar arquivos de texto (store.trazerTextos): os blocos novos aparecem em todas as telas, ao lado dos outros. */
function trazerTextos(textos) {
  const blocos = store.trazerTextos(textos);
  historico.semear(store.data);
  for (const b of blocos) broadcast({ kind: "block_restored", ...b });
  const n = { blocks: blocos.length, pages: blocos.reduce((soma, b) => soma + b.pages.length, 0) };
  log.info(`Textos importados: ${n.blocks} blocos, ${n.pages} folhas`);
  return n;
}

/** POST /api/import (body = the .zip or .json file, header x-file-name). */
export async function handleImport(req, res) {
  req.on("error", () => {});
  // Only who administers Home Assistant; asked before reading the file, which is then thrown away as it comes
  const uid = usuarioDe(req.headers);
  const nao = await pedidoDaTela(() => soQuemAdministra(uid, "importar"));
  if (nao) {
    req.resume();
    return sendJson(res, nao.status, { error: nao.message, code: nao.code });
  }
  let name = "";
  try {
    name = decodeURIComponent(req.headers["x-file-name"] || "");
  } catch {
    /* keep empty */
  }
  // Para o disco aos pedaços, e não inteiro na memória: com as fotos, um backup tem centenas de MB
  const tmp = path.join(DATA_DIR, `importar-${crypto.randomBytes(6).toString("hex")}.tmp`);
  let status = 200;
  let out;
  try {
    if ((await receberArquivo(req, tmp, MAX_IMPORT)) > MAX_IMPORT) {
      status = 413;
      out = { error: `O arquivo passa de ${Math.round(MAX_IMPORT / 1048576)} MB, o máximo para importar. Copie o .zip para a pasta share/memoria do Home Assistant e use Ver backups.` };
    } else {
      const raw = parseImport(tmp, name);
      if (raw && Array.isArray(raw.textos)) out = trazerTextos(raw.textos); // Os .txt e os .md
      else {
        fotos.trazer(raw && raw.fotos_do_zip);
        replaced(store.replaceAll(raw, "antes-de-importar", uid), `importado de ${name || "arquivo"}`);
        out = counts(uid);
      }
    }
  } catch (err) {
    log.warn(`Importação falhou: ${err.message}`);
    status = 400;
    out = { error: dizer(err), code: err.code || "failed" };
  }
  fs.rmSync(tmp, { force: true }); // antes da resposta: «pronto» quer dizer que nada dele ficou
  sendJson(res, status, out);
}
