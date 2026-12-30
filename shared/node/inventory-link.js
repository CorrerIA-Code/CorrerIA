// Cômodos e equipamentos do InventarIA (o app de inventário da mesma família), no ResolvIA e no MemorIA. O InventarIA deixa em
// /share/inventario/integracao.json o endereço dele na rede interna dos apps e uma chave; aqui só lemos esse arquivo e
// chamamos /api/integracao/comodos e /api/integracao/itens.
import path from "node:path";
import { PEOPLE_COLORS as COLORS } from "./people-colors.js"; // the palette of 12 (the same in every app)

import { again } from "./retry.js";
import { readLink } from "./app-link.js";

const coded = (code, message) => Object.assign(new Error(message), { code });
/** O que a tela e a IA leem: o que o InventarIA disse ou, sem resposta dele, a frase da família (era «fetch failed»). */
const NO_ANSWER = "O InventarIA não respondeu. Espere um pouco e tente de novo.";
const sentenceOf = (err) => err.frase || NO_ANSWER;
const EVERY_MS = 10 * 60 * 1000;

const ID = /^[A-Za-z0-9_-]{1,64}$/;

/** Map: id -> id de quem ficou no lugar, dos itens que o InventarIA juntou; quem ainda existe lá fica como está. */
function mergedOf(items) {
  const itemList = (Array.isArray(items) ? items : []).filter((x) => x && typeof x.id === "string" && ID.test(x.id));
  const aliveItems = new Set(itemList.map((x) => x.id));
  return new Map(itemList.flatMap((x) => (Array.isArray(x.juntados) ? x.juntados : []).filter((id) => typeof id === "string" && ID.test(id) && !aliveItems.has(id)).map((id) => [id, x.id])));
}

export class InventoryLink {
  /** enabled(): Mais › Configurações › Integrações › InventarIA › cômodos on; items(): equipamentos on (both off by default). */
  constructor({ app, shareDir, log, enabled = () => false, items = () => false, bens: assets = () => false, soBens: assetsOnly = () => false, onChange = () => {} }) {
    this.app = app;
    this.file = path.join(shareDir, "inventario", "integracao.json");
    this.log = log;
    this.enabled = enabled;
    this.items = items;
    // Usar bens: off, the area Bens (and its items) stays out of everything here; state.bens says the InventarIA has it
    this.bens = assets;
    // Usar bens sem os equipamentos, só os itens da área Bens
    this.soBens = assetsOnly;
    this.onChange = onChange;
    this.state = { encontrado: false, comodos: [], itens: [], erro: null, versao: null, at: null };
    // Id de quem saiu -> id de quem ficou: os itens juntados lá (o Juntar do InventarIA 1.226.1)
    this.juntados = new Map();
    this.busy = null;
    this.timer = null;
    this.lastLog = "";
    this.deNovo = again(() => this.refresh().catch(() => {}));
  }

  /** The connection file, or null when the InventarIA is not installed (or is older than 1.14.0). */
  info() {
    return readLink(this.file);
  }

