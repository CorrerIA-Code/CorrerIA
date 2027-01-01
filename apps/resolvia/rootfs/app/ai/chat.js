// Conversa com a IA (the chat beside the microphone): the person talks about the screen they are on,
// their lists, or anything else. The answer can carry actions (add or complete items), which the
// screen shows as cards and only does after a tap. The AI is the one Home Assistant gives the app
// (ai_task.generate_data), so there is no memory on its side: the conversation goes in every call.

import { withFiles, filesNote } from "../shared/ai-attachments.js";
import { fold } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { cleanMessages, isDate, oneLine, whenText } from "../shared/chat-text.js";
import { NAME } from "../shared/text-sizes.js";
import { LINE_MAX } from "../helpers/long-name.js";

const MAX_LISTS = 40;
const MAX_ITEMS = 250;
export const MAX_ACTIONS = 500; // como no CronologIA: a lista que a pessoa pediu entra inteira

export const CHAT_STRUCTURE = {
  resposta: {
    description: "A resposta para a pessoa, em português do Brasil com os acentos: curta, direta, sem palavras em inglês e sem markdown.",
    required: true,
    selector: { text: { multiline: true } },
  },
  acoes: {
    description:
      'Só quando a pessoa pede para mexer nas listas: uma ação por elemento, "adicionar | nome da lista | item | prazo AAAA-MM-DD ou vazio" ou "concluir | nome da lista | item exatamente como está na lista". Vazio quando não há o que fazer.',
    required: false,
    selector: { text: { multiple: true } },
  },
};

/**
 * What the screen sends, checked: {messages: [{role: "user"|"ia", text}], context: {tela, listas: [{id,
 * nome, adicionar, itens: [{texto, de?, prazo?, atrasado?, pontos?, comodo?, equipamento?, externo?}]}]}}.
 * The last message is the person's.
 */
export function cleanChat(raw) {
  const r = raw && typeof raw === "object" ? raw : {};
  const messages = cleanMessages(r.messages);
  const c = r.context && typeof r.context === "object" ? r.context : {};
  let budget = MAX_ITEMS;
  const allLists = [];
  for (const l of Array.isArray(c.listas) ? c.listas.slice(0, MAX_LISTS) : []) {
    if (!l || typeof l.id !== "string" || !/^todo\.[a-z0-9_]+$/.test(l.id)) continue;
    const items = [];
    for (const i of Array.isArray(l.itens) ? l.itens : []) {
      if (budget <= 0) break;
      const t = oneLine(i && i.texto, 255);
      if (!t) continue;
      const whole = String(i.texto).trim(); // comprido ou com «|», o nome da lista volta para a tela como é: ela acha a tarefa por ele
      budget--;
      items.push({
        texto: t,
        ...(whole !== t ? { inteiro: whole } : {}),
        de: oneLine(i.de, NAME), // com quem ficou a tarefa (Dividir as tarefas)
        prazo: isDate(i.prazo) ? i.prazo : null,
        atrasado: i.atrasado === true,
        pontos: Number.isFinite(i.pontos) && i.pontos > 0 ? Math.min(Math.round(i.pontos), 999) : 0,
        comodo: oneLine(i.comodo, 80),
        equipamento: oneLine(i.equipamento, 120),
        externo: oneLine(i.externo, 60),
        notas: oneLine(i.notas, 200),
        repete: oneLine(i.repete, 60),
      });
    }
    allLists.push({
      id: l.id, nome: oneLine(l.nome, 60) || l.id, adicionar: l.adicionar !== false, prazos: l.prazos === true, itens: items,
      pendentes: Number.isFinite(l.pendentes) ? Math.max(0, Math.round(l.pendentes)) : items.length,
      // De quem é a lista e as concluídas
      de: oneLine(l.de, 60),
      concluidas: Number.isFinite(l.concluidas) ? Math.max(0, Math.round(l.concluidas)) : 0,
      concluidas_itens: (Array.isArray(l.concluidas_itens) ? l.concluidas_itens : []).slice(-15).map((t) => oneLine(t, 120)).filter(Boolean),
    });
  }
  return { messages, context: { tela: oneLine(c.tela, 160), eu: oneLine(c.eu, 60), listas: allLists } };
}

/** The instructions for one turn: who the AI is, today, the screen, the lists and the conversation so far. */
// The context of the family, the same in every app: the AI only sees the data of this app and says in which app the rest is
export const FAMILY =
  "O ResolvIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços), OdisseIA (filmes, séries, jogos e livros) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.";

