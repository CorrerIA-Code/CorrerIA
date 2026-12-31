// Conversa com a IA (rootfs/app/ai/chat.js): what goes to the AI and what its actions may do.
import { test } from "node:test";
import assert from "node:assert/strict";
import { cleanChat, chatInstructions, parseChatActions, CHAT_STRUCTURE, FAMILY } from "../rootfs/app/ai/chat.js";
import { replyOf } from "../rootfs/app/shared/chat-text.js";

const ctx = () => ({
  tela: 'o bloco "Mercado", na folha 2 de 2',
  agora: 'manhã; o bloco do momento é "Mercado"',
  blocos: [
    { id: "ideias00001", nome: "Ideias soltas", categoria: "", abre: "", aberto: false, total: 1, folhas: [{ n: 1, titulo: "Viagem de férias", texto: "Viagem de férias\nPraia ou serra?", escrita: "2026-11-01" }] },
    { id: "mercado0001", nome: "Mercado", categoria: "Casa", abre: "abre manhã (05:00)", aberto: true, total: 2, folhas: [{ n: 1, titulo: "Lista da semana", texto: "Lista da semana\n- Arroz\n- Café", escrita: "2026-11-05" }, { n: 2, titulo: "Churrasco do Beto", texto: "Churrasco do Beto\nCarvão", escrita: "2026-11-07", horarios: "09:00" }] },
  ],
});

test("cleanChat: the whole conversation, the open block first, ids checked", () => {
  const raw = {
    messages: [{ role: "user", text: "oi" }, { role: "ia", text: "olá" }, { role: "sistema", text: "x" }, { role: "user", text: "  " }, ...Array.from({ length: 20 }, (_, i) => ({ role: "user", text: `m${i}` }))],
    context: { ...ctx(), blocos: [...ctx().blocos, { id: "!", nome: "Ruim" }, null] },
  };
  const c = cleanChat(raw);
  assert.equal(c.messages.length, 22);
  assert.equal(c.messages.at(-1).text, "m19");
  assert.deepEqual(c.context.blocos.map((b) => b.nome), ["Mercado", "Ideias soltas"]);
  assert.equal(c.context.blocos[0].folhas[1].horarios, "09:00");
  assert.equal(c.context.blocos[0].categoria, "Casa");
  assert.deepEqual(cleanChat(null), { messages: [], context: { tela: "", agora: "", eu: "", blocos: [], blocos_total: 0 } });
});

test("cleanChat: a budget of text (more for the open block)", () => {
  const long = "x".repeat(5000);
  const c = cleanChat({ messages: [], context: { blocos: [{ id: "abertoo001", nome: "A", aberto: true, folhas: [{ n: 1, titulo: "t", texto: long }] }, { id: "outrooo001", nome: "B", folhas: [{ n: 1, titulo: "t", texto: long }] }] } });
  assert.equal(c.context.blocos[0].folhas[0].texto.length, 2000);
  assert.equal(c.context.blocos[1].folhas[0].texto.length, 400);
  const many = cleanChat({ messages: [], context: { blocos: Array.from({ length: 80 }, (_, i) => ({ id: `bloco${String(i).padStart(5, "0")}`, nome: `B${i}`, folhas: Array.from({ length: 10 }, (_, k) => ({ n: k + 1, titulo: `F${k}`, texto: "y".repeat(400) })) })) } });
  assert.equal(many.context.blocos.length, 60);
  const sheets = many.context.blocos.reduce((n, b) => n + b.folhas.length, 0);
  const chars = many.context.blocos.reduce((n, b) => n + b.folhas.reduce((m, f) => m + f.texto.length, 0), 0);
  assert.ok(sheets <= 300 && chars <= 40000, `${sheets} sheets, ${chars} chars`);
});

