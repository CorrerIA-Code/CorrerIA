// Turns a pasted message or photos of handwritten/printed pages into the text of a notebook page. Like the other apps (InventarIA, GerencIA,
// EconomIA), it only uses the AI configured in Home Assistant (ai_task.generate_data) and keeps no API key: the person picks which AI in Mais >
// Configurações > Integrações. Or the Claude or the Gemini of the CorrerIA (the keys stay there; shared/correria.js), in the same selects.
import { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions, replyOf } from "./chat.js";
import { cleanFiles } from "../shared/ai-attachments.js";
import { diaCerto, horaCerta } from "./conversation-page.js";
import { AiBase, coded, comLembrancas, SO_MATERIAL, soMaterial } from "../shared/ai-base.js";

export { comLembrancas, SO_MATERIAL, soMaterial };

// O task_name que vai ao Home Assistant e ao CorrerIA é «MemorIA: » e o nome do tipo no Uso da IA, o mesmo do frontend/src/helpers/usage-names.js (o
// teste confere). O CorrerIA agrupa o custo por ele e corta depois de 40 letras.
export const TAREFAS = {
  mensagem: "Ler mensagem colada",
  fotos: "Ler fotos e PDF",
  voz: "Passar a fala para texto",
  conversa: "Conversa por chat",
  gravada: "Escrever a conversa gravada", // pelo Gemini do CorrerIA (data/recordings.js)
  resumo: "Resumir a conversa gravada",
  receita: "Ler receita de um site", // Só no site que não entrega a receita pronta (services/recipe.js)
  olhar: "Descrever foto da folha", // Para o Procurar (ai/look-at-photos.js)
};
export const tarefa = (kind) => `MemorIA: ${TAREFAS[kind] || TAREFAS.mensagem}`;

// A mensagem que a IA lê de uma vez. Acima disto não vai: antes ia só o começo, e o fim da mensagem sumia da folha
const MAX_MENSAGEM = 20000;
export const ENTITY_RE = /^ai_task\.[a-z0-9_]+$/;

const STRUCTURE = {
  text: {
    description: "O texto da anotação, com quebras de linha.",
    required: true,
    selector: { text: { multiline: true } },
  },
};

function instructions({ text, images }) {
  if (images) {
    return [
      `Transcreva ${images > 1 ? "estas fotos de páginas" : "esta foto de uma página"} de caderno ou anotação (pode ser manuscrita, impressa ou um print).`,
      "Regras:",
      "- Copie o texto fielmente, em português do Brasil, na ordem em que aparece. Corrija só erros óbvios de leitura.",
      "- Mantenha as quebras de linha, listas e tópicos. Use \"- \" para itens de lista.",
      "- Se houver várias páginas, junte tudo na ordem, separando as páginas por uma linha em branco.",
      "- Não resuma, não comente e não invente nada. Se não houver texto legível, devolva o texto vazio.",
    ].join("\n");
  }
  return [
    "Transforme a mensagem abaixo numa anotação limpa de caderno, em português do Brasil.",
    "Regras:",
    "- Comece com uma primeira linha curta que sirva de título.",
    "- Mantenha todo o conteúdo útil, na ordem. Use \"- \" para listas.",
    "- Tire horários e nomes de quem mandou a mensagem, saudações e assinaturas.",
    "- Não invente nada.",
    `\nMensagem:\n"""\n${text}\n"""`,
  ].join("\n");
}

// A conversa gravada (data/recordings.js). As linhas com «|» são o jeito da família de pedir uma lista a qualquer IA
const GRAVADA = {
  titulo: { description: "O assunto e com quem foi, em até 8 palavras, sem data. Ex.: Consulta da Ana com a pediatra", required: true, selector: { text: {} } },
  resumo: { description: 'De 2 a 8 linhas, cada uma começando com "- ".', required: true, selector: { text: { multiline: true } } },
  vozes: { description: 'Uma linha para cada voz de cada parte: "parte | voz | nome". Ex.: 1 | 0 | Médica', required: true, selector: { text: { multiple: true } } },
  fazer: { description: 'Uma linha para cada coisa a fazer: "o que fazer | AAAA-MM-DD | HH:MM", com o dia e a hora vazios quando ninguém disse.', required: false, selector: { text: { multiple: true } } },
};
const SEMANA = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];

