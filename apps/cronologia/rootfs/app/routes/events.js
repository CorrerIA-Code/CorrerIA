// Os calendários, os eventos e o que acompanha um compromisso.
import { parseKind, isPossible } from "../services/kinds.js";
import { CLOSED_SHEET } from "../services/per-person.js";
import { store, memoriaOn, ha, memoria, sheets } from "../services/context.js";
import { home } from "../services/wiring.js";
import { isCal, fetchEvents, checkRange, createEvent, changeEvent } from "../services/calendars.js";
import { applyApp, pushPrefs } from "../services/options.js";

/** O que acompanha um compromisso: os preparativos, a contagem, a mala, a folha e a hora de sair. */
export const eventRoutes = {
  // Os preparativos de um compromisso: as tarefas dele no ResolvIA, com o prazo contado para trás (services/preparations.js)
  async "cronologia/preparos/criar"(id, type, msg) {
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string" || !msg.uid) return this.error(id, "invalid_format", "Compromisso inválido");
    const rid = typeof msg.recurrence_id === "string" ? msg.recurrence_id : "";
    const where = home.trocas.atual(msg.entity_id, msg.uid, rid);
    const ofIt = msg.antes && typeof msg.antes === "object" ? msg.antes : {};
    const raw = home.insteadOf(msg.entity_id, msg.uid, rid) || { uid: where.uid, ...(rid ? { recurrence_id: rid } : {}), summary: String(ofIt.summary || ""), start: String(ofIt.start || ""), description: String(ofIt.description || "") };
    return this.result(id, await home.preparos.criar(raw, { cal: where.cal, modelo: String(msg.modelo || ""), nome: String(msg.nome || ""), tarefas: msg.tarefas, lista: msg.lista, mais: msg.mais === true }));
  },

  async "cronologia/preparos/apagar"(id, type, msg) {
    return this.result(id, { sairam: await home.preparos.apagar(String(msg.chave || ""), { evento: msg.evento === true }) });
  },

  async "cronologia/preparos/voltar"(id, type, msg) {
    return this.result(id, await home.preparos.goBack(String(msg.chave || "")));
  },

  "cronologia/preparos/deixar"(id, type, msg) {
    return this.result(id, home.preparos.leaveBe(String(msg.chave || "")));
  },

  "cronologia/preparos/modelo"(id, type, msg) {
    return this.result(id, home.preparos.changeModel(String(msg.modelo || ""), msg.valor && typeof msg.valor === "object" ? msg.valor : null));
  },

  // Os dias que faltam para um compromisso (services/countdown.js)
  "cronologia/contagem/por"(id, type, msg) {
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string" || !msg.uid) return this.error(id, "invalid_format", "Compromisso inválido");
    const rid = typeof msg.recurrence_id === "string" ? msg.recurrence_id : "";
    const where = home.trocas.atual(msg.entity_id, msg.uid, rid);
    const ofIt = msg.antes && typeof msg.antes === "object" ? msg.antes : {};
    const raw = home.insteadOf(msg.entity_id, msg.uid, rid) || { uid: where.uid, ...(rid ? { recurrence_id: rid } : {}), summary: String(ofIt.summary || ""), start: String(ofIt.start || ""), description: String(ofIt.description || "") };
    return this.result(id, { chave: home.contagem.put(raw, { cal: where.cal, fig: String(msg.figura || "") }) });
  },

  "cronologia/contagem/tirar"(id, type, msg) {
    home.contagem.tira(String(msg.chave || ""));
    return this.result(id, {});
  },

  // Os remédios da viagem (services/travel-medicine.js), de um compromisso ou dos Dias fora: a conta, e o que a pessoa muda na janela
  ...Object.fromEntries(
    ["cronologia/mala/ver", "cronologia/mala/guarda"].map((kind) => [
      kind,
      function (id, type, msg) {
        let v = home.malas.fora();
        if (msg.fora !== true) {
          if (!isCal(msg.entity_id) || typeof msg.uid !== "string" || !msg.uid) return this.error(id, "invalid_format", "Compromisso inválido");
          const rid = typeof msg.recurrence_id === "string" ? msg.recurrence_id : "";
          const where = home.trocas.atual(msg.entity_id, msg.uid, rid);
          const ofIt = msg.antes && typeof msg.antes === "object" ? msg.antes : {};
          const raw = home.insteadOf(msg.entity_id, msg.uid, rid) || { uid: where.uid, ...(rid ? { recurrence_id: rid } : {}), ...Object.fromEntries(["summary", "start", "end", "description"].map((k) => [k, String(ofIt[k] || "")])) };
          v = home.malas.ofEvent(where.cal, raw);
        }
        if (type === "cronologia/mala/ver") return this.result(id, home.malas.ver(v));
        const { quem: who, reserva: reserve, item, total } = msg;
        return this.result(id, { mala: home.malas.guarda(v, { quem: Array.isArray(who) ? who : undefined, reserva: reserve, item: typeof item === "string" ? item : "", total: typeof total === "number" ? total : null }) });
      },
    ]),
  ),

  // O Como se faz: {tem, abre} do MemorIA e, com lista, as folhas para escolher (ou o erro); e a de um item que já existe, quando só ela mudou na
  // janela: a agenda fica como está (null tira)
  async "cronologia/folhas/get"(id, type, msg) {
    const out = { ...sheets.estado(), erro: "" };
    if (!this.abre("memoria")) return this.result(id, { ...out, abre: null, fechado: true });
    if (msg.lista === true) {
      try {
        out.folhas = await sheets.lista();
      } catch (err) {
        out.erro = err.message;
      }
    }
    return this.result(id, out);
  },

  "cronologia/folhas/guarda"(id, type, msg) {
    const raw = isCal(msg.entity_id) && typeof msg.uid === "string" && home.findRaw(msg.entity_id, msg.uid);
    if (!raw || !isPossible((parseKind(raw.description) || {}).kind)) return this.error(id, "not_found", "Não achei na agenda. Feche e abra de novo.");
    home.como.guarda(home.trocas.atual(msg.entity_id, msg.uid).cal, raw.uid, msg.folha);
    return this.result(id, {});
  },

  // Agora › MemorIA: the sheet of now (and the next times), of the person of this screen, at the clock of their
  // phone (hora, dia: like the Agora of the MemorIA, also in another time zone); Configurações: fresh
  async "cronologia/memoria/agora"(id, type, msg) {
    if (memoriaOn() && !this.abre("memoria")) return this.result(id, CLOSED_SHEET);
    // casa (the Tela cheia, the screen of the house): every block, like the Tela cheia of the MemorIA (no user, no person)
    const house = msg.casa === true;
    const user = !house && this.user.id && /^[A-Za-z0-9_-]{1,80}$/.test(this.user.id) ? this.user.id : "";
    const time = typeof msg.hora === "string" ? msg.hora : "";
    const day = typeof msg.dia === "string" ? msg.dia : "";
    // The Tela cheia steps through the next sheets: 8 times ahead
    return this.result(id, await memoria.agora({ usuario: user, pessoa: house ? "" : home.personOfUser(this.user.id, this.user.name) || "", hora: time, dia: day, proximos: house ? 8 : 0 }, { fresh: !!msg.fresh }));
  },

  // O lugar que o TomTom ou o Google acha para o Local, para a pessoa conferir
  async "cronologia/sair/lugar"(id, type, msg) {
    const { lugar: place, endereco: address, credito: credit } = await home.sair.rotas.viagem(msg.local, { soLugar: true });
    return this.result(id, { lugar: place, endereco: address, ...(credit ? { credito: credit } : {}) });
  },

  // As cidades da região escolhida, para os alertas da Defesa Civil
  async "cronologia/tempo/cidades"(id, type, msg) {
    return this.result(id, await home.tempo.cities(String(msg.regiao || "")));
  },

  // O uid de agora de um evento que a janela aberta ainda chama pelo de antes
  async "cronologia/event/atual"(id, type, msg) {
    if (!isCal(msg.entity_id) || typeof msg.uid !== "string") return this.error(id, "invalid_format", "Item inválido");
    const { cal, uid, rid } = await home.trocas.onde({ cal: msg.entity_id, uid: msg.uid, rid: typeof msg.recurrence_id === "string" ? msg.recurrence_id : "" });
    return this.result(id, { entity_id: cal, uid, recurrence_id: rid || null });
  },
};