test("chatInstructions: today, the screen, the blocks with their sheets and the conversation", () => {
  const c = cleanChat({ messages: [{ role: "user", text: "O que tem no mercado?" }], context: ctx() });
  const p = chatInstructions(c, new Date(2026, 10, 8, 9, 30));
  assert.match(p, /Hoje é domingo, 8 de novembro de 2026, 09:30 \(2026-11-08\)/);
  // Some AIs answered without the accents ("voce", "Alimentacao"): asked for them in words
  assert.match(p, /português do Brasil, com todos os acentos e o ç \(você, às, não, alimentação\)/);
  assert.match(CHAT_STRUCTURE.resposta.description, /com os acentos/);
  assert.match(p, /A pessoa está na tela: o bloco "Mercado", na folha 2 de 2\./);
  assert.match(p, /• Bloco "Mercado" \(categoria Casa\), abre manhã \(05:00\) — aberto na tela: 2 folhas/);
  assert.match(p, /- Folha 2: Churrasco do Beto \(escrita em 2026-11-07; aparece às 09:00\)\n {6}Carvão/);
  assert.match(p, /Pessoa: O que tem no mercado\?$/);
  assert.match(chatInstructions(cleanChat({ messages: [{ role: "user", text: "oi" }] })), /\(nenhum bloco\)/);
  // The context of the family (the same sentence in every app): the other apps and that it only sees this one
  const fam = chatInstructions(cleanChat({ messages: [{ role: "user", text: "oi" }] }));
  assert.ok(fam.includes(FAMILY) && fam.indexOf(FAMILY) < fam.indexOf("Hoje é"), "right after what the app is");
  for (const app of ["ResolvIA (listas de tarefas)", "CronologIA (agenda", "GerencIA (finanças", "InventarIA (inventário", "MemorIA (blocos", "EconomIA (lista de compras", "OdisseIA (filmes, séries", "CorrerIA (os módulos no WhatsApp"]) assert.ok(FAMILY.includes(app), app);
  assert.match(FAMILY, /Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar\.$/);
  // De quem é: whose the block is
  const owned = ctx();
  owned.blocos[0].dono = "Ana";
  assert.match(chatInstructions(cleanChat({ messages: [{ role: "user", text: "oi" }], context: owned })), /• Bloco "Ideias soltas" \(de Ana\): 1 folha/);
});

test("parseChatActions: criar and acrescentar, checked against the blocks", () => {
  const c = cleanChat({ messages: [], context: ctx() }).context;
  const acts = parseChatActions(
    [
      "criar | mercado | Lista do mês\\n- Sabão\\n- Detergente",
      "Criar | Ideias Soltas | Livros para ler | com barra",
      "acrescentar | Mercado | 2 | Pão de alho",
      "acrescentar | Mercado | folha 1 | - Feijão",
      "acrescentar | Mercado | 9 | não existe",
      "criar | Bloco que não existe | x",
      "criar | Mercado |   ",
      "apagar | Mercado | 1",
      "criar | mercado | Lista do mês\\n- Sabão\\n- Detergente",
      "lixo",
    ],
    c,
  );
  assert.deepEqual(acts, [
    { tipo: "criar", bloco: "mercado0001", nome: "Mercado", texto: "Lista do mês\n- Sabão\n- Detergente" },
    { tipo: "criar", bloco: "ideias00001", nome: "Ideias soltas", texto: "Livros para ler | com barra" },
    { tipo: "acrescentar", bloco: "mercado0001", nome: "Mercado", folha: 2, titulo: "Churrasco do Beto", texto: "Pão de alho" },
    { tipo: "acrescentar", bloco: "mercado0001", nome: "Mercado", folha: 1, titulo: "Lista da semana", texto: "- Feijão" },
  ]);
  // one string with several lines, the id of a block, all of them
  assert.equal(parseChatActions("criar | Mercado | a\ncriar | mercado0001 | b", c).length, 2);
  assert.equal(parseChatActions(Array.from({ length: 30 }, (_, i) => `criar | Mercado | item ${i}`), c).length, 30);
  assert.deepEqual(parseChatActions(null, c), []);
});

test("replyOf", () => {
  assert.equal(replyOf({ resposta: "  Oi  " }), "Oi");
  assert.equal(replyOf("texto"), "texto");
  assert.equal(replyOf({}), "");
  assert.equal(replyOf(null), "");
});

test("1.36.0: the open block first and only then the cut of the 60; the blocks and sheets left out are said", () => {
  const blocks = Array.from({ length: 70 }, (_, i) => ({ id: `bloco${String(i).padStart(5, "0")}`, nome: `B${i}`, total: 3, folhas: [{ n: 1, titulo: "F", texto: "F" }] }));
  blocks[65].aberto = true; // open on screen, beyond the 60th
  const c = cleanChat({ messages: [{ role: "user", text: "x" }], context: { blocos: blocks } });
  assert.equal(c.context.blocos.length, 60);
  assert.equal(c.context.blocos[0].nome, "B65", "the open one is in, first");
  assert.equal(c.context.blocos_total, 70);
  const p = chatInstructions(c, new Date(2026, 10, 8, 9, 30));
  assert.match(p, /• … e mais 10 blocos que não couberam aqui \(são 70 ao todo\)\./);
  assert.match(p, /  - … e mais 2 folhas, que não couberam aqui/);
  assert.doesNotMatch(chatInstructions(cleanChat({ messages: [{ role: "user", text: "x" }], context: ctx() }), new Date(2026, 10, 8, 9, 30)), /blocos que não couberam/);
});

