import crypto from "node:crypto";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { CONVITE_DIAS, DA_REDE, DO_NOME, ESPERA, Pessoas, SESSAO_DIAS, TENTATIVAS, rede } from "../app/lib/pessoas.js";

const DIA = 86400000;
function nova(t, relogio = { v: Date.UTC(2026, 11, 27) }) {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "site-"));
  t.after(() => fs.rmSync(pasta, { recursive: true, force: true }));
  return { pasta, relogio, p: new Pessoas(pasta, { agora: () => relogio.v }) };
}
const ANA = { login: "u-ana", nome: "Ana", senha: "uma frase da ana" };

test("o primeiro convite, a senha e a sessão; nada disso fica legível no arquivo", async (t) => {
  const { p, pasta } = nova(t);
  assert.ok(p.vazio());
  const chave = p.convidar();
  assert.equal(await p.aceitar(chave, ANA), "u-ana");
  assert.equal(p.convite(chave), null, "o convite vale uma vez");
  await assert.rejects(p.aceitar(chave, ANA), /não vale mais/);
  const s = await p.entrar({ nome: " ANA ", senha: ANA.senha, ip: "1", aparelho: "Chrome no Android" });
  assert.equal(p.sessao(s).login, "u-ana");
  const arq = fs.readFileSync(path.join(pasta, "pessoas.json"), "utf8");
  for (const v of [ANA.senha, s, chave]) assert.ok(!arq.includes(v));
  if (process.platform !== "win32") assert.equal(fs.statSync(path.join(pasta, "pessoas.json")).mode & 0o777, 0o600);
  assert.equal(new Pessoas(pasta).segredo, p.segredo);
  assert.equal(p.sessao("x"), null);
  assert.equal(p.sessao(""), null);
});

test("um arquivo estragado não vira um site sem dono", (t) => {
  const { pasta } = nova(t);
  fs.writeFileSync(path.join(pasta, "pessoas.json"), "{estragado");
  assert.throws(() => new Pessoas(pasta));
});

test("a senha curta, a repetida e o nome de outra pessoa", async (t) => {
  const { p } = nova(t);
  await p.aceitar(p.convidar(), ANA);
  const c = p.convidar("u-beto", "Beto");
  await assert.rejects(p.aceitar(c, { nome: "Beto", senha: "curta" }), /pelo menos 10/);
  await assert.rejects(p.aceitar(c, { nome: "Beto", senha: "x".repeat(201) }), /comprida/);
  await assert.rejects(p.aceitar(c, { nome: "ána", senha: "uma frase do beto" }), /Já existe/);
  await assert.rejects(p.aceitar(c, { nome: "  ", senha: "uma frase do beto" }), /Escreva o nome/);
  assert.equal(await p.aceitar(c, { login: "u-ana", nome: "Beto", senha: "uma frase do beto" }), "u-beto", "o convite diz de quem é");
  await assert.rejects(p.aceitar(p.convidar(), { nome: "Carla", senha: "uma frase da carla" }), /quem é você/);
});

test("um convite usado duas vezes ao mesmo tempo serve uma vez só", async (t) => {
  const { p } = nova(t);
  const c = p.convidar();
  const r = await Promise.allSettled([p.aceitar(c, ANA), p.aceitar(c, { login: "u-beto", nome: "Beto", senha: "uma frase do beto" })]);
  assert.equal(r.filter((x) => x.status === "fulfilled").length, 1);
  assert.equal(p.d.pessoas.length, 1);
});

test("o convite vence, e um novo tira o de antes", async (t) => {
  const { p, relogio } = nova(t);
  const a = p.convidar("u-beto", "Beto"), b = p.convidar("u-beto", "Beto");
  assert.equal(p.convite(a), null);
  assert.ok(p.convite(b));
  relogio.v += CONVITE_DIAS * DIA + 1;
  assert.equal(p.convite(b), null);
});

test("depois de 5 senhas erradas, espera, mesmo com os pedidos ao mesmo tempo", async (t) => {
  const { p, relogio } = nova(t);
  await p.aceitar(p.convidar(), ANA);
  const erra = (ip, nome = "Ana") => p.entrar({ nome, senha: "outra coisa qualquer", ip });
  const r = await Promise.allSettled(Array.from({ length: TENTATIVAS + 3 }, () => erra("z")));
  assert.equal(r.filter((x) => /Nome ou senha/.test(x.reason.message)).length, TENTATIVAS);
  assert.equal(r.filter((x) => x.reason.status === 429).length, 3);
  await assert.rejects(p.entrar({ ...ANA, ip: "z" }), /Espere 15 minutos/);
  relogio.v += ESPERA + 1;
  assert.ok(await p.entrar({ ...ANA, ip: "z" }));
  // do mesmo endereço, com nomes diferentes
  for (let i = 0; i < DA_REDE; i++) await assert.rejects(erra("robo", `n${i}`), /Nome ou senha/);
  await assert.rejects(p.entrar({ ...ANA, ip: "robo" }), /Espere/);
  assert.ok(await p.entrar({ ...ANA, ip: "de casa" }), "a Ana entra do endereço dela");
});

