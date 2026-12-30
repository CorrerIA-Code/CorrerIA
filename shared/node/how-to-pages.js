// Como se faz: a folha do MemorIA que explica uma tarefa ou uma rotina. Igual no ResolvIA e no CronologIA. O MemorIA deixa em
// /share/memoria/integracao.json o endereço dele na rede interna dos apps, uma chave, a rota das folhas e o caminho que abre uma; aqui só lemos esse
// arquivo e pedimos a lista ({id, titulo, bloco}), quando a pessoa vai escolher. O texto da folha nunca vem: quem abre é o MemorIA, que não conta
// aos outros apps as folhas dos blocos Só eu vejo.
import fs from "node:fs";
import path from "node:path";

const IS_VALID = 20000; // a lista de antes, enquanto a janela está aberta
const single = (v, max) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, max).trim() : "");
const OUT_MARK = "O MemorIA não respondeu. Confira se ele está ligado.";
const noAccent = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

/** {id, titulo} do que veio, ou null: o que se guarda de uma tarefa ou rotina. */
export function sheetOk(v) {
  const id = v && typeof v === "object" && typeof v.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(v.id) ? v.id : "";
  return id ? { id, titulo: single(v.titulo, 120) || "Folha" } : null;
}

export class Sheets {
  /** app: o nome de quem pede. */
  constructor({ shareRoot, app, log, pedir: askFor = fetch, agora: now = Date.now }) {
    Object.assign(this, { file: path.join(shareRoot, "memoria", "integracao.json"), app, log, pedir: askFor, agora: now });
    this.lida = null; // {em, folhas}
  }

  /** O arquivo da ligação, ou null: sem o MemorIA, ou com um de antes da 1.140.0. */
  info() {
    try {
      const j = JSON.parse(fs.readFileSync(this.file, "utf8"));
      return j && j.url && j.chave && /^\/[a-z/]+$/.test(j.folhas || "") ? j : null;
    } catch {
      return null;
    }
  }

  /** Para a tela: {tem, abre}: abre é o caminho do MemorIA no Home Assistant em que entra o id da folha (null: fora dele). */
  estado() {
    const i = this.info();
    const dashboard = i && /^\/app\/[a-z0-9_]{1,64}$/.test(i.painel || "") && /^\/[a-z]+\/$/.test(i.abre_folha || "") ? i.painel + i.abre_folha : null;
    return { tem: !!i, abre: dashboard };
  }

  /** As folhas para escolher: [{id, titulo, bloco}], da mudada por último para a mais antiga. */
  async lista() {
    if (this.lida && this.agora() - this.lida.em < IS_VALID) return this.lida.folhas;
    const i = this.info();
    if (!i) throw Object.assign(new Error("Instale ou atualize o MemorIA (1.140.0 ou mais novo)."), { code: "sem_memoria" });
    for (const base of [i.url, i.ip_url].filter(Boolean)) {
      try {
        const res = await this.pedir(`${String(base).replace(/\/+$/, "")}${i.folhas}`, { headers: { authorization: `Bearer ${i.chave}`, "x-app": this.app }, signal: AbortSignal.timeout(10000) });
        const j = res.ok ? await res.json() : null;
        if (!j || !Array.isArray(j.folhas)) throw new Error(`resposta ${res.status}`);
        const sheets = j.folhas.map((f) => ({ ...sheetOk(f), bloco: single(f && f.bloco, 60) })).filter((f) => f.id);
        this.lida = { em: this.agora(), folhas: sheets };
        return sheets;
      } catch (err) {
        this.log.warn(`MemorIA: ${(err.cause && err.cause.code) || err.message}`);
      }
    }
    throw Object.assign(new Error(OUT_MARK), { code: "memoria" });
  }

  /** A folha pelo id ou pelo título (o CorrerIA); "" ou null tira. Um nome de várias: o erro diz quais. */
  async acha(v) {
    const t = single(v, 160);
    if (!t) return null;
    const everyOne = await this.lista();
    const n = noAccent(t);
    const id = everyOne.find((f) => f.id === t);
    const equal = id ? [id] : everyOne.filter((f) => noAccent(f.titulo) === n);
    const l = equal.length ? equal : everyOne.filter((f) => noAccent(f.titulo).includes(n));
    if (l.length === 1) return sheetOk(l[0]);
    if (!l.length) throw new Error(`não achei a folha "${t}" no MemorIA.`);
    throw new Error(`há mais de uma folha com esse nome: ${l.slice(0, 8).map((f) => `${f.titulo}, em ${f.bloco} (id ${f.id})`).join("; ")}. Diga o id.`);
  }
}