  async request(route) {
    const info = this.info();
    if (!info) throw coded("no_inventaria", "InventarIA não encontrado neste Home Assistant (precisa da versão 1.14.0 ou mais nova).");
    let last;
    for (const base of [info.url, info.ip_url].filter(Boolean)) {
      try {
        const res = await fetch(`${base}${route}`, { headers: { authorization: `Bearer ${info.chave}`, "x-app": this.app }, signal: AbortSignal.timeout(15000) });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) throw Object.assign(new Error(out.error || `O InventarIA respondeu ${res.status}`), { code: "inventaria_error", http: true, status: res.status, frase: out.error });
        return out;
      } catch (err) {
        last = err;
        if (err.http) break; // it answered: no point trying the other address
      }
    }
    throw last;
  }

  /** Reads the rooms again; tells the screens when something changed. */
  refresh() {
    if (this.busy) return this.busy;
    this.busy = (async () => {
      const before = JSON.stringify(this.state);
      let noResponse = false;
      if (!this.enabled() && !this.items()) {
        this.state = { encontrado: !!this.info(), comodos: [], itens: [], erro: null, versao: null, at: null };
      } else if (!this.info()) {
        this.state = { encontrado: false, comodos: [], itens: [], erro: null, versao: null, at: null };
      } else {
        try {
          // the rooms always come (the equipment is grouped by them)
          const out = await this.request("/api/integracao/comodos");
          const rooms = (Array.isArray(out.comodos) ? out.comodos : [])
            .filter((c) => c && typeof c.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(c.id))
            .slice(0, 80)
            // tipo "bens": the area Bens of the InventarIA (house, car: outside the house), always the last one; cor: the color of the room there
            // (an id of the palette of 12), for its buttons here
            .map((c) => ({ id: c.id, nome: String(c.nome || c.id).slice(0, 60), itens: Number(c.itens) || 0, ...(c.tipo === "bens" ? { tipo: "bens" } : {}), ...(COLORS.includes(c.cor) ? { cor: c.cor } : {}) }));
          let items = [];
          let error = null;
          if (this.items()) {
            try {
              const got = await this.whole("/api/integracao/itens", "itens");
              this.juntados = mergedOf(got.itens);
              items = (Array.isArray(got.itens) ? got.itens : [])
                .filter((i) => i && typeof i.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(i.id) && i.nome)
                .map((i) => ({ id: i.id, nome: String(i.nome).slice(0, 120), comodo: typeof i.comodo === "string" ? i.comodo : "", zona: String(i.zona || "").slice(0, 60) }));
            } catch (err) {
              // an InventarIA 1.14.0 has the rooms but not the items
              error = err.status === 404 ? "Para os equipamentos, atualize o InventarIA (1.15.0 ou mais nova)." : sentenceOf(err);
              items = this.state.itens || [];
              noResponse = !err.http;
            }
          }
          const area = rooms.find((c) => c.tipo === "bens");
          const noAssets = area && !this.bens();
          if (this.soBens()) items = area ? items.filter((i) => i.comodo === area.id) : [];
          this.state = {
            encontrado: true,
            comodos: noAssets ? rooms.filter((c) => c !== area) : rooms,
            itens: noAssets ? items.filter((i) => i.comodo !== area.id) : items,
            erro: error,
            versao: out.versao || null,
            at: new Date().toISOString(),
            ...(area ? { bens: true } : {}),
          };
          this.lastLog = "";
        } catch (err) {
          // keep the rooms read before: a restart of the InventarIA should not empty the tasks
          this.state = { ...this.state, encontrado: true, erro: sentenceOf(err) };
          noResponse = !err.http;
          if (this.lastLog !== err.message) this.log.warn(`InventarIA: ${err.message}`);
          this.lastLog = err.message;
        }
      }
      // Os apps ligam juntos (uma queda de luz): sem resposta, pergunta de novo logo, e não só na próxima leitura
      this.deNovo(noResponse);
      if (JSON.stringify(this.state) !== before) this.onChange();
      return this.state;
    })().finally(() => {
      this.busy = null;
    });
    return this.busy;
  }

  /** A lista inteira: a resposta diz o `total`, e o resto vem com ?de=. O InventarIA de antes manda uma parte só. */
  async whole(route, what) {
    const out = await this.request(route);
    const rows = Array.isArray(out[what]) ? out[what] : [];
    while (rows.length && rows.length < (Number(out.total) || 0)) {
      const more = (await this.request(`${route}?de=${rows.length}`))[what];
      if (!Array.isArray(more) || !more.length) break;
      rows.push(...more);
    }
    return { ...out, [what]: rows };
  }

  /**
   * Os consumíveis de lá, com a validade (o Usar antes de vencer do Cardápio da semana), por um minuto. Só com Usar consumíveis ligado no
   * InventarIA; sem ele, ou sem resposta, nenhum.
   */
  async consumiveis() {
    if (!this.info()) return [];
    if (this.lidos && Date.now() - this.lidos.at < 60000) return this.lidos.lista;
    try {
      const out = await this.whole("/api/integracao/consumiveis", "consumiveis");
      this.lidos = { at: Date.now(), lista: Array.isArray(out.consumiveis) ? out.consumiveis : [] };
      return this.lidos.lista;
    } catch (err) {
      this.log.warn(`InventarIA: os consumíveis não vieram: ${err.message}`);
      return [];
    }
  }

  start() {
    this.refresh().catch(() => {});
    clearInterval(this.timer);
    this.timer = setInterval(() => this.refresh().catch(() => {}), EVERY_MS);
  }

  /** "Geladeira (Cozinha)": an item with its room, for the AI and the pickers. */
  itemLabel(i) {
    const room = this.nameOf(i.comodo);
    return room ? `${i.nome} (${room})` : i.nome;
  }

  /** The name of a room id (or null). */
  nameOf(id) {
    const c = this.state.comodos.find((x) => x.id === id);
    return c ? c.nome : null;
  }
}
