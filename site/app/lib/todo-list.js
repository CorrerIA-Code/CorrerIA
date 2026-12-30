// Uma lista de tarefas guardada no site, com as regras das listas do Home Assistant (Local To-do): cada item é achado pelo uid ou pelo nome.
import crypto from "node:crypto";
import { INVALID, NOT_FOUND, withTimeZone, writeOut, wall, refusal } from "./calendar.js";

const OPEN_ONE = "needs_action", DONE_ONE = "completed";

/** O prazo como os apps mandam (due_date, due_datetime) → como fica guardado: a data, a data com a hora da casa ou "" (sem prazo). */
function dueDateOf(d) {
  const v = d.due_datetime ?? d.due_date;
  if (v === undefined) return d.due_date === null || d.due_datetime === null ? "" : undefined;
  if (v === null || v === "") return "";
  const p = wall(v);
  if (!p) throw refusal(INVALID, "O prazo não vale.");
  return writeOut(p, d.due_datetime == null);
}

export class ItemList {
  /** itens: [{uid, summary, status, due, description}], na ordem da lista */
  constructor(items = []) {
    this.itens = items;
  }

  _which(item) {
    const i = this.itens.findIndex((x) => x.uid === item), j = i < 0 ? this.itens.findIndex((x) => x.summary === item) : i;
    if (j < 0) throw refusal(NOT_FOUND, "Este item não está mais na lista.");
    return j;
  }

  _doChange(x, d, name) {
    const due = dueDateOf(d), n = name === undefined ? x.summary : String(name ?? "").trim().slice(0, 500);
    if (!n) throw refusal(INVALID, "Falta o nome do item.");
    if (d.status !== undefined && ![OPEN_ONE, DONE_ONE].includes(d.status)) throw refusal(INVALID, "A situação do item não vale.");
    x.summary = n;
    if (due !== undefined) x.due = due;
    if (d.description !== undefined) x.description = String(d.description ?? "").slice(0, 20000);
    if (d.status !== undefined) x.status = d.status;
    return x;
  }

  por(d, uid = crypto.randomUUID()) {
    this.itens.push(this._doChange({ uid, summary: "", status: OPEN_ONE }, d, d.item ?? ""));
    return uid;
  }

  mudar(d) {
    const i = this._which(d.item);
    this.itens[i] = this._doChange({ ...this.itens[i] }, d, d.rename);
  }

  tirar(items) {
    const whichOnes = new Set([].concat(items).map((x) => this._which(x))); // um que não existe: não tira nenhum
    this.itens = this.itens.filter((x, i) => !whichOnes.has(i));
  }

  tirarFeitos() {
    this.itens = this.itens.filter((x) => x.status !== DONE_ONE);
  }

  /** Põe o item logo depois de `antes`; sem ele, em primeiro. */
  mover(uid, before) {
    const x = this.itens[this._which(uid)];
    if (before) this._which(before);
    if (before === uid) return;
    const l = this.itens.filter((y) => y !== x);
    l.splice(before ? l.findIndex((y) => y.uid === before || y.summary === before) + 1 : 0, 0, x);
    this.itens = l;
  }

  ler(status = [OPEN_ONE, DONE_ONE]) {
    return this.itens
      .filter((x) => status.includes(x.status))
      .map((x) => ({ summary: x.summary, uid: x.uid, status: x.status, ...(x.due ? { due: withTimeZone(x.due) } : {}), ...(x.description ? { description: x.description } : {}) }));
  }

  get abertos() {
    return this.itens.filter((x) => x.status === OPEN_ONE).length;
  }
}
