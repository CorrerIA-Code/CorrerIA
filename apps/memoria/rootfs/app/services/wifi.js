// O nome e a senha da rede que uma folha mostra num QR Code. É segredo da casa: fica num mapa à parte dos dados (data.wifi: o id da folha -> {rede,
// senha, oculta}), nunca na folha nem no texto dela. Assim a Conversa, as ferramentas do CorrerIA, a busca, o Gemini Notebook, os sensores e os
// outros apps, que leem a folha, não têm de onde tirar.
import { matrix } from "../reports/qr.js";

export const MAX_NETWORK = 32; // o limite do Wi-Fi, em bytes
export const MIN_PASSWORD = 8;
export const MAX_PASSWORD = 63;

const cleaned = (v) => (typeof v === "string" ? v.replace(/[\u0000-\u001f\u007f]/g, "").trim() : "");
const bytes = (s) => new TextEncoder().encode(s).length;

/** O que falta para guardar: o recado para a pessoa e o campo ("rede" ou "senha"), ou null. */
export function wifiError({ rede: network, senha: password, aberta: opened } = {}) {
  const [r, s] = [cleaned(network), cleaned(password)];
  if (!r) return { campo: "rede", texto: "Escreva o nome da rede." };
  if (bytes(r) > MAX_NETWORK) return { campo: "rede", texto: "O nome da rede é longo demais. Confira no roteador." };
  if (opened) return null;
  if (!s) return { campo: "senha", texto: "Escreva a senha ou escolha Sem senha." };
  if (s.length < MIN_PASSWORD) return { campo: "senha", texto: `A senha do Wi-Fi tem pelo menos ${MIN_PASSWORD} letras ou números.` };
  if (s.length > MAX_PASSWORD) return { campo: "senha", texto: `A senha do Wi-Fi tem no máximo ${MAX_PASSWORD} letras ou números.` };
  return null;
}

/** O Wi-Fi como fica guardado ({rede, senha?, oculta?}), ou null quando não serve. Sem senha: a rede é aberta. */
export function wifiOf(x) {
  if (!x || typeof x !== "object") return null;
  const password = cleaned(x.senha);
  if (wifiError({ ...x, aberta: !password })) return null;
  return { rede: cleaned(x.rede), ...(password ? { senha: password } : {}), ...(x.oculta === true ? { oculta: true } : {}) };
}

/** O mapa de um arquivo de dados (o de agora, um backup), só com o que serve e das folhas que existem. */
export function cleanWifi(mapData, sheets) {
  const out = {};
  for (const [id, x] of Object.entries(mapData && typeof mapData === "object" ? mapData : {})) {
    const w = sheets.has(id) && wifiOf(x);
    if (w) out[id] = w;
  }
  return out;
}

const escapes = (s) => s.replace(/[\\;,:"]/g, "\\$&");

/** O texto que a câmera do celular entende: WIFI:T:WPA;S:rede;P:senha;; */
export function qrText({ rede: network, senha: password, oculta: hidden }) {
  return `WIFI:T:${password ? "WPA" : "nopass"};S:${escapes(network)};${password ? `P:${escapes(password)};` : ""}${hidden ? "H:true;" : ""};`;
}

/** Os quadradinhos do QR Code da rede. */
export const wifiQr = (w) => matrix(qrText(w));
