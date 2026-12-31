// Conversa com a IA (the chat beside the microphone, like the ResolvIA and the CronologIA): the person talks about
// the screen they are on, their notebooks, or anything else. The answer can carry actions (create a sheet in a block,
// add to a sheet), which the screen shows as cards and only does after a tap. The AI is the one Home Assistant gives
// the app (ai_task.generate_data), so there is no memory on its side: the conversation goes in every call.

import { withFiles, filesNote } from "../shared/ai-attachments.js";
import { fold } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { cleanMessages, cleanText, oneLine, whenText } from "../shared/chat-text.js";
import { NAME } from "../shared/text-sizes.js";

const MAX_BLOCKS = 60;
const MAX_SHEETS = 300;
const MAX_CONTEXT = 40000; // characters of sheets in one call (more, with the archived blocks too)

const isDate = (s) => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s);
const ID_RE = /^[a-z0-9]{6,32}$/i;

export const CHAT_STRUCTURE = {
  resposta: {
    description: "A resposta para a pessoa, em português do Brasil com os acentos: curta, direta, sem palavras em inglês e sem markdown.",
    required: true,
    selector: { text: { multiline: true } },
  },
  acoes: {
    description:
      'Só quando a pessoa pede para escrever nos blocos: uma ação por elemento, "criar | nome do bloco | texto da folha nova" ou "acrescentar | nome do bloco | número da folha | texto". Use \\n para quebrar linha no texto. Vazio quando não há o que fazer.',
    required: false,
    selector: { text: { multiple: true } },
  },
};

/**
 * What the screen sends, checked: {messages: [{role: "user"|"ia", text}], context: {tela, agora, blocos: [{id, nome,
 * categoria, dono, abre, aberto, folhas: [{n, titulo, texto, escrita, horarios}]}]}}. The last message is the person's.
 * inteiro: the first line as it is, when the title is not all of it (the screen finds the sheet by it).
 * The sheets have a budget: the block open on screen first, with more of each text.
 */
export function cleanChat(raw, { categorias: categories = true } = {}) {
  const r = raw && typeof raw === "object" ? raw : {};
  const messages = cleanMessages(r.messages);
  const c = r.context && typeof r.context === "object" ? r.context : {};
  let sheets = MAX_SHEETS;
  let chars = MAX_CONTEXT;
  const blocks = [];
  // The open block first and only then the cut (before, a block open beyond the 40th was left out), and how many
  const all = (Array.isArray(c.blocos) ? c.blocos : []).filter((b) => b && typeof b.id === "string" && ID_RE.test(b.id));
  all.sort((a, b) => Number(b.aberto === true) - Number(a.aberto === true));
  const list = all.slice(0, MAX_BLOCKS);
  for (const b of list) {
    const pages = [];
    const each = b.aberto === true ? 2000 : 400;
    for (const f of Array.isArray(b.folhas) ? b.folhas : []) {
      if (sheets <= 0 || chars <= 0) break;
      const n = Number.isInteger(f && f.n) && f.n > 0 ? f.n : pages.length + 1;
      const whole = cleanText(f && f.texto, Infinity), body = whole.slice(0, Math.min(each, chars));
      const first = cleanText(f && f.titulo, Infinity) || body.split("\n")[0], title = oneLine(first, 120);
      if (!title && !body) continue;
      sheets--;
      chars -= body.length;
      pages.push({ n, titulo: title, texto: body, escrita: isDate(f.escrita) ? f.escrita : null, horarios: oneLine(f.horarios, NAME), ...(body.length < whole.length ? { cortada: true } : {}), ...(title !== first ? { inteiro: first } : {}) });
    }
    blocks.push({
      id: b.id,
      nome: oneLine(b.nome, NAME) || "Sem nome",
      // Com Usar categorias desligado, a IA não vê a categoria (a tela também não manda)
      categoria: categories ? oneLine(b.categoria, NAME) : "",
      dono: oneLine(b.dono, 80),
      abre: oneLine(b.abre, 120),
      aberto: b.aberto === true,
      arquivado: b.arquivado === true,
      total: Number.isFinite(b.total) ? Math.max(pages.length, Math.round(b.total)) : pages.length,
      folhas: pages,
    });
  }
  return { messages, context: { tela: oneLine(c.tela, 160), agora: oneLine(c.agora, 200), eu: oneLine(c.eu, 80), blocos: blocks, blocos_total: all.length } };
}


