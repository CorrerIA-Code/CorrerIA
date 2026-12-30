// No site do CorrerIA, quem não recebe os avisos liga o Receber avisos em A sua conta, e a câmera se libera no navegador: nada manda ligar o celular no
// Home Assistant. Dentro dele, as frases de sempre. Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { screenOf } from "./_panel.mjs";
import { text, noSite } from "./_lit.mjs";
import { micError } from "../frontend/src/shared/voice.js";

const ANA = { id: "person.ana", name: "Ana", phone: true, me: true };
const BETO = { id: "person.beto", name: "Beto", phone: false, me: false };
const dashboard = (extra = {}) => Object.assign(screenOf({}, { app: { due_alert: true }, mais: ["_renderDueAlert", "_alertChosen", "_openCamera"] }), { _haptic() {} }, extra);
const dueDates = (folks) => text(dashboard({ _alertPeople: folks })._renderDueAlert(() => ""));
const remember = (folks) => text(dashboard({ _alertPeople: folks, _form: { nome: "Tirar o lixo" } })._renderRemember());
const arrive = () => text(dashboard({ _semLugar: ["Beto"], _list: () => ({}) })._whoReceives({}));

/** O que a câmera diz quando o aparelho nega. */
async function camera() {
  const p = dashboard();
  const deny = async () => Promise.reject(Object.assign(new Error("x"), { name: "NotAllowedError" }));
  Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia: deny }, configurable: true });
  try {
    await p._openCamera();
  } finally {
    delete navigator.mediaDevices;
  }
  return p._cam.error;
}

async function sentences() {
  return {
    semCelular: dueDates([{ ...ANA, phone: false }]),
    semPessoa: dueDates([BETO]),
    ninguemNaCasa: dueDates([]),
    falta: dueDates([ANA, BETO]),
    lembrar: remember([ANA, BETO]),
    lembrarNinguem: remember([BETO]),
    lembrarVazio: remember([]),
    chegar: arrive(),
    camera: await camera(),
  };
}

describe("quem não recebe os avisos, e a câmera", () => {
  it("dentro do Home Assistant, as frases de sempre", async () => {
    const f = await sentences();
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
    const f = await sentences();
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
    assert.match([ha.noFolder("ResolvIA"), ha.backups("ResolvIA"), ha.libere, micHA].join(" "), /pasta do Home Assistant.*reinicie o ResolvIA em.*também incluem o ResolvIA\. Apague backups antigos.*bloqueado para o Home Assistant/);
    assert.equal(ha.dados("resolvia", "Os de sempre."), "Os de sempre.");
    for (const base of ["site", "ha"]) {
      const back = noSite({ base });
      t.after(back);
      const [c, mic] = la();
      assert.deepEqual([c.onde, c.maquina, c.dados("resolvia", "x")], ["site", "computador do site", "No computador do site, na pasta dados/resolvia."], base);
      assert.doesNotMatch([c.noFolder("ResolvIA"), c.backups("ResolvIA"), c.libere, mic].join(" "), /Home Assistant/, base);
      assert.match(mic, /^O microfone está bloqueado para o site\./);
      back();
    }
  });
});