function pedidoGravada(texto, em) {
  const dia = `${em.getFullYear()}-${String(em.getMonth() + 1).padStart(2, "0")}-${String(em.getDate()).padStart(2, "0")}`;
  return [
    "Abaixo está uma conversa gravada por alguém da casa: uma consulta, uma reunião, uma aula. Um programa escreveu o que ouviu e separou as vozes. O número de uma voz só vale dentro da parte dela: a Voz 0 da parte 2 pode ser outra pessoa.",
    `A conversa foi gravada em ${SEMANA[em.getDay()]}, ${dia}.`,
    "Regras:",
    "- Escreva em português do Brasil, com palavras simples.",
    "- resumo: o que foi decidido, explicado ou receitado. Copie números, doses, nomes e prazos como foram ditos.",
    "- vozes: diga quem é cada voz pelo nome, se alguém o disse na conversa; senão, pelo papel (Médica, Professor, Síndica). A mesma pessoa tem o mesmo nome em todas as partes. Sem pista, use Pessoa 1, Pessoa 2.",
    "- fazer: só o que alguém pediu, receitou ou combinou, uma linha curta para cada coisa, começando pelo verbo. O dia, só se foi dito ou se dá para contar da data da gravação («volte em 15 dias»).",
    "- Não invente nada. O que não ficou claro, diga que não ficou claro.",
    `\nConversa:\n"""\n${texto}\n"""`,
  ].join("\n");
}

// O que há numa foto de uma folha, para o Procurar achar (ai/look-at-photos.js)
const OLHAR = {
  ha: { description: "O que a foto mostra, em até 20 palavras. Ex.: Quadro de luz aberto, com os nomes dos disjuntores", required: true, selector: { text: {} } },
  escrito: { description: "As palavras que aparecem na foto, separadas por vírgula. Vazio se não há nenhuma.", required: false, selector: { text: { multiline: true } } },
};
const PEDIDO_OLHAR = [
  "Esta foto está numa anotação da casa. Escreva o que alguém procuraria para achar a foto depois.",
  "Regras:",
  "- Escreva em português do Brasil, com palavras do dia a dia.",
  "- ha: a coisa principal, a marca e o modelo, se der para ler, e o lugar, se der para ver.",
  "- escrito: copie nomes, títulos e etiquetas como estão, até 60 palavras. Uma página escrita: só o título e os assuntos.",
  "- Nunca copie senha, código de acesso nem número de cartão, conta ou documento.",
  "- Não diga quem são as pessoas: escreva «uma criança», «duas pessoas».",
  "- Não invente. O que não dá para ver bem fica de fora.",
].join("\n");

// A receita de uma página que não a leva arrumada (services/recipe.js)
const RECEITA = {
  titulo: { description: "O nome da receita. Ex.: Bolo de cenoura", required: true, selector: { text: {} } },
  rende: { description: "Quanto rende, se a página diz. Ex.: 8 porções", required: false, selector: { text: {} } },
  tempo: { description: "Quanto tempo leva, se a página diz. Ex.: 1 h 30 min", required: false, selector: { text: {} } },
  ingredientes: { description: "Um ingrediente por linha, com a quantidade, como na página. Vazio se a página não é de uma receita.", required: false, selector: { text: { multiple: true } } },
  passos: { description: "O modo de preparo, um passo por linha, sem número.", required: false, selector: { text: { multiple: true } } },
};
const pedidoReceita = ({ titulo, texto }) =>
  [
    "Abaixo está o texto de uma página da internet. Separe dela só a receita.",
    "Regras:",
    "- Copie os ingredientes, as quantidades e os passos como estão na página. Não invente, não complete e não mude as medidas.",
    "- Deixe de fora propaganda, comentários, dicas de outras receitas e a história de quem escreveu.",
    "- Se a página tem mais de uma receita, fique com a do título.",
    "- Se não há uma receita, deixe os ingredientes vazios.",
    `\nTítulo da página: ${titulo}`,
    `\nTexto da página:\n"""\n${texto}\n"""`,
  ].join("\n");

const linhasDe = (v) => (Array.isArray(v) ? v : typeof v === "string" ? v.split("\n") : []).filter((x) => typeof x === "string").map((x) => x.split("|").map((c) => c.replace(/\s+/g, " ").trim()));
const semTopico = (t) => t.replace(/^(?:[-*•☐]|\d+[.)])\s*/, "").replace(/\*\*/g, "").trim();

