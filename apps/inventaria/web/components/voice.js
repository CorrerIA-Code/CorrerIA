/* Gravar a voz e o Falar. */
import { API } from "../api/server.js";
import { S, aiOn } from "../core/state.js";
import { $, ic } from "../helpers/format.js";
import { aiCache } from "../screens/settings.js";
import { ofHome } from "../shared/house.js";
import { draw, asText, html, live } from "../shared/lit.js";
import { stepsOf } from "./ai-card.js";
import { oti } from "./item-row.js";
import { renderTop } from "./nav.js";

export async function loadVoice(fresh = false) {
  try { S.voice = await API.get(`api/voice/status${fresh ? "?fresh=1" : ""}`); } catch (e) { S.voice = { ready: false, fora: true, reason: e.message }; }
  renderTop();
  const slot = $('#view [data-slot="voice-panel"]'); // Integrações aberta antes da resposta: não fica em "Verificando…"
  if (slot) renderVoicePanel(slot);
}
export function renderVoicePanel(slot) {
  const v = S.voice, engines = (v && v.engines) || [], sel = (v && v.selected) || "";
  const { notice } = engines.find((e) => e.id === sel) || {}; // para onde o áudio vai, nas do CorrerIA
  // Os mesmos textos dos outros apps da família: quem transcreve, a fala para texto (com Automático, que diz qual é), Verificar de novo e, sem fala
  // para texto, Como configurar. Só aqui: sem uma IA que responda, o app separa os itens sozinho, e a linha diz
  const split = v && v.ready && aiCache.data && !aiCache.data.ready ? " Sem a IA, o InventarIA separa os itens pelas vírgulas." : "";
  const using = v && v.ready ? `Transcreve com ${asText(v.name || v.engine)}.${v.missing ? " O escolhido não foi encontrado: usando o automático." : ""}${split}` : "";
  draw(html`<ul class="opts"><li><div class="ot"><b><span class="status ${v && v.ready ? "ok" : "bad"}"><i></i>${v && v.ready ? "Pronto para ouvir" : v ? "Sem fala para texto" : "Verificando…"}</span></b>
        <span>${v && v.ready ? using : v && !ofHome().ha ? "Veja abaixo como ligar." : (v && v.reason) || ""}</span></div></li>
      ${engines.length ? /* O nome em cima, a caixa embaixo */ html`<li class="field-li"><div class="field"><label for="voice-stt" id="voice-stt-l">${oti("mic")}Passar a fala para texto</label><select id="voice-stt" class="select" data-input="voice-stt">
          <option value="">Automático${!sel && v.ready && innerWidth >= 384 ? `: ${asText(v.name || v.engine)}` : "" /* num celular estreito o nome não cabe na caixa: a linha de cima já diz quem transcreve */}</option>
          ${engines.map((e) => html`<option value="${e.id}" .selected=${live(e.id === sel)}>${e.name}</option>`)}
        </select>${notice && !v.missing ? html`<p class="help">${notice}</p>` : ""}</div></li>` : ""}
      <li class="oa-end"><div class="oa"><button class="btn" data-act="voice-refresh">${ic("refresh")}Verificar de novo</button></div></li></ul>
      ${v && !v.ready && !v.fora ? html`<div class="steps-box"><b>Como configurar</b><ol class="steps">${!ofHome().ha ? stepsOf(ofHome().passosFala) : html`
        <li>Com o <a class="site" href="https://www.nabucasa.com/" target="_blank" rel="noopener noreferrer">Home Assistant Cloud</a>, a fala para texto já vem pronta.</li>
        <li>Sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer. Ele é de graça e roda em casa.</li>
        <li>Volte aqui, toque em Verificar de novo e escolha o motor na lista.</li>`}</ol></div>` : ""}`, slot);
}
export const voiceReady = () => aiOn() && !!(S.voice && S.voice.ready); // com Usar IA desligada, o Falar some junto
export const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
// sem uma IA que responda (ligada, mas sem entidade): separa o que foi dito pelas vírgulas, pontos e "e". Um pedaço que é só valor ("2.000 reais", "500")
// vira o valor do item anterior; "TV preta R$ 3.000" fica TV preta com 3.000. Valor por extenso
// ("dois mil reais", "três mil", "mil e duzentos reais") vira número antes; "duas luminárias" fica como está.
const VALUE_WORDS = new Set(("uns umas um uma cerca de por vale valor custou paguei mais ou menos aproximadamente uns e r$ reais real mil centavos " +
  "dois duas três tres quatro cinco seis sete oito nove dez onze doze treze quatorze catorze quinze dezesseis dezessete dezoito dezenove vinte trinta " +
  "quarenta cinquenta sessenta setenta oitenta noventa cem cento duzentos duzentas trezentos trezentas quatrocentos quinhentos seiscentos setecentos oitocentos novecentos").split(" "));