export function chatInstructions({ messages, context, arquivos: files = 0, manual = "" }, now = new Date()) {
  const lists = context.listas.length
    ? context.listas
        .map((l) => {
          const rows = l.itens.map((i) => {
            const extra = [i.de ? `de ${i.de}` : "", i.prazo ? `prazo ${i.prazo}${i.atrasado ? " (atrasado)" : ""}` : "", i.pontos ? `${i.pontos} pontos` : "", i.comodo ? `cômodo: ${i.comodo}` : "", i.equipamento ? `equipamento: ${i.equipamento}` : "", i.externo ? `serviço externo: ${i.externo}` : "", i.repete || "", i.notas ? `observações: ${i.notas}` : ""].filter(Boolean);
            return `  - ${i.texto}${extra.length ? ` (${extra.join("; ")})` : ""}`;
          });
          const more = l.pendentes > l.itens.length ? `  - … e mais ${l.pendentes - l.itens.length} que não couberam aqui` : "";
          const doneList = l.concluidas ? `  Concluídas: ${l.concluidas}${l.concluidas_itens.length ? ` (as últimas: ${l.concluidas_itens.join("; ")})` : ""}` : "";
          return [`• ${l.nome}${l.de ? ` (de ${l.de})` : " (de todos)"}${l.adicionar ? "" : " (não aceita itens novos)"}: ${l.pendentes ? `${l.pendentes} pendentes` : "nada pendente"}`, ...rows, more, doneList].filter(Boolean).join("\n");
        })
        .join("\n")
    : "(nenhuma lista)";
  const talk = messages.map((m) => `${m.role === "user" ? "Pessoa" : "Você"}: ${m.role === "user" ? withFiles(m) : m.text}`).join("\n");
  return [
    "Você é a IA do ResolvIA, o módulo das listas de tarefas da casa no Home Assistant. Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), de forma curta e direta, sem palavras em inglês e sem markdown.",
    "A pessoa pode perguntar sobre as listas e a tela em que está, ou sobre qualquer outro assunto: responda das duas formas. Sobre as listas, use só os dados abaixo; não invente itens.",
    FAMILY,
    `Hoje é ${whenText(now)} (${toIsoDay(now)}).`,
    context.tela ? `A pessoa está na tela: ${context.tela}.` : "",
    // Quem usa e de quem é cada lista: "você" é só o que é dessa pessoa ou de todos
    context.eu ? `Quem está usando o ResolvIA agora: ${context.eu}. "Você" é essa pessoa: uma lista ou uma tarefa de outra pessoa é dela (diga de quem é).` : "",
    "Listas e itens pendentes:",
    lists,
    'Quando a pessoa pedir para adicionar ou concluir itens, escreva em "acoes" uma linha por item ("adicionar | lista | item | prazo" ou "concluir | lista | item") e, na resposta, diga o que vai fazer: ela confirma na tela antes. Sem pedido, deixe "acoes" vazio.',
    filesNote(files),
    manual, // «Como faço para…?», com o que o manual diz (shared/manual.js)
    "Conversa até agora (responda à última fala da pessoa):",
    talk,
  ]
    .filter(Boolean)
    .join("\n");
}

/** The lists of a name the AI wrote (the name or the id; accents and case ignored): mais de uma, quando têm o mesmo nome. */
function findLists(lists, name) {
  const n = fold(name);
  if (!n) return [];
  const same = lists.filter((l) => fold(l.nome) === n || l.id === name.trim());
  return same.length ? same : lists.filter((l) => fold(l.nome).startsWith(n) || n.startsWith(fold(l.nome))).slice(0, 1);
}

/**
 * The actions of an answer, checked against the lists the screen sent: [{tipo: "adicionar", lista, nome,
 * item, prazo} | {tipo: "concluir", lista, nome, item}]. A list that is not there, an item to complete
 * that is not in it, or one that is repeated are left out.
 */
export function parseChatActions(raw, context) {
  const lines = Array.isArray(raw) ? raw : typeof raw === "string" ? raw.split("\n") : [];
  const out = [];
  const seen = new Set();
  for (const line of lines) {
    if (out.length >= MAX_ACTIONS) break;
    const parts = String(line || "").split("|").map((p) => p.trim());
    const kind = fold(parts[0]);
    if (parts.length < 3) continue;
    const found = findLists(context.listas, parts[1]);
    if (kind.startsWith("adicion")) {
      const item = oneLine(parts[2], LINE_MAX);
      const l = found.find((x) => x.adicionar);
      if (!item || !l) continue;
      const dueDate = isDate(parts[3]) && l.prazos ? parts[3] : null;
      const k = `a|${l.id}|${fold(item)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push({ tipo: "adicionar", lista: l.id, nome: l.nome, item: item.charAt(0).toUpperCase() + item.slice(1), prazo: dueDate });
    } else if (kind.startsWith("conclu")) {
      const l = found.find((x) => x.itens.some((i) => fold(i.texto) === fold(parts[2])));
      if (!l) continue;
      const it = l.itens.find((i) => fold(i.texto) === fold(parts[2]));
      const k = `c|${l.id}|${fold(it.texto)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push({ tipo: "concluir", lista: l.id, nome: l.nome, item: it.inteiro || it.texto });
    }
  }
  return out;
}
