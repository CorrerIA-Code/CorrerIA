/* O que estraga antes de acabar: quantos dias dura cada tipo, da tabela ou o que a casa disse por cima. A mesma conta do services/keeping.py. */
import { state } from "../core/state.js";
import { careTable, careRow, saysFirst } from "./care-tables.js";
import { norm } from "./format.js";

export function keepKinds(){ return careTable('validade').tipos; }
export function keepKindOf(name){ var t = careTable('validade'); return careRow(norm(name), t.tipos, t.outro); }
/* O que pode estragar: tudo, menos o que não é de comer (o sabão, o papel) */
export function canSpoil(name){ return !saysFirst(careTable('validade').nunca, norm(name)); }
export function ownKeepDays(){ return state.cotidiano.dura || {}; }
/* Quantos dias um item dura antes de estragar; null no que não estraga, no que vai para o congelador e no que a tabela não conhece */
export function keepsFor(it){ var row = it.congela ? null : keepKindOf(it.produto); return row ? ownKeepDays()[row.id] || row.dias || null : null; }
/* O Estragou diz de quanto foi: na próxima, só vale menos do que isso. null sem a medida ou com outra */
export function spoiledSize(it, unit){ var e = it.estragou; return e && e.q > 0 && e.un === unit ? e.q : null; }
