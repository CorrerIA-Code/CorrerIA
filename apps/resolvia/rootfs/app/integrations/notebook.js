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
import { localIso } from "../shared/correria.js";
import { NotebookInbox, dayInName, when } from "../shared/notebook-inbox.js";

const ATTACHMENT_RE = /^([a-f0-9]{16})\.(jpg|png|pdf)$/;

const pad = (n) => String(n).padStart(2, "0");
/** 13/12 */
const monthDay = (ms) => {
  const d = new Date(ms);
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}`;
};

const TEXT = {
  fila: () => "Na fila do CorrerIA",
  enviado: (s) => `Enviado ao Gemini Notebook em ${s.em ? monthDay(s.em) : "—"}`,
  repetido: () => "Já estava no Gemini Notebook",
  erro: (s) => `Não foi enviado: ${s.motivo || "o CorrerIA não disse o motivo"}`,
};

export class Notebook extends NotebookInbox {
  constructor(options) {
    super("anexos", options);
  }

  /** Põe a cópia do anexo (o arquivo do app e o conteúdo) na pasta de entrada, com o título. -> {slug}. */
  doSend(file, data, title) {
    const m = ATTACHMENT_RE.exec(String(file));
    if (!m || !Buffer.isBuffer(data)) throw Object.assign(new Error("Esse anexo não existe mais."), { code: "not_found" });
    const now = this.agora();
    const slug = `${m[1]}-${dayInName(now)}`;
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
