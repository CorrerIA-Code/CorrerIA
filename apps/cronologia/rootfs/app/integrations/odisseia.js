// O que sai no OdisseIA (o app de filmes, séries, jogos e livros da mesma família) nos próximos 30 dias, na agenda, só para ler. O OdisseIA (0.86.0
// ou mais novo) grava share/odisseia/integracao.json: {app, nome, versao, gravado_em, painel, saem: [{id, tipo, titulo, episodio, dia, quem}]}; aqui
// só lemos esse arquivo.
import fs from "node:fs";
import path from "node:path";

const str = (v, max) => (typeof v === "string" ? v : "").trim().slice(0, max);
const KINDS = new Set(["serie", "filme", "jogo"]);
const DAY = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const MAX = 200;

/** One item of the file, only the known fields, with sizes and types checked (it is another app's data). */
export function cleanLeaves(x) {
  if (!x || typeof x !== "object" || !KINDS.has(x.tipo) || !DAY.test(x.dia || "")) return null;
  const id = str(x.id, 64);
  const title = str(x.titulo, 160);
  if (!id || !title) return null;
  const who = (Array.isArray(x.quem) ? x.quem : []).map((n) => str(n, 60)).filter(Boolean).slice(0, 20);
  return { id, tipo: x.tipo, titulo: title, episodio: str(x.episodio, 20), dia: x.dia, quem: who };
}

/** The OdisseIA in Home Assistant (/app/<slug>): anything else is not a link we open. */
const cleanPanel = (p) => (typeof p === "string" && /^\/app\/[a-z0-9_]{1,64}\/?$/.test(p) ? p : null);

export class Odisseia {
  /** enabled(): Mais › Configurações › Integrações › OdisseIA › O que sai na agenda (off by default). */
  constructor({ shareDir, log, onChange, enabled = () => false }) {
    this.file = path.join(shareDir, "odisseia", "integracao.json");
    this.log = log;
    this.onChange = onChange;
    this.enabled = enabled;
    this.state = { ligado: false, encontrado: false, versao: null, painel: null, saem: [] };
    this.timer = null;
  }

  /** The file, or null when the OdisseIA is not installed (or is older than 0.86.0). */
  info() {
    try {
      const j = JSON.parse(fs.readFileSync(this.file, "utf8"));
      return j && j.app === "odisseia" && Array.isArray(j.saem) ? j : null;
    } catch {
      return null;
    }
  }

  /** Reads the file again; the screens are told only when something changed. */
  refresh() {
    const before = JSON.stringify(this.state);
    const isEnabled = this.enabled();
    const j = this.info();
    this.state =
      isEnabled && j
        ? { ligado: isEnabled, encontrado: true, versao: str(j.versao, 20) || null, painel: cleanPanel(j.painel), saem: j.saem.slice(0, MAX).map(cleanLeaves).filter(Boolean) }
        : { ligado: isEnabled, encontrado: !!j, versao: null, painel: null, saem: [] };
    if (JSON.stringify(this.state) === before) return;
    if (isEnabled) this.log.info(j ? `OdisseIA ${this.state.versao || ""}: ${this.state.saem.length} na agenda` : "OdisseIA não encontrado");
    this.onChange();
  }

  /** At the start and every minute (one small file of the share folder). */
  start(every = 60000) {
    this.refresh();
    this.timer = setInterval(() => this.refresh(), every);
  }
}
