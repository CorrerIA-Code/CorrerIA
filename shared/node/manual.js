// FA-V01, «Como faço para…?»: a Conversa responde como usar o app com o que o manual dele (o DOCS.md) diz. Este arquivo é igual nos apps em
// Node da família; o dos apps em Python é o manual.py, com as mesmas contas.
//
// - como(texto): é uma pergunta de como usar? Só nela o manual vai junto: a conversa de todo dia não gasta nada a mais.
// - procurar(texto): os trechos do manual que falam disso, pelas palavras, sem IA e sem internet.
// - bloco(falas, ligado): o que entra no pedido à IA: os trechos, o que está ligado agora e as regras (curto, só o que está escrito).
// - resposta(pergunta, ligado): a ferramenta como_usar, para o CorrerIA e as outras IAs.
// - numbers, nos dois: uma função que diz os números de hoje das tabelas. O manual manda olhar em Tabelas, e a IA que responde precisa do número.
// - caminhos(resposta): os caminhos da tela que a resposta diz e que estão mesmo no manual: viram o botão Abrir (open-path.js).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
// na imagem, ao lado do server.js (o Dockerfile copia); no repositório, ao lado do config.yaml
export const ALL_PLACES = [path.join(HERE, "..", "DOCS.md"), path.join(HERE, "..", "..", "..", "DOCS.md")];
const CHUNK = 1100, EXCERPTS = 7, LETTERS = 6500, IS_ENABLED = 3000;
const BLANKS = new Set("a ao aos aplicativo app apps aqui as com como consigo da dar das de desligado desligar do dos dou e ela ele em essa esse esta estao estar este eu faco faz fazem fazer fica funciona inicio isso isto ja la ligar ligo mais me menos meu meus minha minhas modulo modulos muito na nao nas no nos o onde os ou para pode podem por posso pra quais qual quando que queria quero sao se sem ser serve sim so tela tem tenho ter the um uma usar uso ver voce".split(" "));
const EQUALS = { notificacao: "aviso", notificacoes: "aviso", notificar: "aviso", alerta: "aviso", alertas: "aviso", telefone: "celular", smartphone: "celular", excluir: "apagar", deletar: "apagar", remover: "apagar", eliminar: "apagar", alterar: "mudar", trocar: "mudar", modificar: "mudar", editar: "mudar", imagem: "foto", imagens: "foto", escuro: "tema", claro: "tema", imprimir: "pdf", criar: "nova", adicionar: "nova", cadastrar: "nova", por: "nova", colocar: "nova", novo: "nova", incluir: "nova" };
const ENDS = ["amentos", "imentos", "amento", "imento", "acoes", "icoes", "acao", "icao", "ando", "endo", "indo", "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida", "ar", "er", "ir", "ou", "ei", "iu", "am", "a", "o", "e", "i"];
const BEGINNING = ["Mais", "Configurações", "Integrações", "Opções", "Dados", "Aparência"];
const PATH = () => new RegExp(`\\*\\*((?:${BEGINNING.join("|")})\\s*›[^*\\n]{1,160})\\*\\*`, "g");
const APPS = ["ResolvIA", "CronologIA", "MemorIA", "GerencIA", "InventarIA", "EconomIA", "OdisseIA", "CorrerIA"];
// «como está a casa?» é uma pergunta dos dados; «como faço…», «onde ligo…» e «dá para…» são de como usar
const HOW = new RegExp("(?:(?:^|\\b(?:e|mas|saber|explica|explique|ensina|ensine|mostra|mostre|diz|diga|sei|tem|de|ver|entendi|lembro)\\s)como (?!(?:esta|estao|estamos|estou|ta|tao|vai|vao|vou|foi|foram|anda|andam|ficou|ficaram|era|eram|sao|e|assim|sempre|nunca|se)\\b)\\w+|(?:^|\\b(?:e|mas|saber|em|sei)\\s)onde (?:e que |eu |a gente |que )?(?:fica|ficam|vejo|ver|acho|encontro|lig\\w+|deslig\\w+|mud\\w+|troc\\w+|configur\\w+|coloc\\w+|ponho|por|cri\\w+|apag\\w+|escolh\\w+|ativ\\w+|clico|toco|cadastr\\w+|escrev\\w+|adicion\\w+|import\\w+|export\\w+)\\b|\\bda (?:pra|para) \\w+|\\b(?:tem|existe|teria|ha) (?:jeito|um jeito|uma forma|uma opcao|a opcao|opcao)\\b|\\b(?:pra|para) que serve|\\bo que (?:e|faz|significa) (?:o|a|os|as|esse|essa|este|esta) |\\bcade (?:o|a) |\\bnao (?:acho|encontro|consigo|sei) |\\be possivel |\\b(?:este|esse|o) (?:app|modulo) (?:faz|tem|consegue|avisa)|\\bpasso a passo|\\bmanual\\b)");

