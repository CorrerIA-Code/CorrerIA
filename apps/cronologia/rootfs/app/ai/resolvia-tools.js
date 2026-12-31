// As ferramentas que mexem nas listas do ResolvIA: levar e trazer tarefas e preparar um compromisso.
import { foldText } from "../services/kinds.js";
import { daysBefore, modelsOf } from "../services/preparation-rules.js";
import { error, json, row, plural, saidAs, onlyOne } from "./tool-values.js";

export const ResolviaTools = (Base) => class extends Base {
  /** As listas de tarefas do Home Assistant (as do ResolvIA): [{id, nome}]. */
  _listas() {
    const st = this.home.todos && this.home.todos.states ? [...this.home.todos.states] : [];
    return st.filter(([, s]) => s).map(([id, s]) => ({ id, nome: (s.attributes && s.attributes.friendly_name) || id }));
  }

  _lista(v, field = "lista") {
    const all = this._listas();
    const t = row(v);
    const l = onlyOne(saidAs(all, t), "uma lista");
    if (!l) throw error(`${field}: lista não encontrada: ${t || "(vazio)"}. As listas do ResolvIA: ${all.map((x) => `${x.nome} (${x.id})`).join(", ") || "nenhuma"}.`);
    return l;
  }

  _resolviaEnabled() {
    if (this.store.data.app.resolvia_on !== true) throw error("A integração com o ResolvIA está desligada no CronologIA (ligue com cronologia_mudar_opcoes, resolvia true).");
  }

  _prepsEnabled() {
    this._resolviaEnabled();
    if (this.store.data.app.preparar_on !== true) throw error("O Preparar festas e viagens está desligado no CronologIA (ligue com cronologia_mudar_opcoes, preparar_compromissos true).");
  }

  /** Os modelos e o que está andando. */
  async _preparativos() {
    this._prepsEnabled();
    const { casa: home, feitos: done } = this.home.preparos.indice();
    const missing = (e) => e.tarefas.filter((t) => !t.saiu).map((t) => ({ tarefa: t.nome, prazo: t.prazo || "sem prazo", ...(t.feita ? { feita: true } : {}) }));
    return json({
      modelos: modelsOf(home).map((m) => ({ nome: m.nome, tarefas: m.tarefas.map((t) => `${t.nome} (${daysBefore(t.dias)})`) })),
      preparados: Object.entries(done).map(([id, e]) => ({
        id, compromisso: e.nome, dia: e.data, ...(e.sumiu ? { aviso: "O compromisso saiu da agenda. Pergunte à pessoa se as tarefas saem também." } : {}), lista: this._listName(e.lista), tarefas: missing(e),
      })),
    });
  }

  _listName(id) {
    return (this.home.todos.index(Date.now(), []).lists.find((l) => l.id === id) || {}).name || id;
  }

  async _preparar_compromisso(a, ctx) {
    this._prepsEnabled();
    const { cal, raw } = await this.findEvent(a.id);
    const { casa: home, feitos: done } = this.home.preparos.indice();
    const name = foldText(row(a.modelo));
    const m = name ? modelsOf(home).find((x) => foldText(x.nome) === name || x.id === name) : null;
    if (name && !m && !a.tarefas) throw error(`Não achei o modelo ${row(a.modelo)}. Os modelos: ${modelsOf(home).map((x) => x.nome).join(", ")}.`);
    const tasks = Array.isArray(a.tarefas) && a.tarefas.length ? a.tarefas.map((t) => ({ nome: t && t.nome, dias: t && t.dias_antes })) : m && m.tarefas.filter((t) => !t.fora);
    if (!tasks) throw error("Diga o modelo ou as tarefas, cada uma com dias_antes.");
    const already = done[`${cal.id}|${raw.uid}${raw.recurrence_id ? `|${raw.recurrence_id}` : ""}`];
    const theyUse = this.home.todos.index(Date.now(), this.store.data.app.todo_hidden || []).lists.filter((l) => l.features & 1 && l.features & 48 && !l.hidden && !l.unavailable);
    if (!already && !a.lista && theyUse.length !== 1) throw error(theyUse.length ? `Diga a lista: ${theyUse.map((l) => l.name).join(", ")}.` : "Nenhuma lista do ResolvIA aceita tarefa com prazo.");
    const l = already ? null : a.lista ? this._lista(a.lista, "lista") : { id: theyUse[0].id, nome: theyUse[0].name };
    const r = await this.home.preparos.criar(raw, { cal: cal.id, modelo: "", nome: "", tarefas: tasks, lista: l && l.id, mais: !!already });
    const e = this.home.preparos.feitos[r.chave];
    if (m && !already) e.modelo = m.nome;
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} preparou ${raw.summary}`);
    const newList = e.tarefas.slice(-(r.criadas + r.faltam));
    return `Preparativos de ${raw.summary}, em ${this._listName(e.lista)}: ${newList.map((t) => `${t.nome} (${t.prazo})`).join("; ")}.${r.faltam ? ` ${r.faltam} entram daqui a pouco.` : ""} Id: ${r.chave}.`;
  }

  async _apagar_preparativos(a) {
    this._prepsEnabled();
    const id = this.home.trocas.chave(String(a.id || "").trim());
    const e = this.home.preparos.feitos[id];
    if (!e || e.tiradas) throw error("Não achei esses preparativos. Veja o id em cronologia_preparativos.");
    const n = await this.home.preparos.apagar(id);
    return `Preparativos de ${e.nome}: ${n === 1 ? "1 tarefa saiu" : `${n} tarefas saíram`} da lista.`;
  }

  async _levar_para_resolvia(a) {
    this._resolviaEnabled();
    const m = { maint_list: null, routine_list: null, ...(this.store.data.app.mirror || {}) };
    const changed = [];
    for (const [field, key, labelText] of [["manutencoes", "maint_list", "as manutenções"], ["rotinas", "routine_list", "as rotinas"]]) {
      if (a[field] === undefined) continue;
      if (["nenhuma", "nenhum", ""].includes(foldText(row(a[field])))) {
        m[key] = null;
        changed.push(`${labelText} não vão mais para o ResolvIA`);
      } else {
        const l = this._lista(a[field], field);
        m[key] = l.id;
        changed.push(`${labelText} vão para ${l.nome}`);
      }
    }
    if (!changed.length) throw error("Mande manutencoes e/ou rotinas: o nome da lista, ou nenhuma.");
    this.setApp({ mirror: { maint_list: m.maint_list || null, routine_list: m.routine_list || null } });
    return `Levar para o ResolvIA: ${changed.join("; ")}.`;
  }

  async _trazer_tarefas(a) {
    this._resolviaEnabled();
    const l = this._lista(a.lista);
    const prev = this.home.bringPreview(l.id);
    const say = () => prev.items.map((i) => `${i.summary}${i.every ? ` (a cada ${plural(i.every, "dia", "dias")})` : ""}`).join("; ");
    if (!prev.items.length) throw error(`A lista ${l.nome} não tem tarefa para trazer.`);
    const wants = Array.isArray(a.tarefas) ? a.tarefas.map((t) => foldText(row(t, 200))).filter(Boolean) : [];
    if (!wants.length) throw error(`Diga as tarefas (ou ["todas"]). Em ${l.nome}: ${say()}.`);
    // A rotina não tem anexos: com todas, a que tem um fica na lista; pelo nome, vem, e a resposta diz que ele não veio
    const withAttachment = prev.items.filter((i) => i.anexos).map((i) => i.summary);
    let stayedList = withAttachment;
    let items = prev.items.filter((i) => !i.anexos);
    if (!items.length && wants.length === 1 && wants[0] === "todas") throw error(`Nenhuma trazida: o anexo não vai junto, e todas têm um. Para trazer mesmo assim, diga os nomes: ${withAttachment.join("; ")}.`);
    if (!(wants.length === 1 && wants[0] === "todas")) {
      stayedList = [];
      items = [];
      for (const q of wants) {
        const near = prev.items.filter((x) => foldText(x.summary).includes(q));
        const i = near.find((x) => foldText(x.summary) === q) || near[0];
        if (i && foldText(i.summary) !== q) onlyOne(near.map((x) => ({ nome: x.summary })), "uma tarefa");
        if (!i) throw error(`Tarefa não encontrada em ${l.nome}: ${q}. As que dá para trazer: ${say()}.`);
        if (!items.includes(i)) items.push(i);
      }
    }
    const defaultValue = this.store.data.app.default_calendar;
    if (!row(a.calendario) && !defaultValue) throw error(`Diga o calendario onde criar as rotinas. Os que aceitam compromissos novos: ${this.calendarios().filter((c) => c.cria && !c.fora).map((c) => c.nome).join(", ") || "nenhum"}.`);
    const cal = this.calendario(row(a.calendario) || defaultValue, true);
    const remove = a.tirar_da_lista !== false && prev.canDelete;
    const r = await this.home.bring({ entity_id: l.id, calendar: cal.id, uids: items.map((i) => i.uid), remove: remove });
    return `${plural(r.created, "rotina criada", "rotinas criadas")} em ${cal.nome}, de ${l.nome}${r.removed ? " (tiradas da lista)" : " (as tarefas continuam na lista)"}: ${items.map((i) => i.summary).join("; ")}.${stayedList.length ? ` Ficaram na lista, porque o anexo não vai junto: ${stayedList.join("; ")}. Para trazer mesmo assim, diga o nome.` : ""}${items.some((i) => i.anexos) ? ` Sem o anexo: ${items.filter((i) => i.anexos).map((i) => i.summary).join("; ")}.` : ""}`;
  }
};