const isValueBit = (x) => /\d|\b(?:reais|real|mil)\b/i.test(x) && x.toLowerCase().replace(/r\$/g, " r$ ").split(/\s+/).filter(Boolean).every((w) => /^[\d.,]+$/.test(w) || VALUE_WORDS.has(w));
const TAIL_VALUE = /\s*(?:r\$\s*\d[\d.]*(?:,\d+)?(?:\s*mil)?|\d[\d.]*(?:,\d+)?(?:\s*mil)?\s*(?:reais|real))\s*$/i;
const NUM_WORDS = { um: 1, uma: 1, dois: 2, duas: 2, "três": 3, tres: 3, quatro: 4, cinco: 5, seis: 6, sete: 7, oito: 8, nove: 9, dez: 10, onze: 11, doze: 12,
  treze: 13, quatorze: 14, catorze: 14, quinze: 15, dezesseis: 16, dezessete: 17, dezoito: 18, dezenove: 19, vinte: 20, trinta: 30, quarenta: 40,
  cinquenta: 50, sessenta: 60, setenta: 70, oitenta: 80, noventa: 90, cem: 100, cento: 100, duzentos: 200, duzentas: 200, trezentos: 300,
  trezentas: 300, quatrocentos: 400, quatrocentas: 400, quinhentos: 500, quinhentas: 500, seiscentos: 600, seiscentas: 600, setecentos: 700,
  setecentas: 700, oitocentos: 800, oitocentas: 800, novecentos: 900, novecentas: 900, mil: 1000 };
const NUM_W = Object.keys(NUM_WORDS).sort((a, b) => b.length - a.length).join("|");
const NUM_RUN = new RegExp(`(?<!\\p{L})(?<!\\d[.,]?\\s*)(?:${NUM_W})(?:\\s+(?:e\\s+)?(?:${NUM_W}))*(?!\\p{L})(?=(\\s*(?:reais|real)(?!\\p{L}))?)`, "giu");
// «2 mil e 500 reais», como muita transcrição escreve: um valor só (sem o «reais», só com as centenas: «3 mil e 2 luminárias» são dois itens)
const NUM_MIXED = /(?<![\d.,])(\d{1,3})\s+mil(?:\s+e)?\s+(\d{1,3})(?!\d|[.,]\d)(?=(\s*(?:reais|real)(?!\p{L}))?)/giu;
const joinMixed = (t) => t.replace(NUM_MIXED, (run, a, b, money) => (money || +b >= 100 ? String(a * 1000 + +b) : run));
export const wordsToNumbers = (t) => joinMixed(String(t)).replace(NUM_RUN, (run, money) => {
  const toks = run.split(/\s+/);
  let end = toks.length; // "três mil e duas luminárias": o "e duas" já é outro item
  if (!money) for (let i = 1; i < toks.length - 1; i++) if (toks[i].toLowerCase() === "e" && NUM_WORDS[toks[i + 1].toLowerCase()] < 10) { end = i; break; }
  const ws = toks.slice(0, end).map((w) => w.toLowerCase()).filter((w) => w !== "e");
  if (!money && !ws.some((w) => NUM_WORDS[w] >= 100)) return run; // "duas luminárias", "um sofá": quantidade, não valor
  let total = 0, cur = 0;
  for (const w of ws) { if (w === "mil") { total += (cur || 1) * 1000; cur = 0; } else cur += NUM_WORDS[w]; }
  return [String(total + cur), ...toks.slice(end)].join(" ");
});
const valueOf = (t) => {
  const m = String(t).match(/\d[\d.]*(?:,\d+)?/);
  if (!m) return 0;
  let v = parseFloat(m[0].replace(/\.(?=\d{3}\b)/g, "").replace(",", ".")) || 0;
  if (/\bmil\b/i.test(t) && v < 1000) v *= 1000;
  return v;
};
export function splitSpoken(t) {
  const out = [];
  for (const raw of wordsToNumbers(t || "").split(/\s*(?:[;\n]|(?<!\d),|,(?!\d)|\.(?:\s|$)|\s+e\s+)\s*/i)) { // a vírgula do "2.499,90" fica
    let x = raw.trim().replace(/\.$/, "").replace(/^e\s+/i, "").trim();
    if (x.length < 2) continue;
    const prev = out[out.length - 1];
    if (prev && isValueBit(x)) {
      const v = valueOf(x);
      if (v) prev.value = v; else prev.details = prev.details ? `${prev.details}; ${x}` : x;
      continue;
    }
    let value = 0;
    const tail = x.match(TAIL_VALUE);
    if (tail && tail.index > 0) {
      value = valueOf(tail[0]);
      // "cafeteira por 499 reais", "tapete de uns 300 reais": a ligação antes do valor não faz parte do nome
      x = x.slice(0, tail.index).trim().replace(/(?:\s+(?:que|por|de|uns|umas|um|uma|cerca|vale|valor|custou|paguei|mais ou menos|aproximadamente))+$/i, "").trim();
    }
    out.push({ name: x.charAt(0).toUpperCase() + x.slice(1), details: "", cat: "outros", qty: "1", value, zone: "", existing: "", confidence: "media", on: true });
  }
  return out;
}