export const fold = (s) => String(s || "").normalize("NFD").toLowerCase().replace(/\p{Mn}/gu, "");

/** A palavra sem o fim: «avisar», «aviso» e «avisos» são a mesma. */
export function root(p) {
  p = EQUALS[p] || p;
  if (p.length > 4 && p.endsWith("s") && !p.endsWith("ss")) p = p.slice(0, -1);
  p = EQUALS[p] || p;
  for (const f of ENDS) if (p.endsWith(f) && p.length - f.length >= 3) return p.slice(0, -f.length).slice(0, 8);
  return p.slice(0, 8);
}

const tableNumbers = (found, numbers) => (numbers && fold(found).includes("tabela") ? `Os números de hoje, das tabelas que o manual cita: ${numbers()}` : "");
const words = (s) => (fold(s).match(/[a-z0-9]{2,}/g) || []).filter((p) => !BLANKS.has(p)).map(root);

export const how = (text) => HOW.test(`${fold(text).replace(/[^a-z0-9]+/g, " ").trim()} `);

const clean = (t) =>
  t
    .replace(/<img [^>]*>(?:&nbsp;|\s)*/g, "") // o ícone da seção
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/\s*\((?:desligad[oa]s? de início; |[^()]*; )?(?:a partir da |desde a )?\d+\.\d+\.\d+(?: ou mais nov[oa])?\)/g, (m) => (m.includes("desligad") ? " (desligado de início)" : ""))
    .replaceAll("`", "")
    .replace(/[ \t]+/g, " ")
    .trim();

/** Um texto comprido em pedaços de até PEDACO letras, no fim de uma linha ou de uma frase. */
function parts(t) {
  const out = [];
  let current = "";
  for (const f of t.split(/(?<=[.!?:;»]) (?=[A-ZÀ-Ú*«])|\n/)) {
    if (current && current.length + f.length + 1 > CHUNK) {
      out.push(current);
      current = "";
    }
    current = current && /^\s*([-*]|\d+\.) /.test(f) ? `${current}\n${f}` : `${current} ${f.trim()}`.trim();
  }
  return current ? [...out, current] : out;
}

/** «Configurações › Opções» e «Mais › Configurações › Opções» são o mesmo: [os nomes, do Mais em diante]. */
function filePath(c) {
  const ps = c.split("›").map((p) => p.replace(/^[ .:;,]+|[ .:;,]+$/g, "")).filter(Boolean);
  const vacant = ps.findIndex((p) => p.startsWith("(")); // «Mais › Listas › (a lista) › Prazos»: até a lista
  if (vacant > 0) ps.length = vacant;
  if (BEGINNING.slice(2).includes(ps[0])) ps.unshift(BEGINNING[1]);
  return ps[0] === BEGINNING[0] ? ps : [BEGINNING[0], ...ps];
}

