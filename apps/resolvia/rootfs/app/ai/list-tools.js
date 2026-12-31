// As ferramentas das listas: criar e mudar uma lista, achar uma pelo nome, ler as tarefas dela e as repetições.
import { label } from "../services/repeat-types.js";
import { toIsoDay } from "../shared/dates.js";
import { NAME } from "../shared/text-sizes.js";
import { fold, line, json, keyOf, err } from "./tool-values.js";
import { COLORS } from "./definitions.js";

export const ListTools = (Base) => class extends Base {
  async newList(a) {
    const name = line(a.nome, NAME);
    if (!name) throw err("Falta o nome da lista.");
    if (a.cor !== undefined && !COLORS.includes(a.cor)) throw err(`cor: ${COLORS.join(", ")}.`);
    const lists = await this.lists();
    const isEqual = lists.find((l) => fold(l.name) === fold(name));
    if (isEqual) throw err(`Já existe a lista ${isEqual.name}.`);
    if (!this.c.createList) throw err("Não dá para criar a lista daqui: crie no Home Assistant, em Configurações › Dispositivos e serviços › Adicionar integração › Lista de tarefas local.");
    let id;
    try {
      id = await this.c.createList(name);
    } catch {
      throw err(`O Home Assistant não criou a lista. Crie em Configurações › Dispositivos e serviços › Adicionar integração › Lista de tarefas local.`);
    }
    if (id && a.cor) this.c.store.setListPrefs(id, { color: a.cor });
    if (this.c.changed) this.c.changed();
    return `Lista criada: ${name}${a.cor ? `, ${a.cor}` : ""}.${id ? ` id: ${id}` : ""}`;
  }

  async editList(a, on) {
    const lists = await this.lists();
    const list = this.findList(lists, a.lista);
    const ch = {};
    const mud = [];
    if (a.nome !== undefined) {
      const name = line(a.nome, NAME);
      if (!name) throw err("O nome ficou vazio.");
      if (lists.some((l) => l.id !== list.id && fold(l.name) === fold(name))) throw err(`Já existe a lista ${name}.`);
      ch.name = name;
      mud.push(`nome ${name}`);
    }
    if (a.cor !== undefined) {
      if (!COLORS.includes(a.cor)) throw err(`cor: ${COLORS.join(", ")}.`);
      ch.color = a.cor;
      mud.push(`cor ${a.cor}`);
    }
    if (a.de_quem !== undefined) {
      if (!on.owners) throw err("O De quem é está desligado no ResolvIA (Mais › Configurações › Opções › Exibição).");
      const q = line(a.de_quem, NAME);
      ch.owner = !q || fold(q) === "todos" ? "" : q;
      mud.push(ch.owner ? `de ${ch.owner}` : "de todos");
    }
    if (a.ativa !== undefined) {
      if (typeof a.ativa !== "boolean") throw err("ativa: true ou false.");
      ch.hidden = !a.ativa;
      mud.push(a.ativa ? "ativa" : "desmarcada (no fim, recolhida)");
    }
    if (!mud.length) throw err(`Diga o que muda: nome, cor${on.owners ? ", de_quem" : ""} ou ativa.`);
    this.c.store.setListPrefs(list.id, ch);
    if (this.c.changed) this.c.changed();
    return `Lista ${list.name}: ${mud.join(", ")}.`;
  }

  async lists() {
    return this.c.lists();
  }

  /** A list by its id or its name (accents and case ignored; a part of the name when only one has it). Duas de mesmo nome: a pessoa diz qual. */
  findList(lists, v, what = "Lista") {
    const s = line(v, 120);
    const n = fold(s);
    const same = lists.filter((l) => l.id === s || fold(l.name) === n);
    const found = same.length ? same : n ? lists.filter((l) => fold(l.name).includes(n)) : [];
    if (found.length === 1) return found[0];
    if (same.length) throw err(`Mais de uma lista com esse nome: ${same.map((l) => `${l.name} (${l.id})`).join(", ")}. Mande o id.`);
    throw err(`${what} não encontrada: ${s || "(vazio)"}. As listas: ${lists.map((l) => `${l.name} (${l.id})`).join(", ") || "nenhuma"}.`);
  }

  /** The items of a list ([] when it does not answer: semResposta says which ones). */
  async items(list) {
    if (list.unavailable) return [];
    try {
      const items = await this.c.items(list.id);
      this.mudas.delete(list.id);
      return items;
    } catch {
      this.mudas.add(list.id);
      return [];
    }
  }

  /**
   * The names of the lists that did not answer (out in Home Assistant, or the reading failed): without them, an answer with tasks missing looked
   * complete. The hidden ones only when asked by name.
   */
  noResponse(lists, requested = false) {
    return lists.filter((l) => (requested || !l.hidden) && (l.unavailable || this.mudas.has(l.id))).map((l) => l.name);
  }

  /** The repeat rule of an item (by its uid, or by the name of a pending one not yet bound), or null. */
  ruleOf(listId, item) {
    return Object.values(this.c.store.rules).find((r) => r.entity_id === listId && (r.uid ? r.uid === item.uid : item.status !== "completed" && r.match === item.summary)) || null;
  }

  async repeticoes(on, a = {}) {
    if (!on.repeat) throw err("Repetir tarefas está desligado no ResolvIA.");
    // A mesma busca para a IA
    const q = fold(a.busca);
    const lists = await this.lists();
    const out = [];
    for (const l of lists) {
      const rules = Object.values(this.c.store.rules).filter((r) => r.entity_id === l.id);
      if (!rules.length) continue;
      const items = await this.items(l);
      for (const r of rules) {
        const item = items.find((i) => (r.uid ? i.uid === r.uid : i.status !== "completed" && i.summary === r.match));
        if (q && !fold(`${r.summary || r.match || ""} ${l.name}`).includes(q)) continue;
        const row = { lista: l.name, texto: r.summary, repete: label(r), ...(r.tipo ? {} : { dias: r.days }) };
        if (item) row.id = `${l.id}:${keyOf(item)}`;
        row.situacao = r.reopen_at ? `concluída, volta em ${toIsoDay(new Date(r.reopen_at))}${r.next_due ? ` com o prazo ${r.next_due}` : ""}` : "pendente";
        out.push(row);
      }
    }
    return json({ repeticoes: out, total: out.length });
  }
};