test("1.37.0: who uses the app, the archived blocks (said so) and whose each block is", () => {
  const c = cleanChat({ messages: [{ role: "user", text: "x" }], context: { eu: "Beto", blocos: [
    { id: "pilates0001", nome: "Pilates", dono: "Ana", total: 1, folhas: [{ n: 1, titulo: "Aula", texto: "Aula" }] },
    { id: "velho000001", nome: "Viagem 2024", arquivado: true, total: 1, folhas: [{ n: 1, titulo: "Malas", texto: "Malas" }] },
  ] } });
  const p = chatInstructions(c, new Date(2026, 10, 8, 9, 30));
  assert.match(p, /Quem está usando o MemorIA agora: Beto\. "Você" é essa pessoa/);
  assert.match(p, /• Bloco "Pilates" \(de Ana\)/);
  assert.match(p, /• Bloco "Viagem 2024" \(arquivado\)/);
  assert.equal(c.context.blocos[1].arquivado, true);
  assert.match(p, /Um bloco arquivado não recebe folhas novas/);
  assert.deepEqual(parseChatActions(["criar | Viagem 2024 | Nova mala", "criar | Pilates | Aula de sexta"], c.context).map((a) => a.nome), ["Pilates"], "nothing written in an archived block");
});

// Com Usar categorias desligado, a Conversa não vê as categorias
test("1.105.0: cleanChat com as categorias desligadas: a IA não vê a categoria, nem a que a tela mandasse", async () => {
  const raw = { messages: [{ role: "user", text: "quais blocos?" }], context: ctx() };
  const c = cleanChat(raw, { categorias: false });
  assert.deepEqual(c.context.blocos.map((b) => b.categoria), ["", ""]);
  assert.doesNotMatch(chatInstructions(c, new Date(2026, 10, 8, 9, 0)), /categoria/);
  assert.match(chatInstructions(cleanChat(raw), new Date(2026, 10, 8, 9, 0)), /\(categoria Casa\)/);
  // a tela também não manda (frontend/src/screens/chat-panel.js) e o servidor passa a chave (server.js)
  const fs = await import("./_source.mjs");
  assert.match(fs.readFileSync(new URL("../frontend/src/screens/chat-panel.js", import.meta.url), "utf8"), /const cat = this\._catsOn\(\) \? this\._cat\(b\.category\) : null;/);
  const srv = fs.readFileSync(new URL("../rootfs/app/server.js", import.meta.url), "utf8");
  assert.equal(srv.match(/\{ categorias: !catsOff\(\) \}\)/g).length, 2, "as duas rotas da Conversa");
});

test("uma folha de um parágrafo só: a IA lê o parágrafo, e o Acrescentar acha a folha pela primeira linha inteira", () => {
  const line = `Dieta da Ana | de manhã, fruta e iogurte; ${"no almoço, arroz, feijão e salada; ".repeat(5)}à noite, sopa de abóbora`;
  const sheet = { n: 1, titulo: line, texto: line };
  const c = cleanChat({ messages: [{ role: "user", text: "O que a Ana janta?" }], context: { blocos: [{ id: "saude00001", nome: "Saúde", aberto: true, total: 1, folhas: [sheet] }] } });
  assert.equal(c.context.blocos[0].folhas[0].titulo.length, 120);
  assert.match(chatInstructions(c), /à noite, sopa de abóbora/);
  assert.equal(parseChatActions(["acrescentar | Saúde | 1 | Água o dia todo"], c.context)[0].titulo, line);
  const short = cleanChat({ messages: [], context: ctx() }).context.blocos[0].folhas[0];
  assert.ok(!("inteiro" in short));
});

test("um texto comprido vai inteiro para a folha", () => {
  const long = `Ata da reunião\n${"O síndico explicou a obra do telhado. ".repeat(700)}Fim.`;
  const c = cleanChat({ messages: [], context: ctx() }).context;
  assert.equal(parseChatActions([`criar | Mercado | ${long}`], c)[0].texto, long);
});

test("dois blocos com o mesmo nome: o aberto na tela, depois o de quem pede e o da casa", () => {
  const diary = (id, more) => ({ id, nome: "Diário", total: 0, folhas: [], ...more });
  const target = (eu, ...blocos) => parseChatActions(["criar | diário | Hoje choveu"], cleanChat({ messages: [], context: { eu, blocos } }).context)[0].bloco;
  const [beto, ana, house] = [diary("diariobeto", { dono: "Beto" }), diary("diarioana1", { dono: "Ana" }), diary("diariocasa")];
  assert.equal(target("Ana", beto, house, ana), "diarioana1");
  assert.equal(target("Carla", beto, house, ana), "diariocasa");
  assert.equal(target("Ana", { ...beto, aberto: true }, house, ana), "diariobeto");
  const both = cleanChat({ messages: [{ role: "user", text: "oi" }], context: { eu: "Ana", blocos: [ana, beto] } });
  assert.equal(parseChatActions(["criar | Diário (de Beto) | Hoje choveu"], both.context)[0].bloco, "diariobeto");
  assert.match(chatInstructions(both), /dois blocos têm o mesmo nome, escreva nas acoes também de quem é/);
  assert.doesNotMatch(chatInstructions(cleanChat({ messages: [{ role: "user", text: "oi" }], context: ctx() })), /mesmo nome/);
});
