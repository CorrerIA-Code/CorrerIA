// O nome da pessoa no lugar do calendário dela. O dono vem do `_donosCal` do app (Map id → nome); fora do app (os mixins nos testes, sem ele),
// ninguém é dono e fica o nome do calendário.
import { clip, colorVars } from "../../helpers/util.js";

const owners = (app) => (app && typeof app._calOwners === "function" ? app._calOwners() : new Map());

/** O nome da pessoa do calendário ou, sem dono, o nome dele (c: o calendário ou o id). */
export function calLabel(app, c) {
  const cal = typeof c === "string" ? (app && app._cal ? app._cal(c) : null) : c;
  if (!cal) return typeof c === "string" ? c : "";
  return owners(app).get(cal.id) || cal.name;
}

/** «para Ana» (o calendário de alguém) ou «em Família»; prep troca o «em» (o «para» do movido). */
export function onCal(app, cal, n = 24, prep = "em") {
  const d = cal && owners(app).get(cal.id);
  return d ? `para ${d}` : `${prep} ${clip((cal || {}).name || "", n)}`;
}

/** Onde uma coisa já está: «no calendário de Ana» ou «no calendário Família». */
export function inCal(app, cal, n = 24) {
  const d = cal && owners(app).get(cal.id);
  return `no calendário ${d ? `de ${d}` : clip((cal || {}).name || "", n)}`;
}

/** As escolhas de calendário de uma janela, as pessoas primeiro: {pessoas, lista: [{c, label}]}. */
export function calOptions(app, cals) {
  const d = owners(app);
  const with_ = cals.filter((c) => d.has(c.id));
  return { pessoas: with_.length > 0, lista: [...with_, ...cals.filter((c) => !d.has(c.id))].map((c) => ({ c, label: d.get(c.id) || c.name })) };
}

/** A cor da pessoa ou do pet (o `_pColor` do app: a de Mais › Família) no style de um botão; fora do app, nenhuma (neutro). */
export function personColor(app, name) {
  return app && name && typeof app._pColor === "function" ? colorVars(app._pColor(name), app._dark) : "";
}

/** A cor de um calendário num botão: a da pessoa dele (o mesmo nome do botão); sem dono, a do calendário. */
export function calColor(app, c) {
  const d = c && owners(app).get(c.id);
  if (d && app && typeof app._pColor === "function") return personColor(app, d);
  return c && c.color ? colorVars(c.color, app && app._dark) : "";
}
