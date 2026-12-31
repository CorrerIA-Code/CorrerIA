// Os preparativos de um compromisso, no servidor. O Preparar põe as tarefas numa lista do ResolvIA, cada uma com o prazo contado para trás; daí em
// diante, o app segue o compromisso: mudou de dia, os prazos mudam juntos; saiu da agenda, o Agora pergunta se as tarefas saem também. Fica em
// store.data.preparos, pela chave do compromisso («cal|uid» ou, numa série, «cal|uid|vez»), que segue com ele quando o calendário troca o uid
// (data/series.js). Os modelos e as contas: services/preparation-rules.js.
import { dayOf } from "../data/series.js";
import { parseKind, ymdOf } from "./kinds.js";
import { taskKey } from "../integrations/todos.js";
import { NAME } from "../shared/text-sizes.js";
import { PRESETS, MAX_DONE, MAX_MODELS, MAX_TASKS, inOrder, betweenDays, sameAsReady, cleanTasks, modelsOf, dueDateOf, sumDay } from "./preparation-rules.js";

const [CREATE, DELETE, CHANGE, DAY, HOUR, NOTES] = [1, 2, 4, 16, 32, 64]; // supported_features de uma lista de tarefas
const STORES = 30; // dias depois do compromisso em que o app ainda sabe dos preparativos
const GONE_MS = 10 * 60000; // fora do calendário por tanto tempo: saiu mesmo (o Google some por um instante ao abrir)
const SHOW_MS = 2 * 60000; // o que o app apagou ainda pode aparecer no calendário por este tempo
const coded = (code, message) => Object.assign(new Error(message), { code });
const br = (day) => day.split("-").reverse().join("/");
/** A frase nas observações de cada tarefa: de que compromisso ela é. */
export const sentence = (e) => `Para ${e.nome}, em ${br(e.data)}.`;

export class Preparations {
  /** home: os calendários lidos; todos: as listas do Home Assistant; ligado(): a chave das Integrações. */
  constructor({ store, log, home, todos: allItems, ligado: isEnabled = () => false }) {
    Object.assign(this, { store, log, home, todos: allItems, ligado: isEnabled });
    this.fora = new Map(); // chave -> desde quando o compromisso não aparece no calendário
    this.saiu = new Map(); // chave -> quando o app o apagou (o calendário leva um instante para mostrar)
    this.fazendo = new Map(); // chave -> o Preparar que está andando (o mesmo pedido de novo espera por ele)
    this.busy = false;
    this.relogio = null;
  }

  get feitos() {
    return this.store.data.preparos.feitos;
  }

  hoje() {
    return ymdOf(new Date());
  }

  mudou() {
    this.store.save();
    this.home.changed();
  }

  /** Para a tela: {on, casa: os modelos mudados e os da casa, feitos: {chave: {…, tarefas: [{…, saiu}]}}}. */
  indice() {
    if (!this.ligado()) return { on: false };
    const done = {};
    for (const [k, e] of Object.entries(this.feitos)) {
      if (e.tiradas) continue;
      const items = this.todos.items.get(e.lista);
      done[k] = {
        nome: e.nome, data: e.data, modelo: e.modelo, lista: e.lista, sumiu: !!e.sumiu,
        tarefas: e.tarefas.map((t) => {
          const i = t.uid && items ? items.find((x) => x.uid === t.uid) : null;
          // saiu: alguém a apagou na lista (a concluída que saiu da lista continua feita)
          return { nome: i ? i.summary || t.nome : t.nome, dias: t.dias, prazo: t.prazo, uid: t.uid || "", feita: i ? i.status === "completed" : !!t.feita, saiu: !!t.uid && !!items && !i && !t.feita };
        }),
      };
    }
    return { on: true, casa: this.store.data.preparos.modelos, feitos: done };
  }

