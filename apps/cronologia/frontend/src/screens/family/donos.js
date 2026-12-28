// O nome da pessoa no lugar do calendário dela. O dono vem do `_donosCal` do app (Map id → nome); fora do app (os mixins nos testes, sem ele),
// ninguém é dono e fica o nome do calendário.
import { clip, colorVars } from "../../helpers/util.js";

const donos = (app) => (app && typeof app._donosCal === "function" ? app._donosCal() : new Map());

/** O nome da pessoa do calendário ou, sem dono, o nome dele (c: o calendário ou o id). */
export function calLabel(app, c) {
  const cal = typeof c === "string" ? (app && app._cal ? app._cal(c) : null) : c;
  if (!cal) return typeof c === "string" ? c : "";
  return donos(app).get(cal.id) || cal.name;
}

/** «para Ana» (o calendário de alguém) ou «em Família»; prep troca o «em» (o «para» do movido). */
export function emCal(app, cal, n = 24, prep = "em") {
  const d = cal && donos(app).get(cal.id);
  return d ? `para ${d}` : `${prep} ${clip((cal || {}).name || "", n)}`;
}

/** Onde uma coisa já está: «no calendário de Ana» ou «no calendário Família». */
export function noCal(app, cal, n = 24) {
  const d = cal && donos(app).get(cal.id);
  return `no calendário ${d ? `de ${d}` : clip((cal || {}).name || "", n)}`;
}

/** As escolhas de calendário de uma janela, as pessoas primeiro: {pessoas, lista: [{c, label}]}. */
export function calOpcoes(app, cals) {
  const d = donos(app);
  const com = cals.filter((c) => d.has(c.id));
  return { pessoas: com.length > 0, lista: [...com, ...cals.filter((c) => !d.has(c.id))].map((c) => ({ c, label: d.get(c.id) || c.name })) };
}

/** A cor da pessoa ou do pet (o `_pColor` do app: a de Mais › Família) no style de um botão; fora do app, nenhuma (neutro). */
export function corPessoa(app, nome) {
  return app && nome && typeof app._pColor === "function" ? colorVars(app._pColor(nome), app._dark) : "";
}

/** A cor de um calendário num botão: a da pessoa dele (o mesmo nome do botão); sem dono, a do calendário. */
export function corCal(app, c) {
  const d = c && donos(app).get(c.id);
  if (d && app && typeof app._pColor === "function") return corPessoa(app, d);
  return c && c.color ? colorVars(c.color, app && app._dark) : "";
}
