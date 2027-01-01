// "Casa": the models (remédio, conta, rotina, manutenção) seen from the server. This file starts it and joins its parts, one subject per file:
// the calendars that have model events (live subscription, about 200 days back and 800 ahead) and what the Agora screen shows, the phone alerts and
// their buttons, Feito and Pular, the points and the sensors. It also takes the event cronologia_feito (from automations and NFC tags).
import { occurrenceKey, foldText, afterCopies, oncePast } from "./kinds.js";
import { Allowance } from "./allowance.js";
import { asActor } from "../helpers/actor.js";
import { FarEvents } from "../data/far-events.js";
import { Swaps } from "../data/swap-event.js";
import { CalendarNotifies } from "./calendar-notices.js";
import { TimeToLeave } from "./leave-notice.js";
import { Cleaner } from "./cleaner.js";
import { Vaccines } from "./vaccine-notices.js";
import { Documents } from "./document-notices.js";
import { Preparations } from "./preparations.js";
import { Countdowns } from "./countdown.js";
import { PackingLists } from "./travel-medicine.js";
import { HowTo } from "../integrations/how-to.js";
import { Tags } from "../integrations/touch-tags.js";
import { Devices } from "../integrations/devices.js";
import { Measurements } from "./measures.js";
import { Cars } from "./cars.js";
import { Weather } from "../integrations/weather.js";
import { medKey } from "../ai/medicine-info.js";
import { toIsoDay } from "../shared/dates.js";
import { DAY, startOfDay, msOf, hm } from "./home-values.js";
import { ingressUrl } from "./app-address.js";
import { PhoneNotices, ofApp } from "./phone-notices.js";
import { People } from "./people.js";
import { CalendarIndex } from "./calendar-index.js";
import { MarkDone } from "./mark-done.js";
import { MaintenanceDone } from "./maintenance-done.js";
import { Points } from "./points.js";
import { BringFromResolvia } from "./bring-from-resolvia.js";
import { HouseSensors } from "../integrations/house-sensors.js";
import { quietOf } from "./house-hours.js";

export class Home extends People(CalendarIndex(PhoneNotices(MarkDone(MaintenanceDone(Points(BringFromResolvia(HouseSensors(Object)))))))) {
  constructor({ ha, store, log, rest, token, calState, calReg, gerencia, odisseia, todos: allItems, onChange, pausaLonge: awayPause }) {
    super();
    this.ha = ha;
    this.store = store;
    this.log = log;
    this.rest = rest;
    this.token = token;
    this.calState = calState; // id -> HA state (features, name)
    this.calReg = calReg || (() => ({})); // Id -> {platform} (the registry), for the order of the calendars
    this.gerencia = gerencia;
    this.odisseia = odisseia || { state: null };
    this.todos = allItems;
    this.onChange = onChange;
    this.abriu = Date.now(); // 1.232.5 (yetToArrive)
    this.mesada = new Allowance({ store, log, gerencia }); // Os pontos que viram dinheiro no cofrinho do GerencIA
    this.tracked = new Map(); // cal -> {sub, events, day, poll}
    this.indexed = new Set(); // os calendários lidos que já estavam no último índice
    // A manutenção e a rotina que volta depois de feita fora dos dias que o app acompanha
    this.longe = new FarEvents({ store, log, aberta: (cal, raw) => !!store.data.abertas[occurrenceKey(cal, raw)], pausa: awayPause, ler: (cal, src, until) => this.fetchRange(cal, src.toISOString(), until.toISOString()), mudou: () => this.changed() });
    // O evento que troca de uid (data/swap-event.js); o server.js dá a leitura do Home Assistant (casa) e os anexos (mover)
    this.trocas = new Swaps({ store, log, home: this, casa: () => ({ ler: async (id) => this.eventosDe(id), pode: (id) => this.features(id), mandar: (msg) => this.ha.send(msg), espera: async () => {}, log }) });
    // O Avisar antes dos compromissos e o aviso de quando outra pessoa muda; o server.js dá o achar
    this.agenda = new CalendarNotifies({
      store, log, home: this, url: ingressUrl,
      achar: async () => Promise.reject(new Error("não achei no calendário")),
      mandar: (phone, notice) => this.ha.send({ type: "call_service", domain: "notify", service: phone, service_data: ofApp(notice) }),
    });
    // A hora de sair para um compromisso com Local; o server.js dá as rotas, os voos e o achar
    this.sair = new TimeToLeave({ store, log, home: this, url: ingressUrl, achar: this.agenda.achar, mandar: this.agenda.mandar });
    // O dia da diarista; o server.js dá os produtos de limpeza do EconomIA
    this.diarista = new Cleaner({ store, log, home: this, gerencia, agenda: this.agenda });
    this.vacinas = new Vaccines({ store, log, home: this, agenda: this.agenda });
    this.medidas = new Measurements({ ha, store, log, home: this });
    this.carros = new Cars({ ha, store, log, home: this });
    this.documentos = new Documents({ store, log, home: this, agenda: this.agenda });
    this.preparos = new Preparations({ store, log, home: this, todos: allItems }); // O server.js diz se está ligado
    this.contagem = new Countdowns({ store, log, home: this });
    this.malas = new PackingLists({ store, log, home: this, chaveDe: medKey });
    this.como = new HowTo({ store, log, home: this }); // O server.js dá o achar e as folhas do MemorIA
    // A Etiqueta de encostar das rotinas e dos remédios
    this.etiquetas = new Tags({ store, log, home: this, mandar: (phone, notice) => this.ha.send({ type: "call_service", domain: "notify", service: phone, service_data: ofApp(notice) }) });
    this.aparelhos = new Devices({ ha, store, log, home: this });
    // A chuva nos compromissos e os avisos do INMET
    this.tempo = new Weather({ store, log, home: this });
    this.escolhas = null; // o que a casa escolheu no CorrerIA (integrations/house-choices.js); o server.js dá
    this.persons = new Map(); // person.x -> {id, name, trackers}
    this.targets = new Set(); // mobile_app_x
    this.trackerDevices = null; // device_tracker.x -> {name, mobile}: from the registries (null: by the id)
    this.byHash = new Map(); // alert hash -> occurrence
    this.undo = new Map(); // cal|uid -> previous event (maintenance)
    this.voltaram = new Map(); // key -> the routine a Desfazer created again, for its Refazer
    this.index = null;
    this.lastTest = null; // {person, action, at}: a button tapped on the test alert
    this.testNames = new Map(); // phone of a test alert -> the person it was for
    this.indexJson = "";
    this.sensorsJson = "";
    this.sensorsAt = 0;
    this.timer = null;
    this.dirty = null;
    this.correria = null; // => {ultimo}: Mais › Configurações › Integrações › CorrerIA (the server sets it)
    this.noites = null; // A noite de cada pessoa (integrations/sleep.js; o server.js dá)
    this.recados = null; // O que este app e o ResolvIA mandam um ao outro (shared/app-messages.js; o server.js dá)
  }

