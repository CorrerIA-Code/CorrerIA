// As ferramentas do CorrerIA (ai/tools.js) na casa inventada inteira (live-house.mjs), para os testes dos cantos delas: ask(nome, argumentos) dá a resposta
// já lida, e os calendários mudam pelas mesmas trocas da tela.
import { makeLog } from "./helpers.mjs";
import { liveHome } from "./live-house.mjs";
import { Tools } from "../rootfs/app/ai/tools.js";

const msOf = (s) => (s.length === 10 ? new Date(`${s}T00:00:00`).getTime() : Date.parse(s));

/** now: o relógio das ferramentas; app: as opções da casa; gerencia: o estado dele; people: quem está no Home Assistant; more: o resto do Tools. */
export function liveTools({ now, google = false, cals = ["calendar.casa", "calendar.remedios"], app = {}, gerencia = { ligado: false, contas: [] }, people = ["Ana", "Beto"], ...more } = {}) {
  const house = liveHome({ google, cals });
  const { home, store } = house;
  store.setApp(app);
  for (const n of people) home.persons.set(`person.${n.toLowerCase()}`, { id: `person.${n.toLowerCase()}`, name: n, user_id: `u-${n.toLowerCase()}`, trackers: [] });
  const g = { state: gerencia, calls: [], act: async (action, body) => void g.calls.push([action, body]) };
  home.gerencia = g;
  const states = () => new Map(cals.map((id) => [id, { state: "off", attributes: { friendly_name: house.modelo.calendars[id].name, supported_features: house.modelo.calendars[id].features } }]));
  const swap = (o) => home.trocas.mudar(o).then((r) => (house.sincroniza(), r));
  const tools = new Tools({
    store,
    home,
    gerencia: g,
    gerenciaOn: () => store.data.app.gerencia_on === true,
    calStates: states,
    fetchEvents: async (cal, start, end) => house.modelo.occurrences(cal, Date.parse(start), Date.parse(end)).filter((e) => msOf(e.start) < Date.parse(end) && msOf(e.end) > Date.parse(start)),
    createEvent: async (cal, ev) => void house.criar({ ...ev }, cal),
    updateEvent: (cal, uid, ev, opts = {}) => swap({ cal, uid, event: ev, raw: opts.antes, rid: opts.recurrence_id, proximos: opts.recurrence_range === "THISANDFUTURE" }),
    deleteEvent: (cal, uid, opts = {}) => swap({ cal, uid, raw: opts.antes, rid: opts.recurrence_id, proximos: opts.recurrence_range === "THISANDFUTURE" }),
    log: makeLog(),
    ...more,
  });
  /** A resposta de uma ferramenta: o JSON dela, ou a frase. */
  const ask = async (name, args = {}, who = { nome: "Ana" }) => {
    const { texto } = await tools.callFn(name, args, { pessoa: who, cliente: "Claude" }, now());
    try {
      return JSON.parse(texto);
    } catch {
      return texto;
    }
  };
  return { ...house, house, home, store, tools, gerencia: g, ask };
}
