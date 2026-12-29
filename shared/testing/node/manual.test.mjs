// «Como faço para…?»: o lib/manual.js, igual nos apps em Node (tools/iguais.py), com um manual de mentira e com o de verdade deste app: a pergunta
// de como usar, a busca pelas palavras, os caminhos da tela e o que vai no pedido à IA.
import { test, describe } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const RAIZ = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
path.basename(path.resolve(RAIZ));
const { Manual, como, separar, raiz, dobrar } = await import("../rootfs/app/shared/manual.js");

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
const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "manual-"));
const arq = path.join(pasta, "DOCS.md");
fs.writeFileSync(arq, DOC);
const m = new Manual("CronologIA", [path.join(pasta, "nada.md"), arq]);

test("a pergunta de como usar, e a que é dos dados da casa", () => {
  for (const q of ["Como faço para avisar o remédio?", "onde ligo isso?", "dá pra tirar foto?", "Tem como dividir?", "e como apago?", "cadê o botão?", "para que serve o placar?", "não acho a lista"]) assert.ok(como(q), q);
  for (const q of ["Como está a casa hoje?", "como foi a semana?", "O que está atrasado?", "Quanto gastei?", "Põe leite na lista", "onde está a furadeira?", "", null]) assert.ok(!como(q), String(q));
});

test("as palavras sem o fim: aviso, avisar e avisos são uma só", () => {
  assert.equal(new Set(["aviso", "avisar", "avisos", "notificacao", "alerta"].map(raiz)).size, 1);
  assert.equal(raiz("mercado"), raiz("mercados"));
  assert.equal(raiz("por"), raiz("adicionar"));
  assert.equal(raiz("luz"), "luz");
  assert.equal(dobrar("Configurações"), "configuracoes");
});

describe("o manual em trechos", () => {
  test("a seção, o texto sem o link e sem a versão, sem o código, e em que tela ela fica", () => {
    const ts = separar(DOC);
    const aviso = ts.find((t) => t.texto.startsWith("Em **Configurações"));
    assert.equal(aviso.titulo, "Avisos");
    assert.equal(aviso.texto, "Em **Configurações › Opções › Avisos**, ligue **Avisar no celular** (desligado de início). Veja o site.");
    assert.equal(aviso.onde, "");
    assert.match(ts.find((t) => t.texto.includes("Horário")).onde, /^Em \*\*Configurações › Opções › Avisos/);
    assert.ok(ts.some((t) => t.texto === "- Cada pessoa recebe no celular dela, o que está ligado a ela."));
    assert.ok(ts.some((t) => t.titulo === "Avisos › Tocar alto"));
    assert.ok(!ts.some((t) => t.texto.includes("yaml") || t.texto.includes("nada disto")));
    const comprido = ts.filter((t) => t.titulo === "Comprido");
    assert.ok(comprido.length >= 3 && comprido.every((t) => t.texto.length <= 1100));
    assert.deepEqual(separar(""), []);
    assert.equal(separar("### Só isto\n\nTexto.")[0].titulo, "Só isto");
    assert.equal(separar('<h1 align="center">GerencIA</h1>\n\nTexto.')[0].titulo, "GerencIA", "o título centralizado");
  });
  test("acha pelas palavras, o mais certo primeiro; nada quando o manual não fala disso", () => {
    assert.equal(m.procurar("como recebo uma notificação no telefone?")[0].titulo, "Avisos");
    assert.equal(m.procurar("como faço tocar alto?")[0].titulo, "Avisos › Tocar alto");
    assert.deepEqual(m.procurar("submarino nuclear"), []);
    assert.deepEqual(m.procurar("como?"), []);
    assert.equal(m.procurar("a varanda e o jardim", 7, 1200).length, 1, "não passa do tamanho");
    assert.deepEqual(new Manual("ResolvIA", [path.join(pasta, "nada.md")]).procurar("aviso"), [], "sem o arquivo, nada");
  });
});

test("os caminhos da tela: só os do manual, na ordem da resposta, sem os de outro app", () => {
  assert.deepEqual(m.conhecidos(), [["Mais", "Configurações", "Opções", "Avisos"], ["Mais", "Configurações", "Opções"], ["Mais", "Família"]]);
  assert.deepEqual(m.caminhos("Abra **Mais › Família**. Antes, ligue em Configurações > Opções > Avisos."), [["Mais", "Família"], ["Mais", "Configurações", "Opções", "Avisos"]]);
  assert.deepEqual(m.caminhos("Abra Mais › Família", 0), []);
  assert.deepEqual(m.caminhos("Toque em Mais › Foguetes."), []);
  assert.deepEqual(m.caminhos(null), []);
  // o manual escreve até a chave: a resposta que para no cartão dela também abre
  const fundo = path.join(pasta, "fundo.md");
  fs.writeFileSync(fundo, "# App\n\n## Receita\n\nLigue em **Mais › Configurações › Opções › Nova folha › Receita da internet**.");
  assert.deepEqual(new Manual("MemorIA", [fundo]).caminhos("Ligue em Mais › Configurações › Opções › Nova folha."),
    [["Mais", "Configurações", "Opções", "Nova folha"]]);
  assert.deepEqual(m.caminhos("Fica em Mais › Configurações › Opções."), [["Mais", "Configurações", "Opções"]], "a que para na aba abre a aba");
  // no próprio EconomIA, o caminho é dele
  assert.ok(new Manual("EconomIA", [arq]).conhecidos().some((c) => c.at(-1) === "Listas"));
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
  const meu = new Manual("ResolvIA");
  assert.ok(meu.trechos().length > 100);
  assert.ok(meu.conhecidos().length > 10);
  assert.match(fs.readFileSync(path.join(RAIZ, "Dockerfile"), "utf8"), /^COPY DOCS\.md \/app\/DOCS\.md$/m);
});
