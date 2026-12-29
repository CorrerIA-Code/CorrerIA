// O que o app avisa: o Lembrar alguém, os recados dos outros apps e o próximo compromisso num sensor.
import { NextSensor } from "../integrations/next-sensor.js";
import { ingressUrl } from "./home.js";
import { Lembrar } from "../shared/remind.js";
import { Recados } from "../shared/app-messages.js";
import { log } from "../shared/http.js";
import { HA_REST, TOKEN, DATA_DIR, SHARE_DIR, store, ha } from "./context.js";
import { home, ferramentas } from "./wiring.js";

// O que este app e o ResolvIA mandam um ao outro espera o que estava fechado (shared/app-messages.js)
export const recados = new Recados({
  app: "cronologia",
  outro: "resolvia",
  shareDir: SHARE_DIR,
  dataDir: DATA_DIR,
  log,
  eventos: ["cronologia_pontos"],
  pode: (_, d) => home.podeDoResolvia(d),
  fazer: async (_, d, em) => {
    await home.doResolvia(d, em);
    store.flush(); // o recado já está anotado como feito: os pontos não esperam a próxima gravação (a luz pode cair)
  },
});
// Lembrar alguém: uma rotina ou manutenção que falta, no celular da pessoa, com Concluir e Mais tarde (shared/remind.js, igual no ResolvIA). A
// chave é a da ocorrência, a do Feito
export const lembrar = new Lembrar({
  app: "CronologIA",
  ha,
  dir: DATA_DIR,
  icone: "mdi:calendar-clock",
  log,
  acabou: "Essa já foi feita ou saiu da agenda.",
  acha: (key) => home.paraLembrar(key),
  conclui: (key, p) => ferramentas.chamar("marcar_feito", { id: key }, { pessoa: { id: p.id, nome: p.name }, cliente: "celular" }),
  url: () => ingressUrl(),
});
/** Lembra a pessoa (o person.* dela) de uma rotina ou manutenção; de: o nome de quem pediu. */
export async function lembrarDe(key, person, de) {
  await home.loadPeople(); // um celular ligado agora à pessoa já vale
  const p = home.persons.get(person);
  if (!p) throw Object.assign(new Error("Essa pessoa não está no Home Assistant."), { code: "not_a_person" });
  return lembrar.manda(key, { ...p, phones: home.celularesDe(p) }, { de });
}
// sensor.cronologia_proximo: the next appointment, with Sensores no Home Assistant on
export const nextSensor = new NextSensor({
  rest: HA_REST, token: TOKEN, log, enabled: () => store.data.app.sensors_on === true,
  events: (from, to) => ferramentas.eventos(from, to),
  checks: () => store.data.checks || {},
});