test("quem erra a senha de longe não deixa a pessoa para fora", async (t) => {
  const { p } = nova(t);
  await p.aceitar(p.convidar(), ANA);
  for (let i = 0; i < TENTATIVAS; i++) await assert.rejects(p.entrar({ nome: "ana", senha: "outra coisa qualquer", ip: "198.51.100.7" }), /Nome ou senha/);
  await assert.rejects(p.entrar({ ...ANA, ip: "198.51.100.7" }), /Espere/);
  assert.ok(await p.entrar({ ...ANA, ip: "203.0.113.9" }));
  // de muitas redes, o nome também espera
  p.erradas.set("nome ana", { n: DO_NOME, ate: Infinity });
  await assert.rejects(p.entrar({ ...ANA, ip: "203.0.113.9" }), /Espere/);
});

test("a rede de um endereço", () => {
  for (const [ip, r] of [["203.0.113.9", "203.0.113.9"], ["::ffff:203.0.113.9", "203.0.113.9"], ["2001:db8:1:2:3:4:5:6", "2001:db8:1:2"], ["2001:0db8:1:2::9", "2001:db8:1:2"], ["2001:db8::1", "2001:db8:0:0"], ["::1", "0:0:0:0"], ["", ""]]) assert.equal(rede(ip), r, ip);
});

test("a senha guardada com o custo de antes é refeita quando a pessoa entra", async (t) => {
  const { p } = nova(t);
  await p.aceitar(p.convidar(), ANA);
  const eu = p.d.pessoas[0], sal = Buffer.alloc(16, 1);
  eu.senha = { sal: sal.toString("base64"), chave: crypto.scryptSync(ANA.senha.normalize("NFKC"), sal, 32, { N: 2 ** 15, r: 8, p: 1, maxmem: 64 * 1024 * 1024 }).toString("base64") };
  await assert.rejects(p.entrar({ ...ANA, senha: "outra coisa qualquer", ip: "1" }), /Nome ou senha/);
  assert.equal(eu.senha.p, undefined);
  assert.ok(await p.entrar({ ...ANA, ip: "1" }));
  assert.equal(eu.senha.p, 3);
  assert.ok(await p.entrar({ ...ANA, ip: "1" }));
});

test("a sessão vence sem uso, e o uso a renova", async (t) => {
  const { p, relogio } = nova(t);
  await p.aceitar(p.convidar(), ANA);
  const s = p.abrirSessao("u-ana");
  relogio.v += (SESSAO_DIAS - 1) * DIA;
  assert.ok(p.sessao(s));
  relogio.v += (SESSAO_DIAS - 1) * DIA;
  assert.ok(p.sessao(s), "usada ontem");
  relogio.v += (SESSAO_DIAS + 1) * DIA;
  assert.equal(p.sessao(s), null);
});

test("trocar a senha, desconectar um aparelho e tirar o acesso", async (t) => {
  const { p } = nova(t);
  await p.aceitar(p.convidar(), ANA);
  const s = [1, 2, 3].map((n) => p.abrirSessao("u-ana", `a${n}`)), ids = p.aparelhos("u-ana").map((a) => a.id);
  assert.ok(!("chave" in p.aparelhos("u-ana")[0]));
  p.sair("u-ana", ids[1]);
  assert.deepEqual(s.map((x) => !!p.sessao(x)), [true, false, true]);
  p.sair("u-beto", ids[0]);
  assert.ok(p.sessao(s[0]), "o aparelho de outra pessoa não sai");
  await assert.rejects(p.trocarSenha("u-ana", "errada errada", "outra frase da ana", ids[0]), /não confere/);
  await p.trocarSenha("u-ana", ANA.senha, "outra frase da ana", ids[0]);
  assert.deepEqual(s.map((x) => !!p.sessao(x)), [true, false, false], "os outros aparelhos saem");
  await assert.rejects(p.entrar({ ...ANA, ip: "1" }), /Nome ou senha/);
  for (let i = 0; i < TENTATIVAS; i++) await assert.rejects(p.trocarSenha("u-ana", "errada errada", "x".repeat(12), ids[0]), /não confere/);
  await assert.rejects(p.trocarSenha("u-ana", "outra frase da ana", "x".repeat(12), ids[0]), /Espere/);
  p.convidar("u-ana", "Ana");
  p.tirar("u-ana");
  assert.equal(p.sessao(s[0]), null);
  assert.deepEqual([p.d.pessoas, p.d.sessoes, p.d.convites], [[], [], []]);
});
