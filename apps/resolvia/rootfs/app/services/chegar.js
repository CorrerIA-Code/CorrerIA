// Lembrar ao chegar num lugar: a tarefa guarda um ou mais lugares do mapa do Home Assistant (zone.*), e quem chega a um deles recebe a tarefa no
// celular, com Concluir e Mais tarde (o mesmo aviso do Lembrar alguém, shared/lembrar.js). O Home Assistant diz onde cada pessoa está: o estado do
// person.* é o nome do lugar, «home» em casa e «not_home» fora de todos. Aqui fica só o último lugar de cada uma, na memória: nada disso vai para a
// tela, o backup ou o registro.
import { appTitle } from "../shared/phones.js";

const LONGE = 15 * 60 * 1000; // o sinal do celular que some e volta não é uma chegada
const JUNTOS = 5; // com mais do que isto, um aviso só, com os nomes
const NOMES = 10;
const SEM_SINAL = new Set(["", "unknown", "unavailable"]);
const minusculo = (x) => String(x || "").trim().toLowerCase();

/** A chave de um lembrete de chegada: a da tarefa e a pessoa (cada uma recebe o seu, e o de uma não segura o da outra). */
export const chaveDaPessoa = (chave, pessoa) => `${chave}|${pessoa}`;
/** A chave da tarefa, sem a pessoa. */
export const semPessoa = (chave) => String(chave).replace(/\|person\.[a-z0-9_]+$/, "");

export class Chegar {
  /**
   * pessoas() → [{id, name, user_id, phones}]; tarefas(zona, nome) → [{chave, nome}], as que faltam nesse lugar, das listas
   * dessa pessoa ou da casa; url(): a tela que o aviso de várias abre; icone: o do aviso no Android.
   */
  constructor({ ha, lembrar, pessoas, tarefas, url = () => null, icone, log, agora = Date.now }) {
    Object.assign(this, { ha, lembrar, pessoas, tarefas, url, icone, log, agora });
    this.zonas = new Map(); // zone.x → {id, nome, estado}
    this.onde = new Map(); // person.x → zone.x, ou null fora de todos
    this.saiu = new Map(); // «person.x zone.y» → quando saiu
  }

  /** Os lugares do mapa, pelo nome, com Casa na frente: [{id, nome}]. */
  lista() {
    const casa = (z) => (z.id === "zone.home" ? 0 : 1);
    return [...this.zonas.values()].sort((a, b) => casa(a) - casa(b) || a.nome.localeCompare(b.nome, "pt-BR")).map(({ id, nome }) => ({ id, nome }));
  }

  /** O estado novo de um zone.* (null: apagado). O lugar passivo só serve às automações: ninguém «está» nele. */
  zona(id, st) {
    const a = (st && st.attributes) || {};
    if (!st || a.passive === true) return void this.zonas.delete(id);
    const nome = String(a.friendly_name || id.slice(5)).trim().slice(0, 60);
    this.zonas.set(id, { id, nome: id === "zone.home" ? "Casa" : nome, estado: id === "zone.home" ? "home" : minusculo(nome) });
  }

  /** O estado novo de um person.*; devolve o lugar aonde a pessoa acabou de chegar, ou null. */
  pessoa(id, st) {
    if (!st) {
      this.onde.delete(id);
      return null;
    }
    const estado = minusculo(st.state);
    if (SEM_SINAL.has(estado)) return null; // fica o último lugar
    const zona = ([...this.zonas.values()].find((z) => z.estado === estado) || { id: null }).id;
    const antes = this.onde.get(id);
    this.onde.set(id, zona);
    if (antes === undefined || antes === zona) return null; // a primeira vez que o app a vê: só guarda onde ela está
    const t = this.agora();
    if (antes) this.saiu.set(`${id} ${antes}`, t);
    if (!zona || t - (this.saiu.get(`${id} ${zona}`) ?? -Infinity) < LONGE) return null;
    return zona;
  }

  /** Manda a quem chegou o que falta nesse lugar; devolve quantos avisos foram. */
  async chegou(id, zona) {
    const lugar = this.zonas.get(zona);
    const quem = lugar && (await this.pessoas()).find((p) => p.id === id);
    if (!quem || !quem.phones.length) return 0;
    const falta = this.tarefas(zona, quem.name);
    if (falta.length > JUNTOS) {
      const url = this.url();
      const mais = falta.length - NOMES;
      return this.lembrar.envia(quem.phones, {
        title: appTitle("ResolvIA", `📍 ${lugar.nome}: ${falta.length} itens`),
        message: [...falta.slice(0, NOMES).map((x) => `• ${x.nome}`), ...(mais > 0 ? [`e mais ${mais}`] : [])].join("\n"),
        data: { tag: "resolvia-chegar", group: "resolvia-lembretes", channel: "Lembretes", notification_icon: this.icone, importance: "high", priority: "high", ttl: 0, ...(url ? { url, clickAction: url } : {}) },
      });
    }
    let foram = 0;
    for (const x of falta) {
      try {
        await this.lembrar.manda(chaveDaPessoa(x.chave, id), quem, { titulo: `📍 ${lugar.nome}` });
        foram++;
      } catch (err) {
        if (err.code !== "wait") this.log.warn(`Lembrar ao chegar: ${err.message}`); // wait: recebeu este há menos de 1 hora
      }
    }
    return foram;
  }

  /**
   * De quem falta o celular ou a localização dele, pelo nome: quem não receberia nada. estados: os do Home Assistant agora.
   * A localização vem do app do Home Assistant do celular (um device_tracker de GPS com um estado de verdade).
   */
  async sem(estados) {
    const por = new Map((estados || []).map((s) => [s.entity_id, s]));
    const gps = (id) => {
      const t = por.get(id);
      return !!t && !SEM_SINAL.has(minusculo(t.state)) && (t.attributes || {}).source_type === "gps";
    };
    return (await this.pessoas())
      .filter((p) => !p.phones.length || !(((por.get(p.id) || {}).attributes || {}).device_trackers || []).some(gps))
      .map((p) => p.name);
  }
}