/** The instructions for one turn: who the AI is, today, the screen, the notebooks and the conversation so far. */
// The context of the family, the same in every app: the AI only sees the data of this app and says in which app the rest is
export const FAMILY =
  "O MemorIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços), OdisseIA (filmes, séries, jogos e livros) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.";

const twoNames = (blocks) => new Set(blocks.map((b) => fold(b.nome))).size < blocks.length;

export function chatInstructions({ messages, context, arquivos: files = 0, manual = "" }, now = new Date()) {
  const blocks = context.blocos.length
    ? context.blocos
        .map((b) => {
          const head = `• Bloco "${b.nome}"${b.categoria ? ` (categoria ${b.categoria})` : ""}${b.dono ? ` (de ${b.dono})` : ""}${b.abre ? `, ${b.abre}` : ""}${b.arquivado ? " (arquivado)" : ""}${b.aberto ? " — aberto na tela" : ""}: ${b.total ? `${b.total} ${b.total === 1 ? "folha" : "folhas"}` : "nenhuma folha"}`;
          const rows = b.folhas.map((f) => {
            const meta = [f.escrita ? `escrita em ${f.escrita}` : "", f.horarios ? `aparece às ${f.horarios}` : "", f.cortada ? "só o começo do texto" : ""].filter(Boolean).join("; ");
            const body = (f.inteiro ? f.texto : f.texto.split("\n").slice(1).join("\n")).trim(); // a primeira linha comprida só cabe inteira aqui
            return `  - Folha ${f.n}: ${f.titulo}${meta ? ` (${meta})` : ""}${body ? `\n${body.split("\n").map((l) => `      ${l}`).join("\n")}` : ""}`;
          });
          const more = b.total > b.folhas.length ? `  - … e mais ${b.total - b.folhas.length} folhas, que não couberam aqui` : "";
          return [head, ...rows, more].filter(Boolean).join("\n");
        })
        .concat(context.blocos_total > context.blocos.length ? [`• … e mais ${context.blocos_total - context.blocos.length} blocos que não couberam aqui (são ${context.blocos_total} ao todo).`] : [])
        .join("\n")
    : "(nenhum bloco)";
  const talk = messages.map((m) => `${m.role === "user" ? "Pessoa" : "Você"}: ${m.role === "user" ? withFiles(m) : m.text}`).join("\n");
  return [
    "Você é a IA do MemorIA, o módulo de blocos de anotações (cadernos) da casa no Home Assistant. Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), de forma curta e direta, sem palavras em inglês e sem markdown.",
    "A pessoa pode perguntar sobre os blocos, as folhas e a tela em que está, ou sobre qualquer outro assunto: responda das duas formas. Sobre as anotações, use só os dados abaixo; não invente folhas. Onde diz «só o começo do texto» ou «não couberam aqui», você não viu tudo: se a resposta pode estar no que falta, diga isso.",
    FAMILY,
    `Hoje é ${whenText(now)} (${toIsoDay(now)}).`,
    context.tela ? `A pessoa está na tela: ${context.tela}.` : "",
    context.agora ? `Agora: ${context.agora}.` : "",
    // Quem usa e de quem é cada bloco: "você" é só o que é dessa pessoa ou da casa
    context.eu ? `Quem está usando o MemorIA agora: ${context.eu}. "Você" é essa pessoa: um bloco de outra pessoa é dela (diga de quem é); sem dono, é da casa.` : "",
    context.blocos.some((b) => b.arquivado) ? "Um bloco arquivado não recebe folhas novas: para escrever nele, a pessoa desarquiva antes." : "",
    "Blocos e folhas:",
    blocks,
    'Quando a pessoa pedir para escrever, criar uma folha ou acrescentar algo, escreva em "acoes" uma linha por pedido ("criar | bloco | texto" ou "acrescentar | bloco | número da folha | texto") e, na resposta, diga o que vai fazer: ela confirma na tela antes. Sem pedido, deixe "acoes" vazio.',
    twoNames(context.blocos) ? "Quando dois blocos têm o mesmo nome, escreva nas acoes também de quem é, como na lista: Diário (de Ana)." : "",
    filesNote(files),
    manual, // «Como faço para…?», com o que o manual diz (shared/manual.js)
    "Conversa até agora (responda à última fala da pessoa):",
    talk,
  ]
    .filter(Boolean)
    .join("\n");
}

