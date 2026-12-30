// «Mandar ao Gemini Notebook» de um anexo de uma
// tarefa. O ResolvIA não guarda nenhuma chave do Google: ele põe uma cópia do arquivo na pasta de entrada dele no share (o
// contrato da pasta, no CONTRATO.md do CorrerIA) e o CorrerIA, conectado ao Gemini Notebook, manda cada arquivo, apaga o que
// mandou e diz como foi no share/correria/notebook/estado.json ({conectado, ultimo: {"resolvia/<slug>": {estado, em, motivo}}}).
// - share/resolvia/notebook/entrada/<slug>.<pdf|jpg|png>, com <slug> = o nome do arquivo no app (16 letras e números, sem
//   nada do que a pessoa escreveu) e o dia (<arquivo>-<aaaammdd>);
// - o <slug>.json ao lado: {titulo: "<tarefa> — <nome do anexo>", app: "resolvia", pedido_em};
// - /data/notebook.json (600): o último envio de cada anexo (o slug e quando), para o status na tela.
// Um erro ao ler o estado só deixa o Gemini Notebook desconectado aqui; nunca derruba um pedido.
import fs from "node:fs";
import path from "node:path";
import { localIso } from "../shared/correria.js";

const FILE_PATH = "notebook.json";
const ATTACHMENT_RE = /^([a-f0-9]{16})\.(jpg|png|pdf)$/;

const pad = (n) => String(n).padStart(2, "0");
const ymd = (ms) => {
  const d = new Date(ms);
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}`;
};
/** 13/12 */
const monthDay = (ms) => {
  const d = new Date(ms);
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}`;
};

/** O em do CorrerIA em ms: um número (ms ou segundos) ou uma data (ISO); o resto, null. */
export function when(v) {
  if (typeof v === "number" && Number.isFinite(v) && v > 0) return v < 1e11 ? v * 1000 : v;
  if (typeof v !== "string") return null;
  const t = Date.parse(v);
  return Number.isFinite(t) ? t : null;
}

const TEXT = {
  fila: () => "Na fila do CorrerIA",
  enviado: (s) => `Enviado ao Gemini Notebook em ${s.em ? monthDay(s.em) : "—"}`,
  repetido: () => "Já estava no Gemini Notebook",
  erro: (s) => `Não foi enviado: ${s.motivo || "o CorrerIA não disse o motivo"}`,
};

export class Notebook {
  /** shareRoot: a pasta share (a do CorrerIA fica em correria/notebook); appDir: a do app (share/resolvia); dataDir: /data. */
  constructor({ shareRoot, appDir, dataDir, log, agora: now = () => Date.now() }) {
    this.estadoArq = path.join(shareRoot, "correria", "notebook", "estado.json");
    this.entrada = path.join(appDir, "notebook", "entrada");
    this.arq = path.join(dataDir, FILE_PATH);
    this.log = log;
    this.agora = now;
    this._state = { mtime: -1, valor: {} };
    this.reg = { versao: 1, anexos: {} };
    try {
      const raw = JSON.parse(fs.readFileSync(this.arq, "utf8"));
      if (raw && raw.anexos && typeof raw.anexos === "object" && !Array.isArray(raw.anexos)) this.reg.anexos = raw.anexos;
    } catch (err) {
      if (err.code !== "ENOENT") this.log.warn(`Gemini Notebook: não consegui ler ${FILE_PATH}: ${err.message}`);
    }
  }

  /** O estado.json do CorrerIA, lido de novo só quando muda; sem ele (ou estragado), {}. */
  estado() {
    let st;
    try {
      st = fs.statSync(this.estadoArq);
    } catch {
      this._state = { mtime: -1, valor: {} };
      return this._state.valor;
    }
    if (st.mtimeMs !== this._state.mtime) {
      let value = {};
      try {
        const raw = JSON.parse(fs.readFileSync(this.estadoArq, "utf8"));
        if (raw && typeof raw === "object" && !Array.isArray(raw)) value = raw;
      } catch {
        /* meio escrito: da próxima vez */
      }
      this._state = { mtime: st.mtimeMs, valor: value };
    }
    return this._state.valor;
  }

  conectado() {
    return this.estado().conectado === true;
  }

  _ultimo() {
    const u = this.estado().ultimo;
    return u && typeof u === "object" && !Array.isArray(u) ? u : {};
  }

  /** Põe a cópia do anexo (o arquivo do app e o conteúdo) na pasta de entrada, com o título. -> {slug}. */
  doSend(file, data, title) {
    const m = ATTACHMENT_RE.exec(String(file));
    if (!m || !Buffer.isBuffer(data)) throw Object.assign(new Error("Esse anexo não existe mais."), { code: "not_found" });
    const now = this.agora();
    const slug = `${m[1]}-${ymd(now)}`;
    // o que o CorrerIA já dizia deste nome (o mesmo anexo, de novo no mesmo dia): só o que mudar depois vale
    const before = this._ultimo()[`resolvia/${slug}`];
    fs.mkdirSync(this.entrada, { recursive: true });
    // o .json antes do arquivo: quando o arquivo aparece, o título já está lá; cada um de uma vez (tmp + rename)
    this._writes(`${slug}.json`, JSON.stringify({ titulo: String(title || "Anexo do ResolvIA").slice(0, 200), app: "resolvia", pedido_em: localIso(new Date(now)) }));
    this._writes(`${slug}.${m[2]}`, data);
    this.reg.anexos[file] = { slug, em: now, ...(before ? { visto: JSON.stringify(before) } : {}) };
    this._save();
    return { slug };
  }

  _writes(name, content) {
    const target = path.join(this.entrada, name);
    fs.writeFileSync(`${target}.tmp`, content);
    fs.renameSync(`${target}.tmp`, target);
  }

  _save() {
    try {
      fs.writeFileSync(`${this.arq}.tmp`, JSON.stringify(this.reg), { mode: 0o600 });
      fs.renameSync(`${this.arq}.tmp`, this.arq);
    } catch (err) {
      this.log.warn(`Gemini Notebook: não consegui gravar ${FILE_PATH}: ${err.message}`);
    }
  }

  /** Como foi o último envio do anexo: {estado: fila|enviado|repetido|erro, em, motivo, texto}; null: nunca mandado. */
  status(file) {
    const rec = this.reg.anexos[file];
    if (!rec || typeof rec.slug !== "string") return null;
    const u = this._ultimo()[`resolvia/${rec.slug}`];
    let s;
    if (!u || typeof u !== "object" || !["enviado", "erro", "repetido"].includes(u.estado) || JSON.stringify(u) === rec.visto) s = { estado: "fila" };
    else s = { estado: u.estado, em: when(u.em) || rec.em, motivo: typeof u.motivo === "string" ? u.motivo.slice(0, 200) : "" };
    return { ...s, texto: TEXT[s.estado](s) };
  }

  /** O que a tela mostra: {conectado, anexos: {arquivo: {estado, texto}}} (só os anexos dados: os que estão em uso). */
  toScreen(inUse, isConnected = this.conectado()) {
    const attachments = {};
    for (const f of Object.keys(this.reg.anexos)) {
      if (!inUse.has(f)) continue;
      const s = this.status(f);
      if (s) attachments[f] = { estado: s.estado, texto: s.texto };
    }
    return { conectado: isConnected, anexos: attachments };
  }

  /** Os anexos que saíram das tarefas saem daqui também. */
  forget(files) {
    const outside = (files || []).filter((f) => this.reg.anexos[f]);
    if (!outside.length) return;
    for (const f of outside) delete this.reg.anexos[f];
    this._save();
  }
}
