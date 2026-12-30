// A casa inventada para os testes das trocas de evento: o Home, o Store no disco, os anexos e os calendários do modelo
// (frontend/preview/fake-calendars.js), com um Home Assistant que cai, demora ou recusa no ponto que o teste pedir. google: o calendário só cria e
// apaga; sem ele, também muda.
import path from "node:path";
import { makeLog, tmpDir, ymd } from "./helpers.mjs";
import { createCalendars } from "../frontend/preview/fake-calendars.js";
import { Home } from "../rootfs/app/services/home.js";
import { Store } from "../rootfs/app/data/store.js";
import { Files } from "../rootfs/app/data/attached-files.js";
import { occurrenceKey } from "../rootfs/app/services/kinds.js";

const DAY = 86400000;
const failure = (code) => Object.assign(new Error(`o Home Assistant: ${code}`), { code });

export function liveHome({ google = true, cals = ["calendar.casa", "calendar.remedios"], app = {}, dir = tmpDir("cronologia-viva-") } = {}) {
  const model = createCalendars();
  for (const id of model.ids()) model.calendars[id].events = [];
  for (const id of cals) model.calendars[id].features = google ? 3 : 7;
  const home = {
    modelo: model,
    dir,
    cals,
    mandadas: [],
    quieto: false, // o calendário não mostra o que mudou (o Google que ainda não sincronizou)
    /** falhar: (msg, n) → undefined | "recusa" (não faz, e diz) | "cai" (não faz, e cai) | "cai_depois" (faz, e cai) | "demora" (faz, sem resposta). */
    falhar: () => {},
    ligado: true,
  };
  const does = ({ type, entity_id, uid, event, recurrence_id: recurrenceId, recurrence_range: recurrenceRange }) => {
    const ev = event && { ...event, start: event.dtstart, end: event.dtend };
    if (type.endsWith("create")) model.create(entity_id, ev);
    else if (type.endsWith("delete")) model.remove(entity_id, { uid, recurrence_id: recurrenceId, recurrence_range: recurrenceRange });
    else model.update(entity_id, { uid, event: ev, recurrence_id: recurrenceId, recurrence_range: recurrenceRange });
  };
  home.ha = {
    ready: true,
    subscribe: () => ({ unsubscribe() {} }),
    on() {},
    async send(msg) {
      if (!home.ligado) throw failure("disconnected");
      if (!msg.type.startsWith("calendar/event/")) return null;
      home.mandadas.push(msg);
      const how = home.falhar(msg, home.mandadas.length);
      if (how === "recusa") throw failure("failed");
      if (how === "cai") throw (home.cai(), failure("disconnected"));
      does(msg);
      if (how === "cai_depois") throw (home.cai(), failure("disconnected"));
      if (how === "demora") throw failure("timeout");
      return null;
    },
  };
  home.cai = () => (home.ligado = home.ha.ready = false);
  const today = () => new Date().setHours(0, 0, 0, 0);
  const dialog = () => [today() - 365 * DAY, today() + 400 * DAY];
  const read = async (id, src, until) => {
    if (!home.ligado) throw failure("ha_error");
    return model.occurrences(id, src, until);
  };
  const syncs = () => cals.forEach((id) => (home.home.tracked.get(id).events = model.occurrences(id, ...dialog())));
  /** O app abre (de novo): o que está no disco, e os calendários de agora. */
  home.abre = () => {
    if (home.store) home.store.flush({ version: false });
    home.log = makeLog();
    home.store = new Store(dir, home.log);
    home.store.setApp({ score: { enabled: true, participants: ["Ana", "Beto"], period: "semana" }, ...app });
    home.arquivos = new Files({ dir: path.join(dir, "anexos"), log: home.log });
    const states = () => new Map(model.ids().map((id) => [id, { state: "off", attributes: { supported_features: model.calendars[id].features } }]));
    home.home = new Home({ ha: home.ha, store: home.store, log: home.log, rest: "", token: "", calState: states, gerencia: { state: { ligado: false } }, onChange() {} });
    for (const id of cals) home.home.tracked.set(id, { sub: null, poll: null, events: [], day: "", lido: true });
    home.home.refreshCalendar = () => home.ligado && !home.quieto && syncs();
    home.home.changed = () => {};
    home.home.longe.ensures = async () => true;
    Object.assign(home.home.trocas, {
      casa: () => ({
        ler: (id) => (home.quieto ? Promise.resolve(home.home.tracked.get(id).events) : read(id, ...dialog())),
        perto: async (id, days, series) => {
          if (home.quieto) return home.home.tracked.get(id).events;
          const dialogs = [...days.map((d) => +new Date(`${d}T00:00:00`)).map((t) => [t - DAY, t + 2 * DAY]), ...(series ? [dialog()] : [])];
          const readItems = await Promise.all(dialogs.map(([src, until]) => read(id, src, until)));
          return [...new Map(readItems.flat().map((e) => [occurrenceKey(id, e), e])).values()];
        },
        pode: (id) => model.calendars[id].features,
        mandar: (msg) => home.ha.send(msg),
        espera: async () => {},
        ate: ymd(new Date(today() + 399.5 * DAY)),
        log: home.log,
      }),
      anexos: home.arquivos,
      espera: 0,
    });
    home.home.trocas.onTime = (request) => request;
    if (home.ligado) syncs();
  };
  /** O Home Assistant volta: o app relê e acaba o que ficou no meio. */
  home.volta = async () => {
    home.ligado = home.ha.ready = true;
    syncs();
    await home.home.trocas.finish(true);
    syncs();
  };
  home.sincroniza = syncs;
  /** Os eventos de um calendário, uma linha por cadastro. */
  home.eventos = (id = cals[0]) => model.calendars[id].events;
  home.criar = (event, id = cals[0]) => {
    model.create(id, event);
    syncs();
    return home.eventos(id).at(-1);
  };
  home.vez = (name, day, id = cals[0]) => home.home.tracked.get(id).events.find((e) => e.summary === name && (!day || String(e.start).startsWith(day)));
  home.chave = (e, id = cals[0]) => occurrenceKey(id, e);
  home.abre();
  return home;
}
