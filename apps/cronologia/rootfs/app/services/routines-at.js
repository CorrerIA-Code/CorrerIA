// As rotinas como estavam numa hora que já passou: o toque na etiqueta que esperou a internet voltar vale para o dia em que foi dado.
import { buildIndex } from "./kinds.js";

export function routinesAt(home, at) {
  const occurrences = [...home.occurrences()];
  const { checks, parts, app, uma_vez: since } = home.store.data;
  return buildIndex({ occurrences, checks, parts: parts || {}, turnos: home.turnos(occurrences, at), features: (cal) => home.features(cal), now: at, away: app.away || null, feriados: app.feriados !== false, desde: since }).routines;
}
