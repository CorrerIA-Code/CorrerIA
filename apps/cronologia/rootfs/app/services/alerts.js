// O que o app avisa: o Lembrar alguém, os recados dos outros apps e o próximo compromisso num sensor.
import { NextSensor } from "../integrations/next-sensor.js";
import { ingressUrl } from "./app-address.js";
import { Remember } from "../shared/remind.js";
import { AppMessages } from "../shared/app-messages.js";
import { log } from "../shared/http.js";
import { HA_REST, TOKEN, DATA_DIR, SHARE_DIR, store, ha } from "./context.js";
import { home, tools } from "./wiring.js";

// O que este app e o ResolvIA mandam um ao outro espera o que estava fechado (shared/app-messages.js)
export const messagesLeft = new AppMessages({
  app: "cronologia",
  outro: "resolvia",
  shareDir: SHARE_DIR,
  dataDir: DATA_DIR,
  log,
  eventos: ["cronologia_pontos"],
  pode: (_, d) => home.canFromResolvia(d),
  fazer: async (_, d, at) => {
    await home.ofResolvia(d, at);
    store.flush(); // o recado já está anotado como feito: os pontos não esperam a próxima gravação (a luz pode cair)
  },
});
// Lembrar alguém: uma rotina ou manutenção que falta, no celular da pessoa, com Concluir e Mais tarde (shared/remind.js, igual no ResolvIA). A
// chave é a da ocorrência, a do Feito
export const remember = new Remember({
  app: "CronologIA",
  ha,
  dir: DATA_DIR,
  icone: "mdi:calendar-clock",
  log,
  acabou: "Essa já foi feita ou saiu da agenda.",
  acha: (key) => home.toRemember(key),
  conclui: (key, p) => tools.callFn("marcar_feito", { id: key }, { pessoa: { id: p.id, nome: p.name }, cliente: "celular" }),
  url: () => ingressUrl(),
});
/** Lembra a pessoa (o person.* dela) de uma rotina ou manutenção; de: o nome de quem pediu. */
export async function rememberFor(key, person, src) {
  await home.loadPeople(); // um celular ligado agora à pessoa já vale
  const p = home.persons.get(person);
  if (!p) throw Object.assign(new Error("Essa pessoa não está no Home Assistant."), { code: "not_a_person" });
  return remember.manda(key, { ...p, phones: home.phonesOfPerson(p) }, { de: src });
}
// sensor.cronologia_proximo: the next appointment, with Sensores no Home Assistant on
export const nextSensor = new NextSensor({
  rest: HA_REST, token: TOKEN, log, enabled: () => store.data.app.sensors_on === true,
  events: (from, to) => tools.eventos(from, to),
  checks: () => store.data.checks || {},
});
