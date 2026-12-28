// O nome e a senha da rede que uma folha mostra num QR Code. É segredo da casa: fica num mapa à parte dos dados (data.wifi: o id da folha -> {rede,
// senha, oculta}), nunca na folha nem no texto dela. Assim a Conversa, as ferramentas do CorrerIA, a busca, o Gemini Notebook, os sensores e os
// outros apps, que leem a folha, não têm de onde tirar.
import { matriz } from "../reports/qr.js";

export const MAX_REDE = 32; // o limite do Wi-Fi, em bytes
export const MIN_SENHA = 8;
export const MAX_SENHA = 63;

const limpo = (v) => (typeof v === "string" ? v.replace(/[\u0000-\u001f\u007f]/g, "").trim() : "");
const bytes = (s) => new TextEncoder().encode(s).length;

/** O que falta para guardar: o recado para a pessoa e o campo ("rede" ou "senha"), ou null. */
export function erroDoWifi({ rede, senha, aberta } = {}) {
  const [r, s] = [limpo(rede), limpo(senha)];
  if (!r) return { campo: "rede", texto: "Escreva o nome da rede." };
  if (bytes(r) > MAX_REDE) return { campo: "rede", texto: "O nome da rede é longo demais. Confira no roteador." };
  if (aberta) return null;
  if (!s) return { campo: "senha", texto: "Escreva a senha ou escolha Sem senha." };
  if (s.length < MIN_SENHA) return { campo: "senha", texto: `A senha do Wi-Fi tem pelo menos ${MIN_SENHA} letras ou números.` };
  if (s.length > MAX_SENHA) return { campo: "senha", texto: `A senha do Wi-Fi tem no máximo ${MAX_SENHA} letras ou números.` };
  return null;
}

/** O Wi-Fi como fica guardado ({rede, senha?, oculta?}), ou null quando não serve. Sem senha: a rede é aberta. */
export function wifiDe(x) {
  if (!x || typeof x !== "object") return null;
  const senha = limpo(x.senha);
  if (erroDoWifi({ ...x, aberta: !senha })) return null;
  return { rede: limpo(x.rede), ...(senha ? { senha } : {}), ...(x.oculta === true ? { oculta: true } : {}) };
}

/** O mapa de um arquivo de dados (o de agora, um backup), só com o que serve e das folhas que existem. */
export function limpaWifi(mapa, folhas) {
  const out = {};
  for (const [id, x] of Object.entries(mapa && typeof mapa === "object" ? mapa : {})) {
    const w = folhas.has(id) && wifiDe(x);
    if (w) out[id] = w;
  }
  return out;
}

const escapa = (s) => s.replace(/[\\;,:"]/g, "\\$&");

/** O texto que a câmera do celular entende: WIFI:T:WPA;S:rede;P:senha;; */
export function textoDoQr({ rede, senha, oculta }) {
  return `WIFI:T:${senha ? "WPA" : "nopass"};S:${escapa(rede)};${senha ? `P:${escapa(senha)};` : ""}${oculta ? "H:true;" : ""};`;
}

/** Os quadradinhos do QR Code da rede. */
export const qrDoWifi = (w) => matriz(textoDoQr(w));
