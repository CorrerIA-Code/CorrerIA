// Turns a pasted message or photos of handwritten/printed pages into the text of a notebook page. Like the other apps (InventarIA, GerencIA,
// EconomIA), it only uses the AI configured in Home Assistant (ai_task.generate_data) and keeps no API key: the person picks which AI in Mais >
// Configurações > Integrações. Or the Claude or the Gemini of the CorrerIA (the keys stay there; shared/correria.js), in the same selects.
import { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions } from "./chat.js";
import { cleanFiles } from "../shared/ai-attachments.js";
import { validDay, rightTime } from "./conversation-page.js";
import { AiBase, coded, withMemories, MATERIAL_ONLY, materialOnly } from "../shared/ai-base.js";
import { replyOf } from "../shared/chat-text.js";
import { NAME } from "../shared/text-sizes.js";
import { readInParts } from "../shared/reading-parts.js";

export { withMemories, MATERIAL_ONLY, materialOnly };

// O task_name que vai ao Home Assistant e ao CorrerIA é «MemorIA: » e o nome do tipo no Uso da IA, o mesmo do frontend/src/helpers/usage-names.js (o
// teste confere). O CorrerIA agrupa o custo por ele e corta depois de 40 letras.
export const TASKS = {
  mensagem: "Ler mensagem colada",
  fotos: "Ler fotos e PDF",
  voz: "Passar a fala para texto",
  conversa: "Conversa por chat",
  gravada: "Escrever a conversa gravada", // pelo Gemini do CorrerIA (data/recordings.js)
  resumo: "Resumir a conversa gravada",
  receita: "Ler receita de um site", // Só no site que não entrega a receita pronta (services/recipe.js)
  olhar: "Descrever foto da folha", // Para o Procurar (ai/look-at-photos.js)
};
export const task = (kind) => `MemorIA: ${TASKS[kind] || TASKS.mensagem}`;

// A mensagem que a IA lê de uma vez. Acima disto não vai: antes ia só o começo, e o fim da mensagem sumia da folha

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
      ...(text ? [`\nO que a pessoa disse ao mandar (siga, se disser o que copiar):\n"""\n${text}\n"""`] : []),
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
const WRITTEN_ONE = {
  titulo: { description: "O assunto e com quem foi, em até 8 palavras, sem data. Ex.: Consulta da Ana com a pediatra", required: true, selector: { text: {} } },
  resumo: { description: 'De 2 a 8 linhas, cada uma começando com "- ".', required: true, selector: { text: { multiline: true } } },
  vozes: { description: 'Uma linha para cada voz de cada parte: "parte | voz | nome". Ex.: 1 | 0 | Médica', required: true, selector: { text: { multiple: true } } },
  fazer: { description: 'Uma linha para cada coisa a fazer: "o que fazer | AAAA-MM-DD | HH:MM", com o dia e a hora vazios quando ninguém disse.', required: false, selector: { text: { multiple: true } } },
};
const WEEK = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];

function recordedRequest(text, at) {
  const day = `${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, "0")}-${String(at.getDate()).padStart(2, "0")}`;
  return [
    "Abaixo está uma conversa gravada por alguém da casa: uma consulta, uma reunião, uma aula. Um programa escreveu o que ouviu e separou as vozes. O número de uma voz só vale dentro da parte dela: a Voz 0 da parte 2 pode ser outra pessoa.",
    `A conversa foi gravada em ${WEEK[at.getDay()]}, ${day}.`,
    "Regras:",
    "- Escreva em português do Brasil, com palavras simples.",
    "- resumo: o que foi decidido, explicado ou receitado. Copie números, doses, nomes e prazos como foram ditos.",
    "- vozes: diga quem é cada voz pelo nome, se alguém o disse na conversa; senão, pelo papel (Médica, Professor, Síndica). A mesma pessoa tem o mesmo nome em todas as partes. Sem pista, use Pessoa 1, Pessoa 2.",
    "- fazer: só o que alguém pediu, receitou ou combinou, uma linha curta para cada coisa, começando pelo verbo. O dia, só se foi dito ou se dá para contar da data da gravação («volte em 15 dias»).",
    "- Não invente nada. O que não ficou claro, diga que não ficou claro.",
    `\nConversa:\n"""\n${text}\n"""`,
  ].join("\n");
}

// O que há numa foto de uma folha, para o Procurar achar (ai/look-at-photos.js)
const LOOK_AT = {
  ha: { description: "O que a foto mostra, em até 20 palavras. Ex.: Quadro de luz aberto, com os nomes dos disjuntores", required: true, selector: { text: {} } },
  escrito: { description: "As palavras que aparecem na foto, separadas por vírgula. Vazio se não há nenhuma.", required: false, selector: { text: { multiline: true } } },
};
const LOOK_REQUEST = [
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
const RECIPE = {
  titulo: { description: "O nome da receita. Ex.: Bolo de cenoura", required: true, selector: { text: {} } },
  rende: { description: "Quanto rende, se a página diz. Ex.: 8 porções", required: false, selector: { text: {} } },
  tempo: { description: "Quanto tempo leva, se a página diz. Ex.: 1 h 30 min", required: false, selector: { text: {} } },
  ingredientes: { description: "Um ingrediente por linha, com a quantidade, como na página. Vazio se a página não é de uma receita.", required: false, selector: { text: { multiple: true } } },
  passos: { description: "O modo de preparo, um passo por linha, sem número.", required: false, selector: { text: { multiple: true } } },
};
const recipeRequest = ({ titulo: title, texto: text }) =>
  [
    "Abaixo está o texto de uma página da internet. Separe dela só a receita.",
    "Regras:",
    "- Copie os ingredientes, as quantidades e os passos como estão na página. Não invente, não complete e não mude as medidas.",
    "- Deixe de fora propaganda, comentários, dicas de outras receitas e a história de quem escreveu.",
    "- Se a página tem mais de uma receita, fique com a do título.",
    "- Se não há uma receita, deixe os ingredientes vazios.",
    `\nTítulo da página: ${title}`,
    `\nTexto da página:\n"""\n${text}\n"""`,
  ].join("\n");

const rowsOf = (v) => (Array.isArray(v) ? v : typeof v === "string" ? v.split("\n") : []).filter((x) => typeof x === "string").map((x) => x.split("|").map((c) => c.replace(/\s+/g, " ").trim()));
const noTopic = (t) => t.replace(/^(?:[-*•☐]|\d+[.)](?!\d))\s*/, "").replace(/\*\*/g, "").trim();

