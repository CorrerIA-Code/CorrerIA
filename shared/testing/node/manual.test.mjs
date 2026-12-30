// «Como faço para…?»: o lib/manual.js, igual nos apps em Node, com um manual de mentira e com o de verdade deste app: a pergunta
// de como usar, a busca pelas palavras, os caminhos da tela e o que vai no pedido à IA.
import { test, describe } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
path.basename(path.resolve(ROOT));
const { Manual, how, separate, root, fold } = await import("../rootfs/app/shared/manual.js");

const DOC = `# O app

Este app cuida da casa.

## Avisos

Em **Configurações › Opções › Avisos**, ligue **Avisar no celular** (desligado de início; 1.20.0). Veja [o site](https://site.exemplo).

- **Horário**: a hora em que o aviso chega.
- Cada pessoa recebe no celular dela,
  o que está ligado a ela.

\`\`\`yaml
aviso: nada disto entra
\`\`\`

### Tocar alto

O aviso toca alto, como um despertador. Abra **Mais › Família** e toque na pessoa.

## Lista de compras

No EconomIA, em **Mais › Configurações › Opções › Listas**, escolha a lista. Ligado lá, em **Mais › Lojas**.

1. Toque em **Pôr na lista**.
2. Escolha a quantidade.

## Comprido

${"Uma frase sobre a varanda e o jardim da casa. ".repeat(60)}
`;
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "manual-"));
const file = path.join(folder, "DOCS.md");
fs.writeFileSync(file, DOC);
const m = new Manual("CronologIA", [path.join(folder, "nada.md"), file]);

test("a pergunta de como usar, e a que é dos dados da casa", () => {
  for (const q of ["Como faço para avisar o remédio?", "onde ligo isso?", "dá pra tirar foto?", "Tem como dividir?", "e como apago?", "cadê o botão?", "para que serve o placar?", "não acho a lista"]) assert.ok(how(q), q);
  for (const q of ["Como está a casa hoje?", "como foi a semana?", "O que está atrasado?", "Quanto gastei?", "Põe leite na lista", "onde está a furadeira?", "", null]) assert.ok(!how(q), String(q));
});

test("as palavras sem o fim: aviso, avisar e avisos são uma só", () => {
  assert.equal(new Set(["aviso", "avisar", "avisos", "notificacao", "alerta"].map(root)).size, 1);
  assert.equal(root("mercado"), root("mercados"));
  assert.equal(root("por"), root("adicionar"));
  assert.equal(root("luz"), "luz");
  assert.equal(fold("Configurações"), "configuracoes");
});

describe("o manual em trechos", () => {
  test("a seção, o texto sem o link e sem a versão, sem o código, e em que tela ela fica", () => {
    const ts = separate(DOC);
    const notice = ts.find((t) => t.texto.startsWith("Em **Configurações"));
    assert.equal(notice.titulo, "Avisos");
    assert.equal(notice.texto, "Em **Configurações › Opções › Avisos**, ligue **Avisar no celular** (desligado de início). Veja o site.");
    assert.equal(notice.onde, "");
    assert.match(ts.find((t) => t.texto.includes("Horário")).onde, /^Em \*\*Configurações › Opções › Avisos/);
    assert.ok(ts.some((t) => t.texto === "- Cada pessoa recebe no celular dela, o que está ligado a ela."));
    assert.ok(ts.some((t) => t.titulo === "Avisos › Tocar alto"));
    assert.ok(!ts.some((t) => t.texto.includes("yaml") || t.texto.includes("nada disto")));
    const long = ts.filter((t) => t.titulo === "Comprido");
    assert.ok(long.length >= 3 && long.every((t) => t.texto.length <= 1100));
    assert.deepEqual(separate(""), []);
    assert.equal(separate("### Só isto\n\nTexto.")[0].titulo, "Só isto");
    assert.equal(separate('<h1 align="center">GerencIA</h1>\n\nTexto.')[0].titulo, "GerencIA", "o título centralizado");
  });
  test("acha pelas palavras, o mais certo primeiro; nada quando o manual não fala disso", () => {
    assert.equal(m.procurar("como recebo uma notificação no telefone?")[0].titulo, "Avisos");
    assert.equal(m.procurar("como faço tocar alto?")[0].titulo, "Avisos › Tocar alto");
    assert.deepEqual(m.procurar("submarino nuclear"), []);
    assert.deepEqual(m.procurar("como?"), []);
    assert.equal(m.procurar("a varanda e o jardim", 7, 1200).length, 1, "não passa do tamanho");
    assert.deepEqual(new Manual("ResolvIA", [path.join(folder, "nada.md")]).procurar("aviso"), [], "sem o arquivo, nada");
  });
});