  start() {
    this.ha.subscribe({ type: "subscribe_events", event_type: "mobile_app_notification_action" }, (ev) => this.onAction(ev && ev.data, ev && ev.context));
    this.ha.subscribe({ type: "subscribe_events", event_type: "tag_scanned" }, (ev) => this.etiquetas.lida(ev));
    // the Extrato says where these came from
    this.ha.subscribe({ type: "subscribe_events", event_type: "cronologia_feito" }, (ev) => asActor({ by: this.participant(String((ev && ev.data && ev.data.quem) || "")), via: "Automação" }, () => this.onFeito(ev && ev.data, ev && ev.context)));
    this.ha.subscribe({ type: "subscribe_events", event_type: "cronologia_pontos" }, (ev) => (this.recados ? this.recados.chegou("cronologia_pontos", ev && ev.data) : this.ofResolvia(ev && ev.data)));
    this.ha.subscribe({ type: "subscribe_events", event_type: "cronologia_demerito" }, (ev) => asActor({ via: "Automação" }, () => this.onDemerit(ev && ev.data)));
    this.ha.on("ready", () => {
      if (this.recados) this.recados.conferir(); // antes do tick, que fecha o período do placar
      this.loadPeople().catch((err) => this.log.warn(`Pessoas: ${err.message}`));
      for (const id of this.store.data.kind_cals) this.track(id);
      setTimeout(() => this.tick(), 4000);
      this.aparelhos.ler();
    });
    this.timer = setInterval(() => this.tick(), 20000);
    setInterval(() => this.discover().catch(() => {}), 6 * 3600 * 1000);
    setInterval(() => this.loadPeople().catch(() => {}), 10 * 60 * 1000);
  }

  changed() {
    clearTimeout(this.dirty);
    this.dirty = setTimeout(() => this.rebuild(), 120);
  }

  settings() {
    const a = this.store.data.app.alerts || {};
    const late = a.late == null ? 30 : a.late;
    // atraso: com quantos minutos a dose fica atrasada na tela, nos sensores e no histórico: os do Avisar de novo, até 1 hora (com o aviso só depois
    // de 6 horas, ela não fica 6 horas «na hora»); sem ele, 30
    return { meds: a.meds !== false, late, atraso: Math.min(late || 30, 60), caregivers: (a.caregivers || []).filter((n) => !/^mobile_app_/.test(n)) };
  }

  features(cal) {
    const st = this.calState().get(cal);
    return Number((st && st.attributes && st.attributes.supported_features) || 0);
  }

