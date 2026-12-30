import crypto from "node:crypto";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { INVITATION_DAYS, FROM_NETWORK, OF_NAME, WAITING, People, SESSION_DAYS, ATTEMPTS, network } from "../app/lib/people.js";

const DAY = 86400000;
function newOne(t, clock = { v: Date.UTC(2026, 11, 27) }) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "site-"));
  t.after(() => fs.rmSync(folder, { recursive: true, force: true }));
  return { pasta: folder, relogio: clock, p: new People(folder, { agora: () => clock.v }) };
}
const ANA = { login: "u-ana", nome: "Ana", senha: "uma frase da ana" };

test("o primeiro convite, a senha e a sessão; nada disso fica legível no arquivo", async (t) => {
  const { p, pasta: folder } = newOne(t);
  assert.ok(p.vazio());
  const key = p.convidar();
  assert.equal(await p.accept(key, ANA), "u-ana");
  assert.equal(p.convite(key), null, "o convite vale uma vez");
  await assert.rejects(p.accept(key, ANA), /não vale mais/);
  const s = await p.entrar({ nome: " ANA ", senha: ANA.senha, ip: "1", aparelho: "Chrome no Android" });
  assert.equal(p.sessao(s).login, "u-ana");
  const file = fs.readFileSync(path.join(folder, "pessoas.json"), "utf8");
  for (const v of [ANA.senha, s, key]) assert.ok(!file.includes(v));
  if (process.platform !== "win32") assert.equal(fs.statSync(path.join(folder, "pessoas.json")).mode & 0o777, 0o600);
  assert.equal(new People(folder).segredo, p.segredo);
  assert.equal(p.sessao("x"), null);
  assert.equal(p.sessao(""), null);
});

test("um arquivo estragado não vira um site sem dono", (t) => {
  const { pasta: folder } = newOne(t);
  fs.writeFileSync(path.join(folder, "pessoas.json"), "{estragado");
  assert.throws(() => new People(folder));
});

test("a senha curta, a repetida e o nome de outra pessoa", async (t) => {
  const { p } = newOne(t);
  await p.accept(p.convidar(), ANA);
  const c = p.convidar("u-beto", "Beto");
  await assert.rejects(p.accept(c, { nome: "Beto", senha: "curta" }), /pelo menos 10/);
  await assert.rejects(p.accept(c, { nome: "Beto", senha: "x".repeat(201) }), /comprida/);
  await assert.rejects(p.accept(c, { nome: "ána", senha: "uma frase do beto" }), /Já existe/);
  await assert.rejects(p.accept(c, { nome: "  ", senha: "uma frase do beto" }), /Escreva o nome/);
  assert.equal(await p.accept(c, { login: "u-ana", nome: "Beto", senha: "uma frase do beto" }), "u-beto", "o convite diz de quem é");
  await assert.rejects(p.accept(p.convidar(), { nome: "Carla", senha: "uma frase da carla" }), /quem é você/);
});

test("um convite usado duas vezes ao mesmo tempo serve uma vez só", async (t) => {
  const { p } = newOne(t);
  const c = p.convidar();
  const r = await Promise.allSettled([p.accept(c, ANA), p.accept(c, { login: "u-beto", nome: "Beto", senha: "uma frase do beto" })]);
  assert.equal(r.filter((x) => x.status === "fulfilled").length, 1);
  assert.equal(p.d.pessoas.length, 1);
});

test("o convite vence, e um novo tira o de antes", async (t) => {
  const { p, relogio: clock } = newOne(t);
  const a = p.convidar("u-beto", "Beto"), b = p.convidar("u-beto", "Beto");
  assert.equal(p.convite(a), null);
  assert.ok(p.convite(b));
  clock.v += INVITATION_DAYS * DAY + 1;
  assert.equal(p.convite(b), null);
});

test("depois de 5 senhas erradas, espera, mesmo com os pedidos ao mesmo tempo", async (t) => {
  const { p, relogio: clock } = newOne(t);
  await p.accept(p.convidar(), ANA);
  const getsWrong = (ip, name = "Ana") => p.entrar({ nome: name, senha: "outra coisa qualquer", ip });
  const r = await Promise.allSettled(Array.from({ length: ATTEMPTS + 3 }, () => getsWrong("z")));
  assert.equal(r.filter((x) => /Nome ou senha/.test(x.reason.message)).length, ATTEMPTS);
  assert.equal(r.filter((x) => x.reason.status === 429).length, 3);
  await assert.rejects(p.entrar({ ...ANA, ip: "z" }), /Espere 15 minutos/);
  clock.v += WAITING + 1;
  assert.ok(await p.entrar({ ...ANA, ip: "z" }));
  // do mesmo endereço, com nomes diferentes
  for (let i = 0; i < FROM_NETWORK; i++) await assert.rejects(getsWrong("robo", `n${i}`), /Nome ou senha/);
  await assert.rejects(p.entrar({ ...ANA, ip: "robo" }), /Espere/);
  assert.ok(await p.entrar({ ...ANA, ip: "de casa" }), "a Ana entra do endereço dela");
});