  /** O que uma lista aceita: {some: não existe, dia, hora: o prazo dela, tira, muda, notas}. */
  lista(id) {
    const st = this.todos.states.get(id);
    if (!st || st.state === "unavailable") return { some: true };
    const f = Number((st.attributes || {}).supported_features) || 0;
    const doApp = this.todos.appDue(id);
    return { cria: !!(f & CREATE), dia: doApp || !!(f & DAY), hora: !!(f & HOUR), doApp, tira: !!(f & DELETE), muda: !!(f & CHANGE), notas: !!(f & NOTES) };
  }

  /** O compromisso de uma chave: o evento; null, não está mais no calendário; undefined, o calendário não respondeu. */
  evento(k, e) {
    const [cal, ...rest] = k.split("|");
    const occasion = e.vez ? rest.pop() : "";
    const a = this.home.trocas.atual(cal, rest.join("|"), occasion);
    const st = this.home.calState().get(a.cal);
    if (!this.home.leu(a.cal) || (st && st.state === "unavailable")) return undefined;
    const dele = this.home.eventosDe(a.cal).filter((x) => x.uid === a.uid);
    if (e.vez) return dele.find((x) => (x.recurrence_id || "") === a.rid) || dele.find((x) => dayOf(x.start) === e.data) || null;
    return dele.sort((x, y) => Math.abs(betweenDays(e.data, dayOf(x.start))) - Math.abs(betweenDays(e.data, dayOf(y.start))))[0] || null;
  }

  // ------------------------------------------------------------------ Preparar

  /**
   * raw: o compromisso, como a tela o tem. modelo: o id; nome: o de um modelo novo; tarefas: [{nome, dias, fora}]; lista: a do
   * ResolvIA; mais: soma às que já há. O modelo fica guardado como a pessoa o deixou. Devolve {chave, criadas, faltam}.
   */
  criar(raw, o) {
    const k = raw && raw.uid ? `${o.cal}|${raw.uid}${raw.recurrence_id ? `|${raw.recurrence_id}` : ""}` : "";
    if (!this.fazendo.has(k)) this.fazendo.set(k, this._create(raw, k, o).finally(() => this.fazendo.delete(k)));
    return this.fazendo.get(k);
  }

  async _create(raw, k, { cal, modelo: model = "", nome: name = "", tarefas: tasks, lista: itemList, mais: more = false }) {
    if (!this.ligado()) throw coded("preparos_off", "Ligue o Preparar festas e viagens em Mais › Configurações › Integrações › Tarefas do ResolvIA.");
    if (!raw || !raw.uid || Number.isNaN(Date.parse(raw.start))) throw coded("not_found", "Não achei na agenda. Feche e abra de novo.");
    if (parseKind(raw.description)) throw coded("invalid_format", "O Preparar é só dos compromissos.");
    const today = this.hoje();
    const data = dayOf(raw.start);
    if (data < today) throw coded("passou", "Este compromisso já passou.");
    const everyOne = cleanTasks(tasks);
    const newList = inOrder(everyOne.filter((t) => !t.fora));
    if (!newList.length) throw coded("invalid_format", "Escolha pelo menos uma tarefa.");
    const already = this.feitos[k] && !this.feitos[k].tiradas ? this.feitos[k] : null;
    if (already && !more) throw coded("ja_tem", "Este compromisso já tem preparativos.");
    if (already && already.tarefas.length + newList.length > MAX_TASKS) throw coded("invalid_format", `Até ${MAX_TASKS} tarefas por compromisso.`);
    const where = already ? already.lista : String(itemList || "");
    const l = this.lista(where);
    if (l.some) throw coded("invalid_format", "Escolha a lista.");
    if (!l.cria || !(l.dia || l.hora)) throw coded("not_supported", "Essa lista não aceita tarefa com prazo. Escolha outra.");
    const id = more ? "" : this.storeModel(model, name, everyOne);
    const e = already || { nome: String(raw.summary || "").trim().slice(0, 200) || "Compromisso", data, modelo: (modelsOf(this.store.data.preparos.modelos).find((m) => m.id === id) || {}).nome || "", lista: where, em: new Date().toISOString(), tarefas: [], ...(raw.recurrence_id ? { vez: true } : {}) };
    const enterAll = newList.map(({ nome: n, dias: days }) => ({ nome: n, dias: days, prazo: dueDateOf(data, days, today) }));
    // a primeira diz se a lista aceita; depois dela, o que faltar entra sozinho no sync()
    this.busy = true;
    try {
      for (const [i, t] of enterAll.entries()) {
        try {
          await this.put(e, t);
        } catch (err) {
          if (!i) throw err;
          this.log.warn(`Preparativos de «${e.nome}»: ${err.message}`);
          break;
        }
      }
    } finally {
      this.busy = false;
    }
    e.tarefas.push(...enterAll);
    delete this.feitos[k];
    this.feitos[k] = e;
    for (const stale of Object.keys(this.feitos).slice(0, -MAX_DONE)) delete this.feitos[stale];
    this.home.agenda.segue(cal);
    this.mudou();
    this.agenda();
    const created = enterAll.filter((t) => t.posta).length;
    this.log.info(`Preparativos de «${e.nome}»: ${created} tarefas em ${where}`);
    return { chave: k, criadas: created, faltam: enterAll.length - created };
  }

