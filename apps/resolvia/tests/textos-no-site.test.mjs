// No site do CorrerIA, quem não recebe os avisos liga o Receber avisos em A sua conta, e a câmera se libera no navegador: nada manda ligar o celular no
// Home Assistant. Dentro dele, as frases de sempre. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { telaDe } from "./_painel.mjs";
import { text, noSite } from "./_lit.mjs";
import { micError } from "../frontend/src/shared/voice.js";

const ANA = { id: "person.ana", name: "Ana", phone: true, me: true };
const BETO = { id: "person.beto", name: "Beto", phone: false, me: false };
const painel = (extra = {}) => Object.assign(telaDe({}, { app: { due_alert: true }, mais: ["_renderDueAlert", "_alertChosen", "_openCamera"] }), { _haptic() {} }, extra);
const prazos = (gente) => text(painel({ _alertPeople: gente })._renderDueAlert(() => ""));
const lembrar = (gente) => text(painel({ _alertPeople: gente, _form: { nome: "Tirar o lixo" } })._renderLembrar());
const chegar = () => text(painel({ _semLugar: ["Beto"], _list: () => ({}) })._quemRecebe({}));

/** O que a câmera diz quando o aparelho nega. */
async function camera() {
  const p = painel();
  const nega = async () => Promise.reject(Object.assign(new Error("x"), { name: "NotAllowedError" }));
  Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia: nega }, configurable: true });
  try {
    await p._openCamera();
  } finally {
    delete navigator.mediaDevices;
  }
  return p._cam.error;
}

async function frases() {
  return {
    semCelular: prazos([{ ...ANA, phone: false }]),
    semPessoa: prazos([BETO]),
    ninguemNaCasa: prazos([]),
    falta: prazos([ANA, BETO]),
    lembrar: lembrar([ANA, BETO]),
    lembrarNinguem: lembrar([BETO]),
    lembrarVazio: lembrar([]),
    chegar: chegar(),
    camera: await camera(),
  };
}

describe("quem não recebe os avisos, e a câmera", () => {
  it("dentro do Home Assistant, as frases de sempre", async () => {
    const f = await frases();
    assert.match(f.semCelular, /Nenhum celular ligado a você no Home Assistant\.$/);
    assert.match(f.semPessoa, /Sua conta não está ligada a uma pessoa no Home Assistant\.$/);
    assert.match(f.ninguemNaCasa, /Nenhuma pessoa da casa no Home Assistant\./);
    for (const k of ["falta", "lembrar"]) assert.match(f[k], /Sem celular para Beto: ligue o celular à pessoa no Home Assistant\./, k);
    assert.match(f.lembrarNinguem, /Ninguém da casa tem o celular ligado no Home Assistant\.$/);
    assert.match(f.lembrarVazio, /Nenhuma pessoa da casa no Home Assistant\.$/);
    assert.match(f.chegar, /Beto não recebe: falta a localização do celular no Home Assistant\.$/);
    assert.equal(f.camera, "Sem permissão para usar a câmera. Libere a câmera para o app do Home Assistant nas configurações do celular, ou escolha uma foto.");
  });

  it("no site, A sua conta e o navegador: nenhuma fala do Home Assistant", async (t) => {
    t.after(noSite({ base: "site" }));
    const f = await frases();
    for (const k of ["semCelular", "semPessoa"]) assert.match(f[k], /Nenhum aparelho seu recebe avisos\. Na lista de módulos, toque em A sua conta e ligue\.$/, k);
    for (const k of ["ninguemNaCasa", "lembrarVazio"]) assert.match(f[k], /Nenhuma pessoa cadastrada no site\./, k);
    for (const k of ["falta", "lembrar"]) assert.match(f[k], /Sem celular para Beto: cada um liga os avisos no próprio aparelho, em A sua conta\./, k);
    assert.match(f.lembrarNinguem, /Ninguém da casa ligou os avisos\. Cada um liga no próprio aparelho, em A sua conta\.$/);
    assert.match(f.chegar, /Beto não recebe: falta a localização do celular\.$/);
    assert.equal(f.camera, "Sem permissão para usar a câmera. Libere a câmera para este site nas permissões do navegador, ou escolha uma foto.");
    assert.doesNotMatch(Object.values(f).join(" "), /Home Assistant/);
  });

  it("no site, onde o app roda: o que a tela diz do disco, dos backups e do microfone", async (t) => {
    const la = () => [window.appsDoSite.casa(), micError({ name: "NotAllowedError" })];
    const [ha, micHA] = la();
    assert.match([ha.semPasta("ResolvIA"), ha.backups("ResolvIA"), ha.libere, micHA].join(" "), /pasta do Home Assistant.*reinicie o ResolvIA em.*também incluem o ResolvIA\. Apague backups antigos.*bloqueado para o Home Assistant/);
    assert.equal(ha.dados("resolvia", "Os de sempre."), "Os de sempre.");
    for (const base of ["site", "ha"]) {
      const volta = noSite({ base });
      t.after(volta);
      const [c, mic] = la();
      assert.deepEqual([c.onde, c.maquina, c.dados("resolvia", "x")], ["site", "computador do site", "No computador do site, na pasta dados/resolvia."], base);
      assert.doesNotMatch([c.semPasta("ResolvIA"), c.backups("ResolvIA"), c.libere, mic].join(" "), /Home Assistant/, base);
      assert.match(mic, /^O microfone está bloqueado para o site\./);
      volta();
    }
  });
});