/** Os calendários e os eventos. */
export const calendarRoutes = {
  "cronologia/prefs/set_calendar"(id, type, msg) {
    const prefs = store.setCalendar(msg.entity_id, msg.prefs);
    this.result(id, prefs);
    // The color of a calendar is the one of its person (without a color chosen in Mais › Família)
    home.changed();
    return pushPrefs();
  },

  "cronologia/prefs/set_app"(id, type, msg) {
    return this.result(id, applyApp(msg.prefs));
  },

  async "calendar/event/subscribe"(id, type, msg) {
    if (!isCal(msg.entity_id)) return this.error(id, "invalid_format", "Não é um calendário");
    checkRange(msg.start, msg.end);
    const sub = ha.subscribe(
      { type, entity_id: msg.entity_id, start: msg.start, end: msg.end },
      (ev) => this.event(id, ev),
      () => this.subs.delete(id),
    );
    this.subs.set(id, sub);
    await sub.ready;
    return this.result(id);
  },

  async "cronologia/events/list"(id, type, msg) {
    if (!isCal(msg.entity_id)) return this.error(id, "invalid_format", "Não é um calendário");
    checkRange(msg.start, msg.end);
    return this.result(id, { events: await fetchEvents(msg.entity_id, msg.start, msg.end) });
  },

  async "calendar/event/create"(id, type, msg) {
    return this.result(id, await createEvent(msg.entity_id, msg.event, msg));
  },

  ...Object.fromEntries(
    ["calendar/event/update", "calendar/event/delete"].map((kind) => [
      kind,
      async function (id, type, msg) {
        return this.result(id, await changeEvent(type, msg.entity_id, msg.uid, msg.event, msg));
      },
    ]),
  ),
};