test("quem erra a senha de longe não deixa a pessoa para fora", async (t) => {
  const { p } = newOne(t);
  await p.accept(p.convidar(), ANA);
  for (let i = 0; i < ATTEMPTS; i++) await assert.rejects(p.entrar({ nome: "ana", senha: "outra coisa qualquer", ip: "198.51.100.7" }), /Nome ou senha/);
  await assert.rejects(p.entrar({ ...ANA, ip: "198.51.100.7" }), /Espere/);
  assert.ok(await p.entrar({ ...ANA, ip: "203.0.113.9" }));
  // de muitas redes, o nome também espera
  p.erradas.set("nome ana", { n: OF_NAME, ate: Infinity });
  await assert.rejects(p.entrar({ ...ANA, ip: "203.0.113.9" }), /Espere/);
});

test("a rede de um endereço", () => {
  for (const [ip, r] of [["203.0.113.9", "203.0.113.9"], ["::ffff:203.0.113.9", "203.0.113.9"], ["2001:db8:1:2:3:4:5:6", "2001:db8:1:2"], ["2001:0db8:1:2::9", "2001:db8:1:2"], ["2001:db8::1", "2001:db8:0:0"], ["::1", "0:0:0:0"], ["", ""]]) assert.equal(network(ip), r, ip);
});

test("a senha guardada com o custo de antes é refeita quando a pessoa entra", async (t) => {
  const { p } = newOne(t);
  await p.accept(p.convidar(), ANA);
  const me = p.d.pessoas[0], salt = Buffer.alloc(16, 1);
  me.senha = { sal: salt.toString("base64"), chave: crypto.scryptSync(ANA.senha.normalize("NFKC"), salt, 32, { N: 2 ** 15, r: 8, p: 1, maxmem: 64 * 1024 * 1024 }).toString("base64") };
  await assert.rejects(p.entrar({ ...ANA, senha: "outra coisa qualquer", ip: "1" }), /Nome ou senha/);
  assert.equal(me.senha.p, undefined);
  assert.ok(await p.entrar({ ...ANA, ip: "1" }));
  assert.equal(me.senha.p, 3);
  assert.ok(await p.entrar({ ...ANA, ip: "1" }));
});

test("a sessão vence sem uso, e o uso a renova", async (t) => {
  const { p, relogio: clock } = newOne(t);
  await p.accept(p.convidar(), ANA);
  const s = p.openSession("u-ana");
  clock.v += (SESSION_DAYS - 1) * DAY;
  assert.ok(p.sessao(s));
  clock.v += (SESSION_DAYS - 1) * DAY;
  assert.ok(p.sessao(s), "usada ontem");
  clock.v += (SESSION_DAYS + 1) * DAY;
  assert.equal(p.sessao(s), null);
});

test("trocar a senha, desconectar um aparelho e tirar o acesso", async (t) => {
  const { p } = newOne(t);
  await p.accept(p.convidar(), ANA);
  const s = [1, 2, 3].map((n) => p.openSession("u-ana", `a${n}`)), ids = p.aparelhos("u-ana").map((a) => a.id);
  assert.ok(!("chave" in p.aparelhos("u-ana")[0]));
  p.sair("u-ana", ids[1]);
  assert.deepEqual(s.map((x) => !!p.sessao(x)), [true, false, true]);
  p.sair("u-beto", ids[0]);
  assert.ok(p.sessao(s[0]), "o aparelho de outra pessoa não sai");
  await assert.rejects(p.changePassword("u-ana", "errada errada", "outra frase da ana", ids[0]), /não confere/);
  await p.changePassword("u-ana", ANA.senha, "outra frase da ana", ids[0]);
  assert.deepEqual(s.map((x) => !!p.sessao(x)), [true, false, false], "os outros aparelhos saem");
  await assert.rejects(p.entrar({ ...ANA, ip: "1" }), /Nome ou senha/);
  for (let i = 0; i < ATTEMPTS; i++) await assert.rejects(p.changePassword("u-ana", "errada errada", "x".repeat(12), ids[0]), /não confere/);
  await assert.rejects(p.changePassword("u-ana", "outra frase da ana", "x".repeat(12), ids[0]), /Espere/);
  p.convidar("u-ana", "Ana");
  p.tirar("u-ana");
  assert.equal(p.sessao(s[0]), null);
  assert.deepEqual([p.d.pessoas, p.d.sessoes, p.d.convites], [[], [], []]);
});