test("os caminhos da tela: só os do manual, na ordem da resposta, sem os de outro app", () => {
  assert.deepEqual(m.knownItems(), [["Mais", "Configurações", "Opções", "Avisos"], ["Mais", "Configurações", "Opções"], ["Mais", "Família"]]);
  assert.deepEqual(m.caminhos("Abra **Mais › Família**. Antes, ligue em Configurações > Opções > Avisos."), [["Mais", "Família"], ["Mais", "Configurações", "Opções", "Avisos"]]);
  assert.deepEqual(m.caminhos("Abra Mais › Família", 0), []);
  assert.deepEqual(m.caminhos("Toque em Mais › Foguetes."), []);
  assert.deepEqual(m.caminhos(null), []);
  // o manual escreve até a chave: a resposta que para no cartão dela também abre
  const background = path.join(folder, "fundo.md");
  fs.writeFileSync(background, "# App\n\n## Receita\n\nLigue em **Mais › Configurações › Opções › Nova folha › Receita da internet**.");
  assert.deepEqual(new Manual("MemorIA", [background]).caminhos("Ligue em Mais › Configurações › Opções › Nova folha."),
    [["Mais", "Configurações", "Opções", "Nova folha"]]);
  assert.deepEqual(m.caminhos("Fica em Mais › Configurações › Opções."), [["Mais", "Configurações", "Opções"]], "a que para na aba abre a aba");
  // no próprio EconomIA, o caminho é dele
  assert.ok(new Manual("EconomIA", [file]).knownItems().some((c) => c.at(-1) === "Listas"));
});

test("o que vai no pedido à IA: só na pergunta de como usar, com as regras, os trechos e o que está ligado", () => {
  const b = m.bloco(["oi", "Como faço para avisar no celular?"], '{"avisar":false}');
  assert.match(b, /^A pessoa pode estar perguntando como usar o CronologIA/);
  assert.match(b, /Manual do CronologIA:\n\[Avisos\]\nEm \*\*Configurações › Opções › Avisos\*\*/);
  assert.match(b, /«Não achei isso no manual do CronologIA\.»/);
  assert.match(b, /O que está ligado agora: \{"avisar":false\}$/);
  assert.equal(m.bloco(["O que está atrasado?"]), "");
  assert.equal(m.bloco([]), "");
  assert.equal(m.bloco(undefined), "");
  assert.equal(new Manual("ResolvIA", []).bloco(["como faço isso?"]), "");
  assert.match(m.bloco(["Como faço para tocar alto?", "e onde liga?"]), /\[Avisos › Tocar alto\]/, "a pergunta curta vale com a de antes");
  assert.match(m.bloco(["Como monto um submarino?"]), /\(nenhum trecho fala disso\)/);
  assert.ok(!m.bloco(["Como faço para tocar alto?"]).includes("ligado agora"));
});

test("a ferramenta como_usar: o que o manual diz, as telas e o que está ligado; sem nada, não inventa", () => {
  const r = m.resposta("avisar no celular", "{}");
  assert.match(r, /^O que o manual do CronologIA diz\./);
  assert.match(r, /\nTelas: Mais › Configurações › Opções › Avisos/);
  assert.match(r, /\nO que está ligado agora: \{\}$/);
  assert.ok(!m.resposta("quantidade").includes("Telas:"));
  assert.match(m.resposta("submarino"), /não fala disso/);
  assert.match(m.descricao(), /«como faço para…»/);
});

test("o manual deste app: o DOCS.md está ao lado e vai na imagem", () => {
  const myOne = new Manual("ResolvIA");
  assert.ok(myOne.trechos().length > 100);
  assert.ok(myOne.knownItems().length > 10);
  assert.match(fs.readFileSync(path.join(ROOT, "Dockerfile"), "utf8"), /^COPY DOCS\.md \/app\/DOCS\.md$/m);
});
