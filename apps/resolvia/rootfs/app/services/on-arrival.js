// Lembrar ao chegar num lugar: a tarefa guarda um ou mais lugares do mapa do Home Assistant (zone.*), e quem chega a um deles recebe a tarefa no
// celular, com Concluir e Mais tarde (o mesmo aviso do Lembrar alguém, shared/remind.js). O Home Assistant diz onde cada pessoa está: o estado do
// person.* é o nome do lugar, «home» em casa e «not_home» fora de todos. Aqui fica só o último lugar de cada uma, na memória: nada disso vai para a
// tela, o backup ou o registro.
import { appTitle } from "../shared/phones.js";

const FAR = 15 * 60 * 1000; // o sinal do celular que some e volta não é uma chegada
const TOGETHER = 5; // com mais do que isto, um aviso só, com os nomes
const NAMES = 10;
const TRY_FOR = 30 * 60 * 1000; // o aviso que nenhum celular recebeu sai de novo, de minuto em minuto, enquanto a pessoa está no lugar
const NO_SIGNAL = new Set(["", "unknown", "unavailable"]);
const lowerCase = (x) => String(x || "").trim().toLowerCase();

/** A chave de um lembrete de chegada: a da tarefa e a pessoa (cada uma recebe o seu, e o de uma não segura o da outra). */
export const personKey = (key, person) => `${key}|${person}`;
/** A chave da tarefa, sem a pessoa. */
export const noPerson = (key) => String(key).replace(/\|person\.[a-z0-9_]+$/, "");

export class OnArrival {
  /**
   * pessoas() → [{id, name, user_id, phones}]; tarefas(zona, nome) → [{chave, nome}], as que faltam nesse lugar, das listas
   * dessa pessoa ou da casa; url(): a tela que o aviso de várias abre; icone: o do aviso no Android.
   */
  constructor({ ha, lembrar: remember, pessoas: peopleList, tarefas: tasks, url = () => null, icone: iconName, log, agora: now = Date.now }) {
    Object.assign(this, { ha, lembrar: remember, pessoas: peopleList, tarefas: tasks, url, icone: iconName, log, agora: now });
    this.zonas = new Map(); // zone.x → {id, nome, estado}
    this.onde = new Map(); // person.x → zone.x, ou null fora de todos
    this.saiu = new Map(); // «person.x zone.y» → quando saiu
    this.missed = new Map(); // «person.x zone.y» → {id, zone, since}: a chegada que nenhum celular recebeu
  }

  /** Os lugares do mapa, pelo nome, com Casa na frente: [{id, nome}]. */
  lista() {
    const home = (z) => (z.id === "zone.home" ? 0 : 1);
    return [...this.zonas.values()].sort((a, b) => home(a) - home(b) || a.nome.localeCompare(b.nome, "pt-BR")).map(({ id, nome: name }) => ({ id, nome: name }));
  }

  /** O estado novo de um zone.* (null: apagado). O lugar passivo só serve às automações: ninguém «está» nele. */
  zona(id, st) {
    const a = (st && st.attributes) || {};
    if (!st || a.passive === true) return void this.zonas.delete(id);
    const name = String(a.friendly_name || id.slice(5)).trim().slice(0, 60);
    this.zonas.set(id, { id, nome: id === "zone.home" ? "Casa" : name, estado: id === "zone.home" ? "home" : lowerCase(name) });
  }

  /** O estado novo de um person.*; devolve o lugar aonde a pessoa acabou de chegar, ou null. */
  pessoa(id, st) {
    if (!st) {
      this.onde.delete(id);
      return null;
    }
    const state = lowerCase(st.state);
    if (NO_SIGNAL.has(state)) return null; // fica o último lugar
    const zone = ([...this.zonas.values()].find((z) => z.estado === state) || { id: null }).id;
    const before = this.onde.get(id);
    this.onde.set(id, zone);
    if (before === undefined || before === zone) return null; // a primeira vez que o app a vê: só guarda onde ela está
    const t = this.agora();
    if (before) this.saiu.set(`${id} ${before}`, t);
    if (!zone || t - (this.saiu.get(`${id} ${zone}`) ?? -Infinity) < FAR) return null;
    return zone;
  }

  /** Manda a quem chegou o que falta nesse lugar; devolve quantos avisos foram. O que nenhum celular recebeu espera o tick. */
  async chegou(id, zone, since = this.agora()) {
    const key = `${id} ${zone}`;
    this.missed.delete(key);
    let failed = true;
    try {
      const r = await this.deliver(id, zone);
      failed = r.failed;
      return r.count;
    } finally {
      if (failed && this.agora() - since < TRY_FOR) this.missed.set(key, { id, zone, since });
    }
  }

  /** De minuto em minuto: as chegadas que nenhum celular recebeu, de quem ainda está lá. */
  async tick() {
    if (!this.ha.ready) return;
    for (const [key, { id, zone, since }] of [...this.missed])
      if (this.onde.get(id) === zone) await this.chegou(id, zone, since);
      else this.missed.delete(key);
  }

  async deliver(id, zone) {
    const place = this.zonas.get(zone);
    const who = place && (await this.pessoas()).find((p) => p.id === id);
    if (!who || !who.phones.length) return { count: 0, failed: false };
    const missing = this.tarefas(zone, who.name);
    if (missing.length > TOGETHER) {
      const url = this.url();
      const more = missing.length - NAMES;
      const count = await this.lembrar.envia(who.phones, {
        title: appTitle("ResolvIA", `📍 ${place.nome}: faltam ${missing.length}`),
        message: [...missing.slice(0, NAMES).map((x) => `• ${x.nome}`), ...(more > 0 ? [`e mais ${more}`] : [])].join("\n"),
        data: { tag: "resolvia-chegar", group: "resolvia-lembretes", channel: "Lembretes", notification_icon: this.icone, importance: "high", priority: "high", ttl: 0, ...(url ? { url, clickAction: url } : {}) },
      });
      return { count, failed: !count };
    }
    const r = { count: 0, failed: false };
    for (const x of missing) {
      try {
        await this.lembrar.manda(personKey(x.chave, id), who, { titulo: `📍 ${place.nome}` });
        r.count++;
      } catch (err) {
        if (err.code === "send_failed") r.failed = true;
        if (err.code !== "wait") this.log.warn(`Lembrar ao chegar: ${err.message}`); // wait: recebeu este há menos de 1 hora
      }
    }
    return r;
  }

  /**
   * De quem falta o celular ou a localização dele, pelo nome: quem não receberia nada. estados: os do Home Assistant agora.
   * A localização vem do app do Home Assistant do celular (um device_tracker de GPS com um estado de verdade).
   */
  async sem(states) {
    const by = new Map((states || []).map((s) => [s.entity_id, s]));
    const gps = (id) => {
      const t = by.get(id);
      return !!t && !NO_SIGNAL.has(lowerCase(t.state)) && (t.attributes || {}).source_type === "gps";
    };
    return (await this.pessoas())
      .filter((p) => !p.phones.length || !(((by.get(p.id) || {}).attributes || {}).device_trackers || []).some(gps))
      .map((p) => p.name);
  }
}