/** The block of a name the AI wrote (the name or the id; accents and case ignored). */
function findBlock(blocks, name) {
  const n = fold(name);
  if (!n) return null;
  const whose = blocks.find((b) => b.dono && fold(`${b.nome} (de ${b.dono})`) === n); // como ele aparece para a IA
  if (whose) return whose;
  return blocks.find((b) => fold(b.nome) === n || b.id === String(name).trim()) || blocks.find((b) => fold(b.nome).startsWith(n) || n.startsWith(fold(b.nome))) || null;
}

/** The text of a sheet the AI wrote: "\n" becomes a line break (also for the tools of the CorrerIA, with their own max).
 * What does not fit in a sheet goes on in another one (the screen). */
export const sheetText = (s, max = Infinity) =>
  String(s || "")
    .replace(/\\n/g, "\n")
    .replace(/\r/g, "")
    .split("\n")
    .map((l) => l.trimEnd())
    .join("\n")
    .trim()
    .slice(0, max);

/**
 * The actions of an answer, checked against the blocks the screen sent: [{tipo: "criar", bloco, nome, texto} |
 * {tipo: "acrescentar", bloco, nome, folha, titulo, texto}]. A block that is not there, a sheet number that is not
 * in it, an empty text or a repeated action are left out.
 */
export function parseChatActions(raw, context) {
  // com dois blocos do mesmo nome (o Diário de cada um), vale o aberto na tela, depois o da pessoa e o da casa
  const order = (b) => (b.aberto ? 0 : !b.dono ? 2 : fold(b.dono) === fold(context.eu) ? 1 : 3);
  const blocks = context.blocos.filter((x) => !x.arquivado).sort((a, b) => order(a) - order(b));
  const lines = Array.isArray(raw) ? raw : typeof raw === "string" ? raw.split(/\n(?=\s*(?:criar|acrescentar)\s*\|)/i) : [];
  const out = [];
  const seen = new Set();
  for (const line of lines) {
    const parts = String(line || "").split("|");
    const kind = fold(parts[0]);
    if (parts.length < 3) continue;
    // An archived block takes no sheets (as on screen and in the tools of the CorrerIA) until it comes back
    const b = findBlock(blocks, parts[1]);
    if (!b) continue;
    if (kind.startsWith("cri")) {
      const text = sheetText(parts.slice(2).join("|"));
      if (!text) continue;
      const k = `c|${b.id}|${fold(text)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push({ tipo: "criar", bloco: b.id, nome: b.nome, texto: text });
    } else if (kind.startsWith("acrescent")) {
      const n = parseInt(String(parts[2]).replace(/\D+/g, ""), 10);
      const f = b.folhas.find((x) => x.n === n);
      const text = sheetText(parts.slice(3).join("|"));
      if (!f || !text) continue;
      const k = `a|${b.id}|${n}|${fold(text)}`;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push({ tipo: "acrescentar", bloco: b.id, nome: b.nome, folha: n, titulo: f.inteiro || f.titulo, texto: text });
    }
  }
  return out;
}