/** [{titulo, texto, onde}]: o manual em trechos. onde: na seção que diz logo no começo em que tela ela fica, essa frase. */
export function separate(text) {
  const out = [];
  let titleList = [], blocks = [], code = false;
  const closes = () => {
    const title = titleList.slice(1).filter(Boolean).join(" › ") || titleList[0] || "";
    const texts = blocks.flatMap((b) => parts(clean(b.join("\n")))).filter((p) => p.trim());
    const where = (texts.slice(0, 3).flatMap((p) => p.split(/(?<=[.!?]) (?=[A-ZÀ-Ú*«])|\n/)).find((f) => PATH().test(f)) || "").trim();
    for (const p of texts) out.push({ titulo: title, texto: p, onde: p.includes(where) ? "" : where });
    blocks = [];
  };
  for (let row of String(text || "").split("\n")) {
    row = row.replace(/[\r ]+$/, "");
    if (row.trimStart().startsWith("```")) {
      code = !code;
      continue;
    }
    if (code || row.startsWith("<p ") || row.startsWith("<table")) continue; // as capturas e o índice são para quem lê na tela
    const h = /^(#{1,4})\s+(.*)/.exec(row.replace(/^<h1[^>]*>(.*)<\/h1>$/, "# $1")); // o título centralizado
    if (h) {
      closes();
      const n = h[1].length;
      titleList = [...titleList.slice(0, n - 1), ...Array(Math.max(0, n - 1 - titleList.length)).fill(""), clean(h[2])];
    } else if (!row.trim()) blocks.push([]);
    else if (/^([-*]|\d+\.) /.test(row) || !blocks.length) blocks.push([row]);
    else blocks.at(-1).push(row);
  }
  closes();
  return out;
}

export class Manual {
  constructor(name, places = ALL_PLACES) {
    Object.assign(this, { nome: name, lugares: places, _t: null });
  }

  trechos() {
    if (this._t) return this._t;
    this._t = [];
    for (const file of this.lugares) {
      let ts;
      try {
        ts = separate(fs.readFileSync(file, "utf8"));
      } catch {
        continue; // o próximo lugar
      }
      for (const t of ts) {
        t.p = new Map();
        t.h = new Set(words(t.titulo));
        const strong = [...t.texto.matchAll(/\*\*([^*]+)\*\*/g)].map((m) => m[1]).join(" ");
        for (const p of [...words(t.texto), ...words(strong)]) t.p.set(p, (t.p.get(p) || 0) + 1);
        t.n = [...t.p.values()].reduce((a, b) => a + b, 0) || 1;
      }
      this._t = ts;
      break;
    }
    return this._t;
  }

  /** Os trechos que falam do que se perguntou, do mais certo ao menos; [] quando nenhum fala. */
  procurar(text, howMany = EXCERPTS, letters = LETTERS) {
    const ts = this.trechos(), q = [...new Set(words(text))];
    if (!ts.length || !q.length) return [];
    const has = (t, p) => t.p.has(p) || t.h.has(p);
    const media = ts.reduce((s, t) => s + t.n, 0) / ts.length;
    const weight = q.map((p) => [p, ts.filter((t) => has(t, p)).length]).filter(([, c]) => c).map(([p, c]) => [p, Math.log(1 + (ts.length - c + 0.5) / (c + 0.5))]);
    const notesList = [];
    ts.forEach((t, i) => {
      let note = 0;
      for (const [p, w] of weight) {
        const v = t.p.get(p) || 0;
        note += w * ((v * 2.2) / (v + 1.2 * (0.3 + (0.7 * t.n) / media)) + (t.h.has(p) ? 1.2 : 0));
      }
      if (note > 0) notesList.push([note * (1 + 0.35 * (weight.filter(([p]) => has(t, p)).length - 1)), i, t]);
    });
    notesList.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
    const out = [];
    let total = 0;
    for (const [note, , t] of notesList.slice(0, howMany)) {
      if (out.length && (note < notesList[0][0] * 0.3 || total + t.texto.length > letters)) break;
      out.push(t);
      total += t.texto.length;
    }
    return out;
  }

  /** Todos os caminhos da tela que o manual escreve em negrito, dos mais compridos aos mais curtos: [[os nomes]]. O que fica em outro app
   *  («no EconomIA, em **Mais › …**», «ligado lá, em **…**») não entra: daqui não se abre. */
  knownItems() {
    const otherItems = APPS.filter((a) => a !== this.nome).join("|");
    const fromOutside = new RegExp(`(?:\\b(?:[Nn]o|[Dd]o)(?: app| módulo)? \\**(?:${otherItems})\\b(?!.{0,25}(?:aqui|ligad))[^.!?\\n›]{0,25}|\\b[Ll]á(?:,? (?:em|ligue|desligue|abra|vá em) | \\())$`);
    const seenItems = new Map();
    for (const t of this.trechos())
      for (const m of t.texto.matchAll(PATH())) {
        const ps = filePath(m[1]);
        if (fromOutside.test(t.texto.slice(Math.max(0, m.index - 80), m.index))) continue;
        const smaller = ps[1] === BEGINNING[1] ? 3 : 4; // quem escreve até a chave diz também o cartão dela e, nas Configurações, a aba
        for (let n = ps.length; n >= Math.min(ps.length, smaller); n--) {
          const part = ps.slice(0, n), k = fold(part.join("›"));
          if (!seenItems.has(k)) seenItems.set(k, part);
        }
      }
    return [...seenItems.values()].sort((a, b) => b.length - a.length || b.join("").length - a.join("").length);
  }

  /** Os caminhos da tela que a resposta diz e que estão no manual, na ordem da resposta: [[os nomes]]. */
  caminhos(response, howMany = 2) {
    const r = fold(String(response || "").replaceAll("**", "").replace(/\s*[›>→]\s*/g, "›")).trim().split(/\s+/).join(" ");
    const didFind = [];
    for (const ps of this.knownItems()) {
      const tab = ps.length > 2 && ps[1] === BEGINNING[1], target = fold((tab ? ps.slice(1) : ps).join("›"));
      const where = r.indexOf(target);
      if (ps.length === 3 && tab && r[where + target.length] === "›") continue; // vai além da aba, e o manual não conhece: pode ser de outro app
      if (where >= 0 && !didFind.some(([a, b]) => a <= where && where <= b)) didFind.push([where - 5, where + ps.join("›").length, ps]);
    }
    return didFind.sort((a, b) => a[0] - b[0]).slice(0, howMany).map(([, , ps]) => ps);
  }

  /** Os trechos, por seção, como a IA lê; "" quando o manual não fala disso. */
  texto(question) {
    const out = [];
    let title = null;
    for (const t of this.procurar(question)) {
      if (t.titulo !== title) {
        title = t.titulo;
        out.push(`[${title}]${t.onde ? `\n${t.onde}` : ""}`);
      }
      out.push(t.texto);
    }
    return out.join("\n");
  }

  /** O que entra no pedido à IA quando a última fala da pessoa pergunta como usar o app; "" nas outras. falas: as da pessoa, em ordem. */
  bloco(speeches, isEnabled = "", numbers = null) {
    const fs = (speeches || []).map((f) => String(f || ""));
    if (!fs.length || !how(fs.at(-1)) || !this.trechos().length) return "";
    const isShort = new Set(words(fs.at(-1))).size < 2 && fs.length > 1; // «e onde liga?»: vale também a pergunta de antes
    const didFind = this.texto(isShort ? fs.slice(-2).join(" ") : fs.at(-1));
    return [
      `A pessoa pode estar perguntando como usar o ${this.nome}. Se for isso, responda só com o que o manual do ${this.nome} diz, nos trechos abaixo:`,
      "- Em até 5 frases curtas: o que tocar, na ordem, com os nomes como estão no manual. Sem listas e sem negrito.",
      "- Diga o caminho da tela por inteiro, escrito igual ao manual (Mais › Configurações › …): dele sai o botão Abrir, embaixo da resposta.",
      "- Se a função está desligada, ou começa desligada, diga primeiro onde ela se liga.",
      `- Se os trechos não respondem, diga «Não achei isso no manual do ${this.nome}.» Não invente botão, tela nem opção.`,
      "Se a pergunta é sobre os dados da casa, responda pelos dados, sem o manual.",
      `Manual do ${this.nome}:\n${didFind || "(nenhum trecho fala disso)"}`,
      tableNumbers(didFind, numbers),
      isEnabled ? `O que está ligado agora: ${isEnabled.slice(0, IS_ENABLED)}` : "",
    ].filter(Boolean).join("\n");
  }

  /** O que a ferramenta como_usar diz de si. */
  descricao() {
    return `Como se faz uma coisa no ${this.nome}, pelo manual dele: o que tocar, em que tela fica e onde se liga. Use quando a pessoa pergunta como usar o ${this.nome} ou onde fica uma opção («como faço para…», «onde ligo…», «dá para…»), não para ver ou mudar dados da casa.`;
  }

  /** A ferramenta como_usar: o que o manual diz, as telas de que ele fala e as regras de responder. */
  resposta(question, isEnabled = "", numbers = null) {
    const didFind = this.texto(question);
    if (!didFind) return `O manual do ${this.nome} não fala disso. Diga que não achou no manual; não invente botão, tela nem opção.`;
    const screenList = this.caminhos(didFind, 8).map((ps) => ps.join(" › ")).join("; ");
    return [
      `O que o manual do ${this.nome} diz. Responda em até 5 frases curtas, só com isto e com o caminho da tela por inteiro; se estiver desligado, diga primeiro onde se liga:`,
      didFind,
      tableNumbers(didFind, numbers),
      screenList ? `Telas: ${screenList}` : "",
      isEnabled ? `O que está ligado agora: ${isEnabled.slice(0, IS_ENABLED)}` : "",
    ].filter(Boolean).join("\n");
  }
}
