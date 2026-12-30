// A pasta de entrada do Gemini Notebook, que o CorrerIA esvazia: o que é igual em quem manda. O app põe o arquivo em share/<app>/notebook/entrada; o CorrerIA manda, apaga e
// diz como foi no share/correria/notebook/estado.json ({conectado, ultimo: {"<app>/<slug>": {estado, em, motivo}}}). O último envio de cada coisa fica no /data/notebook.json (600).
// Um erro ao ler o estado só deixa o Gemini Notebook desconectado; nunca derruba um pedido.
import fs from "node:fs";
import path from "node:path";
import { toIsoDay } from "./dates.js";

const FILE_PATH = "notebook.json";
const isObject = (v) => !!v && typeof v === "object" && !Array.isArray(v);

/** O dia no nome de um arquivo: AAAAMMDD. */
export const dayInName = (ms) => toIsoDay(ms).replaceAll("-", "");

/** O em do CorrerIA em ms: um número (ms ou segundos), uma data com hora (ISO) ou só o dia; o resto, null. */
export function when(v) {
  if (typeof v === "number" && Number.isFinite(v) && v > 0) return v < 1e11 ? v * 1000 : v;
  if (typeof v !== "string") return null;
  const day = /^(\d{4})-(\d\d)-(\d\d)$/.exec(v.trim());
  if (day) return new Date(+day[1], +day[2] - 1, +day[3]).getTime();
  const t = Date.parse(v);
  return Number.isFinite(t) ? t : null;
}

export class NotebookInbox {
  /**
   * kept: o nome da lista do que se manda, no registro («blocos», «anexos»). shareRoot: a pasta share (a do CorrerIA fica em correria/notebook); appDir: a do app;
   * dataDir: /data; agora(): o relógio (os testes trocam).
   */
  constructor(kept, { shareRoot, appDir, dataDir, log, agora: now = () => Date.now() }) {
    this.estadoArq = path.join(shareRoot, "correria", "notebook", "estado.json");
    this.entrada = path.join(appDir, "notebook", "entrada");
    this.arq = path.join(dataDir, FILE_PATH);
    this.log = log;
    this.agora = now;
    this._state = { mtime: -1, valor: {} };
    this.reg = { versao: 1, [kept]: {} };
    try {
      const raw = JSON.parse(fs.readFileSync(this.arq, "utf8"));
      if (isObject(raw) && isObject(raw[kept])) this.reg[kept] = raw[kept];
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
        if (isObject(raw)) value = raw;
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
    return isObject(u) ? u : {};
  }

  /** De uma vez: quem lê a pasta nunca vê um arquivo pela metade. */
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
}
