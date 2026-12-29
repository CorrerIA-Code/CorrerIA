// Os preparativos de um compromisso, no servidor. O Preparar põe as tarefas numa lista do ResolvIA, cada uma com o prazo contado para trás; daí em
// diante, o app segue o compromisso: mudou de dia, os prazos mudam juntos; saiu da agenda, o Agora pergunta se as tarefas saem também. Fica em
// store.data.preparos, pela chave do compromisso («cal|uid» ou, numa série, «cal|uid|vez»), que segue com ele quando o calendário troca o uid
// (data/series.js). Os modelos e as contas: services/preparation-rules.js.
import { diaDe } from "../data/series.js";
import { parseKind, ymdOf } from "./kinds.js";
import { taskKey } from "../integrations/todos.js";
import { PRONTOS, MAX_FEITOS, MAX_MODELOS, MAX_TAREFAS, emOrdem, entreDias, igualAoPronto, limpaTarefas, modelosDe, prazoDe, somaDia } from "./preparation-rules.js";

const [CRIAR, APAGAR, MUDAR, DIA, HORA, NOTAS] = [1, 2, 4, 16, 32, 64]; // supported_features de uma lista de tarefas
const GUARDA = 30; // dias depois do compromisso em que o app ainda sabe dos preparativos
const SUMIU_MS = 10 * 60000; // fora do calendário por tanto tempo: saiu mesmo (o Google some por um instante ao abrir)
const MOSTRA_MS = 2 * 60000; // o que o app apagou ainda pode aparecer no calendário por este tempo
const coded = (code, message) => Object.assign(new Error(message), { code });
const br = (dia) => dia.split("-").reverse().join("/");
/** A frase nas observações de cada tarefa: de que compromisso ela é. */
export const frase = (e) => `Para ${e.nome}, em ${br(e.data)}.`;

export class Preparos {
  /** home: os calendários lidos; todos: as listas do Home Assistant; ligado(): a chave das Integrações. */
  constructor({ store, log, home, todos, ligado = () => false }) {
    Object.assign(this, { store, log, home, todos, ligado });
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
    const feitos = {};
    for (const [k, e] of Object.entries(this.feitos)) {
      if (e.tiradas) continue;
      const itens = this.todos.items.get(e.lista);
      feitos[k] = {
        nome: e.nome, data: e.data, modelo: e.modelo, lista: e.lista, sumiu: !!e.sumiu,
        tarefas: e.tarefas.map((t) => {
          const i = t.uid && itens ? itens.find((x) => x.uid === t.uid) : null;
          // saiu: alguém a apagou na lista (a concluída que saiu da lista continua feita)
          return { nome: i ? i.summary || t.nome : t.nome, dias: t.dias, prazo: t.prazo, uid: t.uid || "", feita: i ? i.status === "completed" : !!t.feita, saiu: !!t.uid && !!itens && !i && !t.feita };
        }),
      };
    }
    return { on: true, casa: this.store.data.preparos.modelos, feitos };
  }

  /** O que uma lista aceita: {some: não existe, dia, hora: o prazo dela, tira, muda, notas}. */
  lista(id) {
    const st = this.todos.states.get(id);
    if (!st || st.state === "unavailable") return { some: true };
    const f = Number((st.attributes || {}).supported_features) || 0;
    const doApp = this.todos.appDue(id);
    return { cria: !!(f & CRIAR), dia: doApp || !!(f & DIA), hora: !!(f & HORA), doApp, tira: !!(f & APAGAR), muda: !!(f & MUDAR), notas: !!(f & NOTAS) };
  }

  /** O compromisso de uma chave: o evento; null, não está mais no calendário; undefined, o calendário não respondeu. */
  evento(k, e) {
    const [cal, ...resto] = k.split("|");
    const vez = e.vez ? resto.pop() : "";
    const a = this.home.trocas.atual(cal, resto.join("|"), vez);
    const st = this.home.calState().get(a.cal);
    if (!this.home.leu(a.cal) || (st && st.state === "unavailable")) return undefined;
    const dele = this.home.eventosDe(a.cal).filter((x) => x.uid === a.uid);
    if (e.vez) return dele.find((x) => (x.recurrence_id || "") === a.rid) || dele.find((x) => diaDe(x.start) === e.data) || null;
    return dele.sort((x, y) => Math.abs(entreDias(e.data, diaDe(x.start))) - Math.abs(entreDias(e.data, diaDe(y.start))))[0] || null;
  }

  // ------------------------------------------------------------------ Preparar

