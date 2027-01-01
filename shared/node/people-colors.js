// A cor de cada pessoa e pet da casa. A cor mora na CronologIA (Mais › Família) e vai no `pessoas` do share/cronologia/integracao.json: [{nome, pet,
// cor}], com a cor sempre preenchida (o id da paleta de 12, o mesmo em todos os apps). Este arquivo é igual na CronologIA, no ResolvIA e no MemorIA
// e não usa nada do Node, porque a tela também o importa: o servidor limpa a lista (`peopleOfCronologia`) e a tela acha a pessoa
// pelo nome (`personByName`).
import { fold } from "./text.js";
import { NAME } from "./text-sizes.js";

export const PEOPLE_COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"];
const MAX = 80;

/** O `pessoas` de um integracao.json da CronologIA já lido (JSON.parse), limpo: [{nome, pet, cor}], até 80; sem ele, []. */
export function peopleOfCronologia(j) {
  const itemList = j && Array.isArray(j.pessoas) ? j.pessoas : [];
  const out = [];
  for (const p of itemList) {
    if (out.length >= MAX) break;
    if (!p || typeof p.nome !== "string" || !p.nome.trim() || !PEOPLE_COLORS.includes(p.cor)) continue;
    const name = p.nome.trim().slice(0, NAME);
    if (out.some((x) => fold(x.nome) === fold(name))) continue;
    out.push({ nome: name, pet: p.pet === true, cor: p.cor });
  }
  return out;
}

/**
 * A pessoa de um nome numa lista [{nome ou name, …}]: o nome inteiro sem acento nem maiúscula; senão o primeiro nome, se
 * só uma pessoa da lista tem esse primeiro nome. Sem achar: null (o botão fica neutro).
 */
export function personByName(itemList, name) {
  const f = fold(name);
  if (!f || !Array.isArray(itemList)) return null;
  const nameOf = (p) => fold((p && (p.nome != null ? p.nome : p.name)) || "");
  const exact = itemList.find((p) => nameOf(p) === f);
  if (exact) return exact;
  const first = f.split(" ")[0];
  const hits = itemList.filter((p) => nameOf(p).split(" ")[0] === first);
  return hits.length === 1 ? hits[0] : null;
}

/**
 * O que alguém escreveu ou disse numa lista de nomes (ou de pessoas): o nome inteiro ou, se só uma tem, o primeiro nome. Com duas Marias, «Maria»
 * não diz qual (undefined). «Ana Lima» não acha a Ana Souza, como acharia no personByName.
 */
export function personWritten(itemList, name) {
  const f = fold(name);
  const nameOf = (p) => fold(typeof p === "string" ? p : (p && (p.nome != null ? p.nome : p.name)) || "");
  const exact = f && itemList.find((p) => nameOf(p) === f);
  const hits = f && !exact ? itemList.filter((p) => nameOf(p).split(" ")[0] === f) : [];
  return exact || (hits.length === 1 ? hits[0] : undefined);
}

/** A cor (o id da paleta) da pessoa de um nome, ou "" (neutro). */
export function colorOfPerson(itemList, name) {
  const p = personByName(itemList, name);
  return p && PEOPLE_COLORS.includes(p.cor) ? p.cor : "";
}