/** O que a IA disse da conversa, conferido: {titulo, resumo, nomes: {"1|0": "Médica"}, fazer: [{texto, data, hora}]}. */
export function lerGravada(d) {
  const o = d && typeof d === "object" ? d : {};
  const titulo = String(o.titulo || "").replace(/\*\*/g, "").replace(/\s+/g, " ").trim().slice(0, 100);
  const resumo = String(o.resumo || "").replace(/\r/g, "").split("\n").map(semTopico).filter(Boolean).slice(0, 20).map((l) => `- ${l}`).join("\n").slice(0, 5000);
  if (!titulo || !resumo) throw coded("formato", "A IA não resumiu a conversa. Tente de novo.");
  const nomes = {};
  for (const [parte, voz, nome] of linhasDe(o.vozes)) {
    const [p, z] = [/\d+/.exec(parte || ""), /\d+/.exec(voz || "")];
    if (p && z && nome) nomes[`${+p[0]}|${+z[0]}`] = nome.replace(/[*:]/g, "").trim().slice(0, 40);
  }
  const fazer = linhasDe(o.fazer).map(([texto, data, hora]) => ({ texto: semTopico(texto || "").slice(0, 200), data: diaCerto(data) ? data : "", hora: diaCerto(data) && horaCerta(hora) ? hora : "" })).filter((x) => x.texto).slice(0, 40);
  return { titulo, resumo, nomes, fazer };
}

export function cleanText(raw) {
  let t = raw;
  if (t && typeof t === "object") t = t.text || t.body || t.content || "";
  if (Array.isArray(t)) t = t.join("\n");
  if (typeof t !== "string") return "";
  return t.replace(/\r\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim(); // inteiro: o que não cabe numa folha segue na outra
}

export class AI extends AiBase {
  constructor(mais) {
    super({ ...mais, app: { nome: "MemorIA", chave: "memoria" }, tarefa, conversa: { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions, replyOf } });
  }

  /** O uso é contado no servidor (countAi). */
  _conversaMais(entity, uso) {
    return { entity: entity.id, ...(uso ? { uso } : {}) };
  }

  /** Um pedido e o que faz dele o que o app devolve, com quem respondeu e o uso. */
  _le(entity, kind, prompt, structure, ler, files = []) {
    return this._pedido({ entity, kind, prompt, structure, files }, (data, uso) => ({ ...ler(data), provider: entity.name, ...this._conversaMais(entity, uso) }));
  }

  async extract({ text, images }) {
    // conferidas como as da Conversa: um arquivo que não é foto nem PDF é recusado (400), e não vai à IA (502)
    images = cleanFiles(Array.isArray(images) ? images.slice(0, 6) : []);
    text = typeof text === "string" ? text.trim() : "";
    if (!text && !images.length) return { text: "", provider: null };
    if (!images.length && text.length > MAX_MENSAGEM) throw coded("grande", "Mensagem grande demais para a IA. Ela fica como veio.");
    const entity = await this._para(images.length);
    return this._le(entity, images.length ? "fotos" : "mensagem", soMaterial(instructions({ text, images: images.length })), STRUCTURE, (d) => ({ text: cleanText(d) }), images);
  }

  /** A conversa gravada (data/recordings.js) -> {titulo, resumo, nomes, fazer, provider, entity, uso?}. */
  async gravada(texto, em) {
    const entity = await this._para();
    return this._pedido({ entity, kind: "resumo", prompt: pedidoGravada(texto, em), structure: GRAVADA }, (d, uso) => ({ ...lerGravada(d), ...this._conversaMais(entity, uso) }));
  }

  /** A receita do texto de uma página -> {dados: {titulo, rende, tempo, ingredientes, passos}, provider, entity, uso?}. */
  async receita(pagina) {
    return this._le(await this._para(), "receita", pedidoReceita(pagina), RECEITA, (dados) => ({ dados }));
  }

  /** O que há numa foto (os bytes de um JPEG) -> {texto, provider, entity, uso?}. */
  async olhar(foto) {
    const linha = (x) => String(x || "").replace(/\s+/g, " ").trim();
    const ler = (data) => {
      const [ha, escrito] = [linha(data && data.ha), linha(data && data.escrito)];
      if (!ha && !escrito) throw coded("formato", "A IA não disse o que há na foto.");
      return { texto: [ha.replace(/[.\s]+$/, ""), escrito && `Escrito: ${escrito}`].filter(Boolean).join(". ") };
    };
    return this._le(await this._para(1), "olhar", PEDIDO_OLHAR, OLHAR, ler, cleanFiles([{ mime: "image/jpeg", data: foto.toString("base64") }]));
  }
}