  /**
   * raw: o compromisso, como a tela o tem. modelo: o id; nome: o de um modelo novo; tarefas: [{nome, dias, fora}]; lista: a do
   * ResolvIA; mais: soma às que já há. O modelo fica guardado como a pessoa o deixou. Devolve {chave, criadas, faltam}.
   */
  criar(raw, o) {
    const k = raw && raw.uid ? `${o.cal}|${raw.uid}${raw.recurrence_id ? `|${raw.recurrence_id}` : ""}` : "";
    if (!this.fazendo.has(k)) this.fazendo.set(k, this._criar(raw, k, o).finally(() => this.fazendo.delete(k)));
    return this.fazendo.get(k);
  }

  async _criar(raw, k, { cal, modelo = "", nome = "", tarefas, lista, mais = false }) {
    if (!this.ligado()) throw coded("preparos_off", "Ligue o Preparar festas e viagens em Mais › Configurações › Integrações › Tarefas do ResolvIA.");
    if (!raw || !raw.uid || Number.isNaN(Date.parse(raw.start))) throw coded("not_found", "Não achei na agenda. Feche e abra de novo.");
    if (parseKind(raw.description)) throw coded("invalid_format", "O Preparar é só dos compromissos.");
    const hoje = this.hoje();
    const data = diaDe(raw.start);
    if (data < hoje) throw coded("passou", "Este compromisso já passou.");
    const todas = limpaTarefas(tarefas);
    const novas = emOrdem(todas.filter((t) => !t.fora));
    if (!novas.length) throw coded("invalid_format", "Escolha pelo menos uma tarefa.");
    const ja = this.feitos[k] && !this.feitos[k].tiradas ? this.feitos[k] : null;
    if (ja && !mais) throw coded("ja_tem", "Este compromisso já tem preparativos.");
    if (ja && ja.tarefas.length + novas.length > MAX_TAREFAS) throw coded("invalid_format", `Até ${MAX_TAREFAS} tarefas por compromisso.`);
    const onde = ja ? ja.lista : String(lista || "");
    const l = this.lista(onde);
    if (l.some) throw coded("invalid_format", "Escolha a lista.");
    if (!l.cria || !(l.dia || l.hora)) throw coded("not_supported", "Essa lista não aceita tarefa com prazo. Escolha outra.");
    const id = mais ? "" : this.guardaModelo(modelo, nome, todas);
    const e = ja || { nome: String(raw.summary || "").trim().slice(0, 200) || "Compromisso", data, modelo: (modelosDe(this.store.data.preparos.modelos).find((m) => m.id === id) || {}).nome || "", lista: onde, em: new Date().toISOString(), tarefas: [], ...(raw.recurrence_id ? { vez: true } : {}) };
    const entram = novas.map(({ nome: n, dias }) => ({ nome: n, dias, prazo: prazoDe(data, dias, hoje) }));
    // a primeira diz se a lista aceita; depois dela, o que faltar entra sozinho no sync()
    this.busy = true;
    try {
      for (const [i, t] of entram.entries()) {
        try {
          await this.poe(e, t);
        } catch (err) {
          if (!i) throw err;
          this.log.warn(`Preparativos de «${e.nome}»: ${err.message}`);
          break;
        }
      }
    } finally {
      this.busy = false;
    }
    e.tarefas.push(...entram);
    delete this.feitos[k];
    this.feitos[k] = e;
    for (const velho of Object.keys(this.feitos).slice(0, -MAX_FEITOS)) delete this.feitos[velho];
    this.home.agenda.segue(cal);
    this.mudou();
    this.agenda();
    const criadas = entram.filter((t) => t.posta).length;
    this.log.info(`Preparativos de «${e.nome}»: ${criadas} tarefas em ${onde}`);
    return { chave: k, criadas, faltam: entram.length - criadas };
  }