  tick() {
    // A new day: move the followed window. E o calendário que o Home Assistant não deixou seguir (reiniciando), quando ele aparece: sem isto, a agenda
    // dele ficava parada até a meia-noite
    const day = toIsoDay(new Date());
    for (const [id, t] of this.tracked) if (t.day !== day || (t.refused && this.ha.ready && this.calState().has(id))) this.track(id);
    // O Restaurar está pondo os eventos nos calendários: sem as marcações deles, uma dose tomada avisaria de novo
    if (this.quieto) return;
    if (this.ha.ready) this.trocas.finish(); // A troca de evento que ficou no meio acaba (data/swap-event.js)
    this.rollover().catch((err) => this.log.warn(`Placar: ${err.message}`));
    this.mesada.submit();
    this.rebuild();
    this.sendAlerts().catch((err) => this.log.warn(`Avisos: ${err.message}`));
    if (this.ha.ready) this.agenda.tick().catch((err) => this.log.warn(`Avisar antes: ${err.message}`));
    if (this.ha.ready) this.sair.tick().catch((err) => this.log.warn(`Hora de sair: ${err.message}`));
    if (this.ha.ready) this.diarista.tick().catch((err) => this.log.warn(`Dia da diarista: ${err.message}`));
    if (this.ha.ready) this.vacinas.tick().catch((err) => this.log.warn(`Vacinas: ${err.message}`));
    if (this.ha.ready) this.medidas.tick().catch((err) => this.log.warn(`Medidas do celular: ${err.message}`));
    if (this.ha.ready) this.carros.tick().catch((err) => this.log.warn(`Quilômetros do carro: ${err.message}`));
    if (this.ha.ready) this.documentos.tick().catch((err) => this.log.warn(`Documentos: ${err.message}`));
    if (this.ha.ready) this.tempo.tick().catch((err) => this.log.warn(`Tempo: ${err.message}`));
    this.scoreReminder().catch((err) => this.log.warn(`Lembrete do placar: ${err.message}`));
  }

  /** O Não avisar entre em uso: {de, ate, correria?}. */
  naoAvisar() {
    const there = this.escolhas ? this.escolhas.read().nao_avisar : null;
    const quiet = quietOf(there, this.store.data.app.nao_avisar);
    return { de: quiet.de, ate: quiet.ate, ...(quiet === there ? { correria: true } : {}) };
  }

  onAction(data, context = null) {
    if (/^CRONOLOGIA_FEITO_/.test((data && data.action) || "")) return this.aparelhos.tocou(data, context && context.user_id).catch((err) => this.log.warn(`Feito pelo celular: ${err.message}`));
    const t = /^CRONOLOGIA_TESTE_(TOMEI|ADIAR)_(mobile_app_[a-z0-9_]+)$/.exec((data && data.action) || "");
    if (t) return this.onTestAction(t[1], t[2]);
    const m = /^CRONOLOGIA_(TOMEI|ADIAR)_([a-f0-9]{10})$/.exec((data && data.action) || "");
    if (!m) return;
    const occ = this.byHash.get(m[2]);
    if (!occ) return this.log.warn(`Botão do aviso para um remédio que não achei (${m[2]})`);
    if (m[1] === "TOMEI") {
      this.log.info(`Tomei pelo celular: ${occ.summary} ${hm(msOf(occ.start))}`);
      this.check(occ.key, true, `${occ.k.who || "Celular"} (celular)`, "remedio");
    } else {
      const s = this.store.data.sent[occ.key] || (this.store.data.sent[occ.key] = { targets: [] });
      s.snooze_until = new Date(Date.now() + this.snooze() * 60000).toISOString();
      this.store.save();
      this.log.info(`Adiado ${this.snooze()} min: ${occ.summary}`);
    }
  }

  /** cronologia_feito {nome: "Filtro de água"} from an automation or an NFC tag. */
  onFeito(data) {
    const name = foldText((data && (data.nome || data.tarefa || data.remedio || data.item)) || "");
    if (!name) return;
    const who = foldText((data && data.quem) || "");
    const now = Date.now();
    // "quem" is who did it (the points go to them); with two items of the same name, theirs comes first
    const mine = (o) => (who && foldText(this.quemFaz(o.cal, o.raw, o.k)) === who ? 0 : 1);
    const occs = [...this.occurrences()];
    const backups = afterCopies(occs);
    const list = occs.filter((o) => foldText(o.raw.summary) === name && !backups.has(o.raw)).sort((a, b) => mine(a) - mine(b));
    const maint = list.find((o) => o.k.kind === "manutencao" && !o.raw.rrule);
    if (maint) {
      return this.maintDone(maint.cal, maint.raw.uid, "Automação", data.quem || "").catch((err) => this.log.warn(`cronologia_feito: ${err.message}`));
    }
    // Doses and chores: the one of today closest to now that is still open.
    const t0 = startOfDay(new Date()).getTime();
    const { checks, app, uma_vez: since } = this.store.data;
    const past = oncePast({ occurrences: occs, checks, feriados: app.feriados !== false, now, desde: since, abertas: this.store.data.abertas }); // A de uma vez que ficou para trás
    const open = list
      .filter((o) => ["remedio", "rotina", "manutencao"].includes(o.k.kind) && o.start < t0 + DAY && (o.end > t0 || (o.k.after && !o.raw.rrule) || past.has(o.raw)) && !this.marcaDe(o))
      .sort((a, b) => mine(a) - mine(b) || Math.abs(a.start - now) - Math.abs(b.start - now))[0];
    if (!open) return this.log.warn(`cronologia_feito: nada aberto hoje com o nome "${data.nome || data.tarefa || data.remedio || data.item}"`);
    Promise.resolve(this.check(open.key, true, "Automação", open.k.kind, data.quem || "")).catch((err) => this.log.warn(`cronologia_feito: ${err.message}`));
  }
}
