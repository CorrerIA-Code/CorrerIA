// O que muda quando uma opção do app muda.
import { log } from "../shared/http.js";
import { ymdOf } from "./kinds.js";
import { birthAhead } from "./vaccine-rules.js";
import { store, ha, usage, prefWatchers, memoria } from "./context.js";
import { gerencia, odisseia, football, nights, home, mirror, fetchHolidays, refreshTables, correria, awayCal } from "./wiring.js";
import { correriaSync } from "../integrations/correria-file.js";
import { autoBackup } from "./copies.js";
import { nextSensor } from "./alerts.js";
import { publishPresence } from "../integrations/presence.js";

/** Quem manda só a chave não desfaz a escolha dos sensores; e ligar agora começa sem nenhum: só quem já usava recebe os que eram achados pelo nome. */
function keepSensors(p) {
  const app = store.data.app;
  const was = app.medidas || {};
  if (p && p.medidas && !("sensores" in p.medidas)) p = { ...p, medidas: { ...p.medidas, ...(was.sensores ? { sensores: was.sensores } : p.medidas.celular === true && was.celular !== true ? { sensores: {} } : {}) } };
  if (p && p.sono_on && !("sono_sensores" in p) && app.sono_on !== true && !app.sono_sensores && !app.sono_de) p = { ...p, sono_sensores: {} };
  return p;
}

/** Mais › Configurações (and the tools of the CorrerIA, 1.123.0): the settings saved, with what each one sets going. */
export function applyApp(p) {
  const ahead = p && birthAhead(p.people, store.data.app.people, ymdOf(new Date()));
  if (ahead) throw Object.assign(new Error(`O nascimento de ${ahead} é até hoje.`), { code: "invalid_format" });
  p = keepSensors(p);
  const prefs = store.setApp(p);
  if (p && "gerencia_on" in p) gerencia.refresh().catch(() => {});
  if (p && "backup_auto" in p) autoBackup(); // ligou: já olha se falta um
  if (p && "memoria_on" in p) memoria.forget();
  if (p && "odisseia_on" in p) odisseia.refresh();
  if (p && ("football_on" in p || "football_team" in p)) football.changed();
  if (p && ("sono_on" in p || "sono_sensores" in p)) nights.ler().then(() => home.changed());
  // CorrerIA: on writes share/cronologia/correria.json, off removes it (and the key stops working)
  if (p && "correria_on" in p) {
    correria.publish();
    home.changed();
  }
  // Modo férias: Agora (and the sensors) change at once; the calendars that alert on the phone, too
  if (p && "away" in p) {
    home.rebuild();
    awayCal.sync();
  }
  if (p && "diarista" in p) {
    home.changed(); // O cartão entra (ou sai) na hora, e os produtos vêm em seguida
    if (ha.ready) home.diarista.tick().catch((err) => log.warn(`Dia da diarista: ${err.message}`));
  }
  if (p && ["vacinas", "feriados", "diarista"].some((k) => k in p)) refreshTables();
  if (p && "vacinas" in p && ha.ready) home.vacinas.tick().catch((err) => log.warn(`Vacinas: ${err.message}`));
  if (p && ("preparar_on" in p || "resolvia_on" in p || "contagem_on" in p || "folhas_on" in p || "mala_on" in p)) home.changed(); // 1.253.0, 1.254.0, 1.255.0
  if (p && "documentos" in p && ha.ready) home.documentos.tick().catch((err) => log.warn(`Documentos: ${err.message}`));
  if (p && "carros_on" in p) {
    home.changed();
    if (ha.ready) home.carros.tick().catch((err) => log.warn(`Quilômetros do carro: ${err.message}`));
  }
  if (p && "medidas" in p) {
    home.changed();
    if (ha.ready) home.medidas.tick(Date.now(), true).catch((err) => log.warn(`Medidas do celular: ${err.message}`));
  }
  if (p && ["tempo_on", "chuva_vespera", "inmet", "defesa"].some((k) => k in p)) home.tempo.mudou().catch((err) => log.warn(`Tempo: ${err.message}`));
  // Opções › Feriados: ligado, busca na hora (a tela e as rotinas que pulam os feriados mudam junto)
  if (p && "feriados" in p) {
    home.changed();
    fetchHolidays();
  }
  // O recursos do correria.json acompanha as chaves (o placar, os feriados, o ResolvIA, o Local e observações e o Usar IA)
  if (p && ["score", "feriados", "resolvia_on", "event_details", "sair_on", "ai_off"].some((k) => k in p)) correriaSync();
  // O sensor de IA só com o Usar IA ligado
  if (p && ("sensors_on" in p || "ai_off" in p)) (usage.enabled() ? usage.publish() : usage.remove()).catch(() => {});
  // Sensores no Home Assistant: on creates them now, off removes them
  if (p && "sensors_on" in p) followSensors();
  if (p && ("people" in p || "alerts" in p || "score" in p || "week_start" in p || "todo_hidden" in p || "todo_undated" in p || "mirror" in p || "resolvia_on" in p)) {
    if ("mirror" in p || "resolvia_on" in p) mirror.schedule(0);
    if ("resolvia_on" in p || "people" in p) publishPresence(); // people: the allergies are not in the index
    // a new setup (or a different period length) starts counting from the current period, without closing one
    if ("score" in p) home.mesada.mudou();
    if ("score" in p || "week_start" in p) {
      home.resetPeriod();
      publishPresence();
    }
    home.changed();
  }
  pushPrefs();
  return prefs;
}

/** Os sensores como a opção está agora: a mudada na tela, ou a que veio num backup. */
export function followSensors() {
  if (store.data.app.sensors_on === true) {
    home.sensorsJson = "";
    home.publishSensors().catch(() => {});
    (usage.enabled() ? usage.publish() : usage.remove()).catch(() => {}); // o da IA, só com o Usar IA ligado
    nextSensor.publish().catch(() => {});
  } else {
    home.removeSensors().catch(() => {});
    usage.remove().catch(() => {});
    nextSensor.remove().catch(() => {});
  }
}

export const pushPrefs = () => {
  for (const w of prefWatchers) w.session.event(w.id, store.prefs);
};