  /** Guarda o modelo como a pessoa o deixou, e diz qual é; o pronto que voltou ao original não fica guardado. */
  guardaModelo(id, nome, tarefas) {
    const { modelos } = this.store.data.preparos;
    if (PRONTOS[id]) {
      if (igualAoPronto(id, tarefas)) delete modelos[id];
      else modelos[id] = { nome: PRONTOS[id].nome, tarefas };
      return id;
    }
    const dela = modelos[id] ? id : "";
    const n = String(nome || (dela && modelos[dela].nome) || "").replace(/\s+/g, " ").trim().slice(0, 40);
    if (!n) return "";
    if (!dela && Object.keys(modelos).filter((x) => !PRONTOS[x]).length >= MAX_MODELOS - 3) throw coded("invalid_format", `Até ${MAX_MODELOS - 3} modelos seus. Apague um antes.`);
    const qual = dela || `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    modelos[qual] = { nome: n, tarefas };
    return qual;
  }

  /** O modelo que a pessoa montou sai; o pronto volta ao original. Com m, ele volta (o Desfazer). */
  mudaModelo(id, m = null) {
    const { modelos } = this.store.data.preparos;
    const tarefas = m && limpaTarefas(m.tarefas);
    if (tarefas && tarefas.length && /^[a-z0-9]{2,20}$/.test(id)) modelos[id] = { nome: PRONTOS[id] ? PRONTOS[id].nome : String(m.nome || "").trim().slice(0, 40) || "Modelo", tarefas };
    else delete modelos[id];
    this.mudou();
  }

  /** Uma tarefa na lista. O Home Assistant não diz o uid: as de mesmo nome que já estavam lá ficam anotadas, e a nova é a outra. */
  async poe(e, t) {
    const l = this.lista(e.lista);
    t.outras = (this.todos.items.get(e.lista) || []).filter((i) => i.summary === t.nome).map((i) => i.uid).slice(0, 50);
    const { prazo } = await this.todos.add(e.lista, { summary: t.nome, date: t.prazo, time: l.dia ? "" : "09:00", description: frase(e) });
    if (prazo) await this.home.paraResolvia("resolvia_comodo", { entity_id: e.lista, tarefa: t.nome, prazo, origem: "CronologIA" });
    t.posta = true;
  }

  // ------------------------------------------------------------------ apagar e trazer de volta

  acha(k) {
    const e = this.feitos[k];
    if (!e) throw coded("not_found", "Não achei os preparativos. Feche e abra de novo.");
    return e;
  }

  /** As tarefas abertas saem da lista; as feitas ficam. evento: saem junto com o compromisso (e voltam com ele). Devolve quantas. */
  async apagar(k, { evento = false } = {}) {
    const e = this.acha(k);
    const itens = this.todos.items.get(e.lista);
    if (!itens) throw coded("ha_error", "A lista não respondeu. Tente de novo.");
    this.liga(e);
    const abertas = e.tarefas.filter((t) => t.uid && itens.some((i) => i.uid === t.uid && i.status !== "completed"));
    if (abertas.length) {
      if (!this.lista(e.lista).tira) throw coded("not_supported", "Essa lista não deixa apagar tarefas pelo CronologIA. Apague no ResolvIA.");
      await this.todos.ha.send({ type: "call_service", domain: "todo", service: "remove_item", service_data: { item: abertas.map((t) => t.uid) }, target: { entity_id: e.lista } });
      this.todos.refresh(e.lista);
    }
    for (const t of e.tarefas) if (!t.feita && (abertas.includes(t) || !t.uid)) for (const x of ["uid", "posta", "para", "outras"]) delete t[x];
    e.tiradas = evento ? "evento" : "pessoa";
    this.mudou();
    return abertas.length;
  }

  /** O Desfazer do apagar: as que saíram entram de novo, com o prazo do dia de agora. */
  async voltar(k) {
    const e = this.acha(k);
    delete e.tiradas;
    this.mudou();
    await this.sync();
  }

  /** O compromisso saiu, e a pessoa deixou as tarefas: o app não cuida mais delas. */
  deixar(k) {
    this.acha(k);
    delete this.feitos[k];
    this.mudou();
  }

  /** Apagado pelo app: não espera os 10 minutos para perguntar. */
  apagou(cal, uid, { recurrence_id = "", recurrence_range } = {}) {
    let foi = false;
    for (const [k, e] of Object.entries(this.feitos)) {
      if (k !== `${cal}|${uid}` && !k.startsWith(`${cal}|${uid}|`)) continue;
      const vez = e.vez ? k.slice(`${cal}|${uid}|`.length) : "";
      if (recurrence_id && e.vez && vez !== recurrence_id && !(recurrence_range === "THISANDFUTURE" && vez > recurrence_id)) continue;
      e.sumiu = foi = true;
      this.saiu.set(k, Date.now());
    }
    if (foi) this.mudou();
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

  async sync(agora = Date.now()) {
    if (this.busy || this.home.quieto || !this.ligado() || !this.home.ha.ready) return;
    this.busy = true;
    const era = JSON.stringify(this.feitos);
    try {
      const hoje = this.hoje();
      for (const [k, e] of Object.entries(this.feitos)) {
        if (somaDia(e.data, GUARDA) < hoje) {
          delete this.feitos[k];
          continue;
        }
        this.home.agenda.segue(k.split("|")[0]);
        this.liga(e);
        const ev = this.evento(k, e);
        if (ev === undefined) continue;
        if (!ev) {
          if (!this.fora.has(k)) this.fora.set(k, agora);
          if (agora - this.fora.get(k) >= SUMIU_MS) e.sumiu = true;
          continue;
        }
        // apagado agora mesmo pelo app, e o calendário não mostrou: não é a volta dele
        if (e.sumiu && !this.fora.has(k) && agora - (this.saiu.get(k) || 0) < MOSTRA_MS) continue;
        this.fora.delete(k);
        this.saiu.delete(k);
        delete e.sumiu;
        if (e.tiradas === "pessoa") continue;
        delete e.tiradas; // as que saíram com o compromisso voltam com ele
        await this.segue(e, ev, hoje).catch((err) => this.log.warn(`Preparativos de «${e.nome}»: ${err.message}`));
      }
    } finally {
      this.busy = false;
      if (JSON.stringify(this.feitos) !== era) this.mudou();
    }
  }

  /** O uid de cada tarefa que entrou há pouco, e quais já foram feitas. */
  liga(e) {
    const itens = this.todos.items.get(e.lista);
    if (!itens) return;
    const delas = new Set(Object.values(this.feitos).flatMap((x) => x.tarefas.map((t) => t.uid)).filter(Boolean));
    for (const t of e.tarefas) {
      if (t.posta && !t.uid) {
        const i = itens.find((x) => x.summary === t.nome && !delas.has(x.uid) && !(t.outras || []).includes(x.uid));
        if (!i) continue;
        t.uid = i.uid;
        delas.add(i.uid);
        delete t.outras;
      }
      const i = t.uid && itens.find((x) => x.uid === t.uid);
      if (i && i.status === "completed") t.feita = true;
      else if (i) delete t.feita;
    }
  }

  /** O compromisso mudou de dia ou de nome: os prazos e a frase de cada tarefa aberta. As que faltam entram. */
  async segue(e, ev, hoje) {
    const data = diaDe(ev.start);
    const nome = String(ev.summary || "").trim().slice(0, 200) || e.nome;
    const l = this.lista(e.lista);
    if (l.some) return;
    if (data !== e.data || nome !== e.nome) {
      const itens = this.todos.items.get(e.lista);
      if (!itens) return;
      const novo = { ...e, nome, data };
      for (const t of e.tarefas) {
        const i = t.uid && itens.find((x) => x.uid === t.uid && x.status !== "completed");
        if (i && t.para !== data) await this.muda(e, novo, t, i, l, hoje);
        else if (!t.uid && !t.feita) t.prazo = prazoDe(data, t.dias, hoje);
        t.para = data;
      }
      this.log.info(`Preparativos de «${nome}»: os prazos foram para ${br(data)}`);
      Object.assign(e, { nome, data });
      for (const t of e.tarefas) delete t.para;
      this.todos.refresh(e.lista);
    }
    for (const t of e.tarefas) if (!t.posta && !t.feita) await this.poe(e, Object.assign(t, { prazo: prazoDe(e.data, t.dias, hoje) }));
  }

  /** O prazo que a pessoa mudou na lista anda os mesmos dias que o compromisso andou; o que ela tirou continua sem prazo. */
  async muda(e, novo, t, i, l, hoje) {
    const app = l.doApp ? this.todos.app() : null;
    const tem = String((l.doApp ? ((app && app.prazosApp[e.lista]) || {})[taskKey(i.summary)] : i.due) || "");
    const dia = tem && (/^\d{4}-\d{2}-\d{2}$/.test(tem) ? tem : diaDe(tem));
    const conta = dia === t.prazo ? prazoDe(novo.data, t.dias, hoje) : dia ? somaDia(dia, entreDias(e.data, novo.data)) : "";
    const prazo = conta && conta < hoje ? hoje : conta;
    const data = {};
    if (prazo && prazo !== dia) {
      const hora = tem.length > 10 ? new Date(tem).toTimeString().slice(0, 5) : "";
      if (l.doApp) await this.home.paraResolvia("resolvia_comodo", { entity_id: e.lista, tarefa: i.summary, prazo: `${prazo}${hora ? `T${hora}:00` : ""}`, origem: "CronologIA" });
      else if (hora && l.hora) data.due_datetime = `${prazo} ${hora}:00`;
      else data.due_date = prazo;
    }
    if (l.notas && i.description === frase(e)) data.description = frase(novo);
    if (l.muda && Object.keys(data).length) await this.todos.ha.send({ type: "call_service", domain: "todo", service: "update_item", service_data: { item: i.uid, ...data }, target: { entity_id: e.lista } });
    if (dia === t.prazo && prazo) t.prazo = prazo;
  }
}
