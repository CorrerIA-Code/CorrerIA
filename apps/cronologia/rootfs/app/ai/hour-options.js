// Pelas IAs: as horas que a casa escolhe (a dos avisos no celular, quantos dias antes, e as partes do dia), com a mesma regra da tela
// (services/house-hours.js).
import { DAY_PARTS, MAX_BEFORE, chosenDays, cleanDayParts, daysBefore, isTime, noticeHour } from "../services/house-hours.js";

const HOUR = (when) => ({ type: "string", description: `HH:MM. ${when}` });
export const HOUR_FIELDS = {
  nao_avisar_entre: { type: "string", description: "O Não avisar entre, no formato 22:00-07:00, ou nunca: o aviso que pode esperar sai depois; o urgente passa sempre. Com o CorrerIA ligado, muda-se lá." },
  partes_do_dia: { type: "object", additionalProperties: false, properties: Object.fromEntries(Object.keys(DAY_PARTS).map((id) => [id, { type: "string" }])), description: "Quando começa cada parte do dia, HH:MM (só a que mudar): as rotinas sem horário, a Tela cheia e o lembrete do placar seguem." },
  vacinas_hora: HOUR("A que horas o aviso das vacinas sai."),
  vacinas_dias_antes: { type: "integer", minimum: 0, maximum: MAX_BEFORE, description: "Quantos dias antes de cada dose o celular avisa." },
  documentos_hora: HOUR("A que horas o aviso dos documentos sai."),
  documentos_dias_antes: { type: "array", items: { type: "integer", minimum: 0, maximum: MAX_BEFORE }, description: "Quantos dias antes de um documento vencer o celular avisa, a lista inteira ([180, 30, 0]); 0 é no dia." },
};

/** As de agora, para a cronologia_opcoes. */
export const hoursNow = (app) => ({
  partes_do_dia: cleanDayParts(app.partes_do_dia) || DAY_PARTS,
  ...(app.vacinas && app.vacinas.on ? { vacinas_hora: noticeHour("vacinas", app.vacinas.hora), vacinas_dias_antes: chosenDays("vacinas", app.vacinas.antes)[0] } : {}),
  ...(app.documentos && app.documentos.on ? { documentos_hora: noticeHour("documentos", app.documentos.hora), documentos_dias_antes: chosenDays("documentos", app.documentos.antes) } : {}),
});

export function askedHour(a, field, fail) {
  if (!isTime(a[field])) throw fail(`${field}: o horário, HH:MM.`);
  return a[field];
}

/** Muda as opções pedidas em change (a ser gravado) e diz em said o que mudou. */
export function hourOptions(a, change, said, { app, fail }) {
  const option = (key) => ({ on: false, avisar: false, ...(change[key] || app[key] || {}) });
  if (a.nao_avisar_entre !== undefined) {
    const [src, until] = a.nao_avisar_entre === "nunca" ? ["", ""] : String(a.nao_avisar_entre).split("-");
    if (a.nao_avisar_entre !== "nunca" && !(isTime(src) && isTime(until) && src !== until)) throw fail("nao_avisar_entre: como 22:00-07:00, ou nunca.");
    change.nao_avisar = { de: src, ate: until };
    said.push(src ? `os avisos que podem esperar não saem das ${src} às ${until}` : "os avisos saem a qualquer hora");
  }
  if (a.partes_do_dia !== undefined) {
    const next = { ...(cleanDayParts(app.partes_do_dia) || DAY_PARTS), ...(a.partes_do_dia || {}) };
    if (!Object.values(next).every(isTime) || !(next.manha < next.tarde && next.tarde < next.noite)) throw fail("partes_do_dia: a manhã, a tarde e a noite em HH:MM, nesta ordem.");
    change.partes_do_dia = next;
    said.push(`a manhã começa às ${next.manha}, a tarde às ${next.tarde} e a noite às ${next.noite}`);
  }
  for (const [key, name] of [["vacinas", "das vacinas"], ["documentos", "dos documentos"]]) {
    if (a[`${key}_hora`] !== undefined) {
      change[key] = { ...option(key), hora: askedHour(a, `${key}_hora`, fail) };
      said.push(`o aviso ${name} sai às ${change[key].hora}`);
    }
    const days = a[`${key}_dias_antes`];
    if (days === undefined) continue;
    const list = Array.isArray(days) ? days : [days];
    if (!list.length || !list.every((n) => Number.isInteger(n) && n >= 0 && n <= MAX_BEFORE)) throw fail(`${key}_dias_antes: de 0 a ${MAX_BEFORE} dias.`);
    change[key] = { ...option(key), antes: daysBefore(key, list) };
    said.push(`o aviso ${name} sai ${chosenDays(key, list).map((n) => (n ? `${n} dias antes` : "no dia")).join(", ")}`);
  }
}
