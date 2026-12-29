// O que o app avisa: o que vence hoje, o Lembrar alguém, os lembretes de chegar num lugar e os recados do CorrerIA.
import { taskKey } from "../data/store.js";
import { Recados } from "../shared/app-messages.js";
import { dueParts, ingressUrl, listFor, ymd as diaDe } from "./due-alert.js";
import { Lembrar } from "../shared/remind.js";
import { Chegar, semPessoa } from "./on-arrival.js";
import { log } from "../shared/http.js";
import { DATA_DIR, SHARE_DIR, store, ha, rawItems, avisarDados } from "./context.js";
import { ferramentas } from "./wiring.js";
import { recurring, dueLists, dueAlert, isTodo, esquecerLevadas } from "./lists.js";
import { comodoDeFora } from "./house.js";

// Lembrar alguém: o aviso no celular da pessoa, com Concluir e Mais tarde (shared/remind.js). A chave de um item é a das ferramentas, <lista>:<uid>
const itemDaChave = (comPessoa) => {
  const chave = semPessoa(comPessoa); // a de quem chegou a um lugar traz a pessoa (services/on-arrival.js)
  const lista = chave.slice(0, chave.indexOf(":"));
  const itens = recurring.items.get(lista);
  if (!itens || !itens.length) return undefined; // a lista não chegou (ou um soluço do Home Assistant)
  return itens.find((i) => i && String(i.uid || i.summary) === chave.slice(lista.length + 1) && i.status !== "completed") || null;
};
/** «Vence hoje às 10:00», «Venceu ontem», «Vence 02/01»: a linha de baixo do aviso. */
const venceEm = (due) => {
  const p = store.prefs.app.due_off === true ? null : dueParts(due);
  if (!p) return "";
  const dia = (n) => ((d) => (d.setDate(d.getDate() + n), diaDe(d)))(new Date());
  const quando = { [dia(-1)]: "ontem", [dia(0)]: "hoje", [dia(1)]: "amanhã" }[p.day] || `${p.day.slice(8)}/${p.day.slice(5, 7)}`;
  return `${p.day < dia(0) ? "Venceu" : "Vence"} ${quando}${p.time ? ` às ${p.time}` : ""}`;
};
export const lembrar = new Lembrar({
  app: "ResolvIA",
  ha,
  dir: DATA_DIR,
  icone: "mdi:checkbox-marked-circle-outline",
  log,
  acabou: "Esse item já foi concluído ou saiu da lista.",
  acha: (chave) => {
    const i = itemDaChave(chave);
    return i && { nome: String(i.summary).trim(), mais: venceEm(i.due) };
  },
  conclui: async (chave, pessoa) => {
    await ferramentas.concluirPeloCelular(semPessoa(chave), { id: pessoa.id, nome: pessoa.name });
    avisarDados({ ferramenta: "concluir_tarefa" });
  },
  url: (chave) => ((base) => (base ? `${base}/lista/${chave.slice(0, chave.indexOf(":"))}` : null))(ingressUrl()),
});
// Quando chegar em: quem chega a um lugar do mapa recebe o que falta nele (services/on-arrival.js)
export const chegar = new Chegar({
  ha,
  lembrar,
  icone: "mdi:map-marker-check-outline",
  log,
  pessoas: () => dueAlert.recipients(),
  tarefas: (zona, nome) => {
    const out = [];
    for (const [id, l] of dueLists()) {
      const map = store.chegar[id];
      if (!map || !listFor(l.prefs, nome)) continue; // a lista de outra pessoa só lembra a ela
      for (const i of recurring.items.get(id) || [])
        if (i && i.status !== "completed" && store.chegarFor(id, i.summary).includes(zona)) out.push({ chave: `${id}:${i.uid || i.summary}`, nome: String(i.summary).trim() });
    }
    return out;
  },
  url: () => ingressUrl(),
});
/** O estado de um lugar ou de uma pessoa; a que acabou de chegar recebe o que falta ali. */
export function onde(id, st) {
  if (/^zone\./.test(id)) return chegar.zona(id, st);
  const zona = chegar.pessoa(id, st);
  if (zona) chegar.chegou(id, zona).catch((err) => log.warn(`Lembrar ao chegar: ${err.message}`));
}
/** Lembra a pessoa (o person.* dela) de um item; de: o nome de quem pediu. */
export async function lembrarDe(chave, person, de) {
  const pessoa = (await dueAlert.recipients()).find((r) => r.id === person);
  if (!pessoa) throw Object.assign(new Error("Essa pessoa não está no Home Assistant."), { code: "not_a_person" });
  return lembrar.manda(chave, pessoa, { de });
}

// O que este app e o CronologIA mandam um ao outro espera o que estava fechado (shared/app-messages.js). O que chega é feito com a lista já lida nesta
// conexão (lidas). O cômodo e o prazo esperam a tarefa aparecer nela, por 10 minutos: com várias criadas em seguida, o recado da próxima está no
// arquivo antes de ela chegar aqui, e o prazo de quem não está na lista sai (o seguirDues). No primeiro minuto, a pendente: a já feita com o mesmo
// nome é outra. Depois dos 10, basta algum item (vazia, pode ser um soluço)
export const lidas = new Set();
export const recados = new Recados({
  app: "resolvia",
  outro: "cronologia",
  shareDir: SHARE_DIR,
  dataDir: DATA_DIR,
  log,
  eventos: ["resolvia_comodo", "resolvia_esquecer"],
  pode: (evento, d, em) => {
    if (!isTodo(d.entity_id)) return true;
    if (!lidas.has(d.entity_id) || evento === "resolvia_esquecer") return lidas.has(d.entity_id);
    const itens = rawItems.get(d.entity_id) || [];
    const idade = Date.now() - em;
    if (idade > 10 * 60000) return itens.length > 0;
    return itens.some((i) => taskKey(i.summary) === taskKey(String(d.tarefa)) && (idade > 60000 || i.status === "needs_action"));
  },
  fazer: (evento, d, em) => {
    if (evento === "resolvia_esquecer") esquecerLevadas(d || {});
    else comodoDeFora(d || {}, em);
    store.flush(); // o recado já está anotado como feito: o que ele trouxe não espera a próxima gravação (a luz pode cair)
  },
});