  /** Guarda o modelo como a pessoa o deixou, e diz qual é; o pronto que voltou ao original não fica guardado. */
  storeModel(id, name, tasks) {
    const { modelos: modelList } = this.store.data.preparos;
    if (PRESETS[id]) {
      if (sameAsReady(id, tasks)) delete modelList[id];
      else modelList[id] = { nome: PRESETS[id].nome, tarefas: tasks };
      return id;
    }
    const its = modelList[id] ? id : "";
    const n = String(name || (its && modelList[its].nome) || "").replace(/\s+/g, " ").trim().slice(0, NAME);
    if (!n) return "";
    if (!its && Object.keys(modelList).filter((x) => !PRESETS[x]).length >= MAX_MODELS - 3) throw coded("invalid_format", `Até ${MAX_MODELS - 3} modelos seus. Apague um antes.`);
    const which = its || `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    modelList[which] = { nome: n, tarefas: tasks };
    return which;
  }

  /** O modelo que a pessoa montou sai; o pronto volta ao original. Com m, ele volta (o Desfazer). */
  changeModel(id, m = null) {
    const { modelos: modelList } = this.store.data.preparos;
    const tasks = m && cleanTasks(m.tarefas);
    if (tasks && tasks.length && /^[a-z0-9]{2,20}$/.test(id)) modelList[id] = { nome: PRESETS[id] ? PRESETS[id].nome : String(m.nome || "").trim().slice(0, NAME) || "Modelo", tarefas: tasks };
    else delete modelList[id];
    this.mudou();
  }

  /** Uma tarefa na lista. O Home Assistant não diz o uid: as de mesmo nome que já estavam lá ficam anotadas, e a nova é a outra. */
  async put(e, t) {
    const l = this.lista(e.lista);
    t.outras = (this.todos.items.get(e.lista) || []).filter((i) => i.summary === t.nome).map((i) => i.uid).slice(0, 50);
    const { prazo: dueDate } = await this.todos.add(e.lista, { summary: t.nome, date: t.prazo, time: l.dia ? "" : "09:00", description: sentence(e) });
    if (dueDate) await this.home.paraResolvia("resolvia_comodo", { entity_id: e.lista, tarefa: t.nome, prazo: dueDate, origem: "CronologIA" });
    t.posta = true;
  }

  // ------------------------------------------------------------------ apagar e trazer de volta

  acha(k) {
    const e = this.feitos[k];
    if (!e) throw coded("not_found", "Não achei os preparativos. Feche e abra de novo.");
    return e;
  }

  /** As tarefas abertas saem da lista; as feitas ficam. evento: saem junto com o compromisso (e voltam com ele). Devolve quantas. */
  async apagar(k, { evento: event = false } = {}) {
    const e = this.acha(k);
    const items = this.todos.items.get(e.lista);
    if (!items) throw coded("ha_error", "A lista não respondeu. Tente de novo.");
    this.liga(e);
    const openOnes = e.tarefas.filter((t) => t.uid && items.some((i) => i.uid === t.uid && i.status !== "completed"));
    if (openOnes.length) {
      if (!this.lista(e.lista).tira) throw coded("not_supported", "Essa lista não deixa apagar tarefas pelo CronologIA. Apague no ResolvIA.");
      await this.todos.ha.send({ type: "call_service", domain: "todo", service: "remove_item", service_data: { item: openOnes.map((t) => t.uid) }, target: { entity_id: e.lista } });
      this.todos.refresh(e.lista);
    }
    for (const t of e.tarefas) if (!t.feita && (openOnes.includes(t) || !t.uid)) for (const x of ["uid", "posta", "para", "outras"]) delete t[x];
    e.tiradas = event ? "evento" : "pessoa";
    this.mudou();
    return openOnes.length;
  }

  /** O Desfazer do apagar: as que saíram entram de novo, com o prazo do dia de agora. */
  async goBack(k) {
    const e = this.acha(k);
    delete e.tiradas;
    this.mudou();
    await this.sync();
  }

  /** O compromisso saiu, e a pessoa deixou as tarefas: o app não cuida mais delas. */
  leaveBe(k) {
    this.acha(k);
    delete this.feitos[k];
    this.mudou();
  }

  /** Apagado pelo app: não espera os 10 minutos para perguntar. */
  apagou(cal, uid, { recurrence_id: recurrenceId = "", recurrence_range: recurrenceRange } = {}) {
    let wasDone = false;
    for (const [k, e] of Object.entries(this.feitos)) {
      if (k !== `${cal}|${uid}` && !k.startsWith(`${cal}|${uid}|`)) continue;
      const occasion = e.vez ? k.slice(`${cal}|${uid}|`.length) : "";
      if (recurrenceId && e.vez && occasion !== recurrenceId && !(recurrenceRange === "THISANDFUTURE" && occasion > recurrenceId)) continue;
      e.sumiu = wasDone = true;
      this.saiu.set(k, Date.now());
    }
    if (wasDone) this.mudou();
  }

  // ------------------------------------------------------------------ seguir o compromisso

  /** Daqui a pouco, uma vez só: as listas e os calendários avisam várias vezes seguidas. */
  agenda(ms = 1500) {
    if (this.relogio || !Object.keys(this.feitos).length) return;
    this.relogio = setTimeout(() => {
      this.relogio = null;
      this.sync().catch((err) => this.log.warn(`Preparativos: ${err.message}`));
    }, ms);
    if (this.relogio.unref) this.relogio.unref();
  }

  async sync(now = Date.now()) {
    if (this.busy || this.home.quieto || !this.ligado() || !this.home.ha.ready) return;
    this.busy = true;
    const was = JSON.stringify(this.feitos);
    try {
      const today = this.hoje();
      for (const [k, e] of Object.entries(this.feitos)) {
        if (sumDay(e.data, STORES) < today) {
          delete this.feitos[k];
          continue;
        }
        this.home.agenda.segue(k.split("|")[0]);
        this.liga(e);
        const ev = this.evento(k, e);
        if (ev === undefined) continue;
        if (!ev) {
          if (!this.fora.has(k)) this.fora.set(k, now);
          if (now - this.fora.get(k) >= GONE_MS) e.sumiu = true;
          continue;
        }
        // apagado agora mesmo pelo app, e o calendário não mostrou: não é a volta dele
        if (e.sumiu && !this.fora.has(k) && now - (this.saiu.get(k) || 0) < SHOW_MS) continue;
        this.fora.delete(k);
        this.saiu.delete(k);
        delete e.sumiu;
        if (e.tiradas === "pessoa") continue;
        delete e.tiradas; // as que saíram com o compromisso voltam com ele
        await this.segue(e, ev, today).catch((err) => this.log.warn(`Preparativos de «${e.nome}»: ${err.message}`));
      }
    } finally {
      this.busy = false;
      if (JSON.stringify(this.feitos) !== was) this.mudou();
    }
  }

  /** O uid de cada tarefa que entrou há pouco, e quais já foram feitas. */
  liga(e) {
    const items = this.todos.items.get(e.lista);
    if (!items) return;
    const theirOnes = new Set(Object.values(this.feitos).flatMap((x) => x.tarefas.map((t) => t.uid)).filter(Boolean));
    for (const t of e.tarefas) {
      if (t.posta && !t.uid) {
        const i = items.find((x) => x.summary === t.nome && !theirOnes.has(x.uid) && !(t.outras || []).includes(x.uid));
        if (!i) continue;
        t.uid = i.uid;
        theirOnes.add(i.uid);
        delete t.outras;
      }
      const i = t.uid && items.find((x) => x.uid === t.uid);
      if (i && i.status === "completed") t.feita = true;
      else if (i) delete t.feita;
    }
  }

  /** O compromisso mudou de dia ou de nome: os prazos e a frase de cada tarefa aberta. As que faltam entram. */
  async segue(e, ev, today) {
    const data = dayOf(ev.start);
    const name = String(ev.summary || "").trim().slice(0, 200) || e.nome;
    const l = this.lista(e.lista);
    if (l.some) return;
    if (data !== e.data || name !== e.nome) {
      const items = this.todos.items.get(e.lista);
      if (!items) return;
      const newItem = { ...e, nome: name, data };
      for (const t of e.tarefas) {
        const i = t.uid && items.find((x) => x.uid === t.uid && x.status !== "completed");
        if (i && t.para !== data) await this.muda(e, newItem, t, i, l, today);
        else if (!t.uid && !t.feita) t.prazo = dueDateOf(data, t.dias, today);
        t.para = data;
      }
      this.log.info(`Preparativos de «${name}»: os prazos foram para ${br(data)}`);
      Object.assign(e, { nome: name, data });
      for (const t of e.tarefas) delete t.para;
      this.todos.refresh(e.lista);
    }
    for (const t of e.tarefas) if (!t.posta && !t.feita) await this.put(e, Object.assign(t, { prazo: dueDateOf(e.data, t.dias, today) }));
  }

  /** O prazo que a pessoa mudou na lista anda os mesmos dias que o compromisso andou; o que ela tirou continua sem prazo. */
  async muda(e, newItem, t, i, l, today) {
    const app = l.doApp ? this.todos.app() : null;
    const has = String((l.doApp ? ((app && app.prazosApp[e.lista]) || {})[taskKey(i.summary)] : i.due) || "");
    const day = has && (/^\d{4}-\d{2}-\d{2}$/.test(has) ? has : dayOf(has));
    const account = day === t.prazo ? dueDateOf(newItem.data, t.dias, today) : day ? sumDay(day, betweenDays(e.data, newItem.data)) : "";
    const dueDate = account && account < today ? today : account;
    const data = {};
    if (dueDate && dueDate !== day) {
      const time = has.length > 10 ? new Date(has).toTimeString().slice(0, 5) : "";
      if (l.doApp) await this.home.paraResolvia("resolvia_comodo", { entity_id: e.lista, tarefa: i.summary, prazo: `${dueDate}${time ? `T${time}:00` : ""}`, origem: "CronologIA" });
      else if (time && l.hora) data.due_datetime = `${dueDate} ${time}:00`;
      else data.due_date = dueDate;
    }
    if (l.notas && i.description === sentence(e)) data.description = sentence(newItem);
    if (l.muda && Object.keys(data).length) await this.todos.ha.send({ type: "call_service", domain: "todo", service: "update_item", service_data: { item: i.uid, ...data }, target: { entity_id: e.lista } });
    if (day === t.prazo && dueDate) t.prazo = dueDate;
  }
}