/** O que a IA disse da conversa, conferido: {titulo, resumo, nomes: {"1|0": "Médica"}, fazer: [{texto, data, hora}]}. */
export function readSaved(d) {
  const o = d && typeof d === "object" ? d : {};
  const title = String(o.titulo || "").replace(/\*\*/g, "").replace(/\s+/g, " ").trim().slice(0, NAME);
  const summary = String(o.resumo || "").replace(/\r/g, "").split("\n").map(noTopic).filter(Boolean).map((l) => `- ${l}`).join("\n");
  if (!title || !summary) throw coded("formato", "A IA não resumiu a conversa. Tente de novo.");
  const names = {};
  for (const [part, speechVoice, name] of rowsOf(o.vozes)) {
    const [p, z] = [/\d+/.exec(part || ""), /\d+/.exec(speechVoice || "")];
    if (p && z && name) names[`${+p[0]}|${+z[0]}`] = name.replace(/[*:]/g, "").trim().slice(0, NAME);
  }
  const make = rowsOf(o.fazer).map(([text, data, time]) => ({ texto: noTopic(text || ""), data: validDay(data) ? data : "", hora: validDay(data) && rightTime(time) ? time : "" })).filter((x) => x.texto);
  return { titulo: title, resumo: summary, nomes: names, fazer: make };
}

export function cleanText(raw) {
  let t = raw;
  if (t && typeof t === "object") t = t.text || t.body || t.content || "";
  if (Array.isArray(t)) t = t.join("\n");
  if (typeof t !== "string") return "";
  return t.replace(/\r\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim(); // inteiro: o que não cabe numa folha segue na outra
}

export class AI extends AiBase {
  constructor(more) {
    super({ ...more, app: { nome: "MemorIA", chave: "memoria" }, tarefa: task, conversa: { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions, replyOf: replyOf } });
  }

  /** O uso é contado no servidor (countAi). */
  _moreConversation(entity, usage) {
    return { entity: entity.id, ...(usage ? { uso: usage } : {}) };
  }

  /** Um pedido e o que faz dele o que o app devolve, com quem respondeu e o uso. */
  _read(entity, kind, prompt, structure, read, files = []) {
    return this._request({ entity, kind, prompt, structure, files }, (data, usage) => ({ ...read(data), provider: entity.name, ...this._moreConversation(entity, usage) }));
  }

  async extract({ text, images }) {
    // conferidas como as da Conversa: um arquivo que não é foto nem PDF é recusado (400), e não vai à IA (502)
    images = cleanFiles(images);
    text = typeof text === "string" ? text.trim() : "";
    if (!text && !images.length) return { text: "", provider: null };
    const entity = await this._para(images.length);
    const kind = images.length ? "fotos" : "mensagem";
    const got = await readInParts({ texto: text, fotos: images }, ({ texto: part, fotos: photos }) =>
      this._read(entity, kind, materialOnly(instructions({ text: part, images: photos.length })), STRUCTURE, (d) => ({ text: cleanText(d) }), photos), { linhas: Infinity });
    return {
      ...got.partes[0], text: got.partes.map((p) => p.text).filter(Boolean).join("\n\n"), ...(got.partes.length > 1 ? { partes: got.partes.map((p) => ({ letras: p.text.length, uso: p.uso })) } : {}),
      ...(got.resto ? { resto: got.resto } : {}), ...(got.fotosResto ? { fotos_resto: got.fotosResto } : {}),
    };
  }

  /** A conversa gravada (data/recordings.js) -> {titulo, resumo, nomes, fazer, provider, entity, uso?}. */
  async gravada(text, at) {
    const entity = await this._para();
    return this._request({ entity, kind: "resumo", prompt: recordedRequest(text, at), structure: WRITTEN_ONE }, (d, usage) => ({ ...readSaved(d), ...this._moreConversation(entity, usage) }));
  }

  /** A receita do texto de uma página -> {dados: {titulo, rende, tempo, ingredientes, passos}, provider, entity, uso?}. */
  async receita(page) {
    return this._read(await this._para(), "receita", recipeRequest(page), RECIPE, (data) => ({ dados: data }));
  }

  /** O que há numa foto (os bytes de um JPEG) -> {texto, provider, entity, uso?}. */
  async olhar(photo) {
    const row = (x) => String(x || "").replace(/\s+/g, " ").trim();
    const read = (data) => {
      const [ha, writtenText] = [row(data && data.ha), row(data && data.escrito)];
      if (!ha && !writtenText) throw coded("formato", "A IA não disse o que há na foto.");
      return { texto: [ha.replace(/[.\s]+$/, ""), writtenText && `Escrito: ${writtenText}`].filter(Boolean).join(". ") };
    };
    return this._read(await this._para(1), "olhar", LOOK_REQUEST, LOOK_AT, read, cleanFiles([{ mime: "image/jpeg", data: photo.toString("base64") }]));
  }
}
