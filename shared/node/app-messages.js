// Os recados entre o CronologIA e o ResolvIA (este arquivo é o mesmo nos dois). Um avisa o outro por um evento do Home Assistant,
// que não chega a quem está fechado (uma atualização, o computador reiniciando): os pontos, o cômodo, o prazo e o fim de uma
// repetição se perdiam, e a tela dizia que deu certo. Quem manda guarda o recado em share/<app>/recados.json antes do evento, que
// leva o id dele (recado). Quem recebe faz, ao abrir e a cada minuto, os que não chegaram, na ordem, e anota cada um em
// /data/recados.json antes de fazer: nenhum é feito duas vezes.
// Com um app de antes do outro lado, tudo segue pelo evento: ele não lê o arquivo nem o id, e o evento dele, sem id, vale como sempre.
// Um recado espera até 7 dias, e no máximo 300 deles. Não vão no backup, e o Começar do zero os tira, nos dois lados.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

const DAY = 86400000;
export const VALID_MS = 7 * DAY;
export const MAX_VOICE_NOTES = 300;
const MAX_LETTERS = 500000; // o que o arquivo guarda, em letras; ele nunca passa muito disso, e o maior não é lido
const MAX_SEEN = 2000;
const ID = /^[a-z0-9]{6,12}-[a-f0-9]{8}$/;

/** O JSON de um arquivo; null se não há, se não abre (falhou(erro)) ou se é grande demais. */
function read(file, failed = () => {}) {
  try {
    return fs.statSync(file).size > 8 * MAX_LETTERS ? null : JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (err) {
    if (err.code !== "ENOENT") failed(err);
    return null;
  }
}

const isValid = (r) => !!r && ID.test(r.id) && Math.abs(Date.now() - r.em) < VALID_MS && typeof r.evento === "string" && !!r.dados && typeof r.dados === "object" && !Array.isArray(r.dados);
const itemList = (j) => (j && Array.isArray(j.recados) ? j.recados : []).filter(isValid);

export class AppMessages {
  /**
   * app e outro: as pastas dos dois em share; eventos: os que este app recebe; pode(evento, dados, em): se já dá para fazer (a lista ou o
   * calendário chegou); fazer(evento, dados, em): faz (em: quando foi mandado).
   */
  constructor({ app, outro: other, shareDir, dataDir, log, eventos: events, fazer: make, pode: can = () => true }) {
    Object.assign(this, { app, log, eventos: events, fazer: make, pode: can, ocupado: false, denovo: false, avisou: false, naoLi: false });
    this.meus = path.join(shareDir, app, "recados.json");
    this.deles = path.join(shareDir, other, "recados.json");
    this.feitos = path.join(dataDir, "recados.json");
    this.fila = itemList(read(this.meus));
    const f = read(this.feitos);
    const readData = !!f && Number.isFinite(f.desde) && !!f.vistos && typeof f.vistos === "object";
    this.vistos = new Map(readData ? Object.entries(f.vistos) : []);
    // na primeira vez, só o que for mandado daqui em diante: o de antes já chegou pelo evento
    this.desde = readData ? f.desde : Date.now();
    this.anotou = readData || this.noteDown();
    this.esperando(); // já ao ligar: o registro diz se o arquivo do outro não abre (o apparmor.txt deste app tem de deixar)
  }

  gravar(file, content) {
    try {
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(`${file}.tmp`, JSON.stringify(content));
      fs.renameSync(`${file}.tmp`, file);
      this.avisou = false;
      return true;
    } catch (err) {
      if (!this.avisou) this.log.warn(`Não consegui gravar ${file}: ${err.message}`);
      this.avisou = true;
      return false;
    }
  }

  // ---------------------------------------------------------------- quem manda

  /** Guarda o que vai ser mandado e devolve os dados do evento, com o id do recado. */
  guardar(event, data) {
    const at = Date.now();
    const id = `${at.toString(36)}-${crypto.randomBytes(4).toString("hex")}`;
    const queue = [...this.fila, { id, em: at, evento: event, dados: data }].filter(isValid).slice(-MAX_VOICE_NOTES);
    let letters = 0;
    const src = queue.findLastIndex((r) => (letters += JSON.stringify(r).length) > MAX_LETTERS); // os mais velhos saem
    this.fila = queue.slice(src + 1);
    this.gravar(this.meus, { app: this.app, recados: this.fila });
    return { ...data, recado: id };
  }

  // ---------------------------------------------------------------- quem recebe

  /** Os recados do outro app que este não fez, na ordem. */
  esperando() {
    const failed = (err) => {
      if (!this.naoLi) this.log.warn(`Não consegui ler ${this.deles}: ${err.message}`);
      this.naoLi = true;
    };
    return itemList(read(this.deles, failed)).filter((r) => r.em >= this.desde && this.eventos.includes(r.evento) && !this.vistos.has(r.id));
  }

  /** O evento chegou. O recado dele é feito na vez dele, depois dos que faltavam; o de um app de antes (sem id), na hora. */
  async chegou(event, data) {
    const id = String((data && data.recado) || "");
    if (!ID.test(id)) return this.faz({ evento: event, dados: data, em: Date.now() });
    await this.conferir();
    if (this.vistos.has(id) || (this.anotou && this.esperando().some((r) => r.id === id))) return;
    this.noteDown(id); // quem mandou não conseguiu guardar (ou este app, anotar): só o evento
    await this.faz({ evento: event, dados: data, em: Date.now() });
  }

  /** Faz o que o outro mandou com este app fechado. */
  async conferir() {
    this.denovo = true;
    if (this.ocupado) return;
    this.ocupado = true;
    try {
      while (this.denovo) {
        this.denovo = false;
        for (const r of this.esperando()) {
          if (r.em < this.desde || !this.pode(r.evento, r.dados, r.em)) continue; // (o Começar do zero no meio)
          if (!this.noteDown(r.id)) return void this.vistos.delete(r.id); // sem anotar, seria feito de novo ao reabrir o app
          await this.faz(r);
        }
      }
    } finally {
      this.ocupado = false;
    }
  }

  async faz({ evento: event, dados: data, em: at }) {
    try {
      await this.fazer(event, data, at);
    } catch (err) {
      this.log.warn(`${event}: ${err.message}`);
    }
  }

  noteDown(id) {
    if (id) this.vistos.set(id, Date.now());
    const seenItems = [...this.vistos].filter(([, at]) => Math.abs(Date.now() - at) < 2 * VALID_MS).slice(-MAX_SEEN);
    this.vistos = new Map(seenItems);
    this.anotou = this.gravar(this.feitos, { desde: this.desde, vistos: Object.fromEntries(seenItems) });
    return this.anotou;
  }

  /** O Começar do zero: o que esperava sai, o que este app mandou e o que ia receber. */
  zerar() {
    this.fila = [];
    this.gravar(this.meus, { app: this.app, recados: [] });
    this.vistos.clear();
    this.desde = Date.now();
    this.noteDown();
  }
}
