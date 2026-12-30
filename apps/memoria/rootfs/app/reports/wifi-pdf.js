// O PDF do Wi-Fi da visita, para pôr na parede ou na geladeira: o QR Code grande numa folha A4, o nome da rede e o que fazer. A senha não vai
// escrita: quem quer ler abre a folha e toca em Mostrar a senha.
import { Pdf, wrap } from "../shared/pdf.js";
import { MARGIN, bands } from "./qr.js";
import { wifiQr } from "../services/wifi.js";

const SIDE = 400; // o maior lado do desenho, em pontos (uns 14 cm)
const WIFI = '<path d="M12 20h.01"/><path d="M2 8.82a15 15 0 0 1 20 0"/><path d="M5 12.859a10 10 0 0 1 14 0"/><path d="M8.5 16.429a5 5 0 0 1 7 0"/>';

/** O arquivo (um Buffer). */
export function wifiPdf(wifi) {
  const pdf = new Pdf({ title: "Wi-Fi da visita · MemorIA", producer: "MemorIA" });
  const middle = pdf.W / 2;
  pdf.icon(middle - 24, 96, 48, WIFI);
  pdf.text(middle, 182, "Wi-Fi", { size: 34, bold: true, align: "center", tag: "H1" });
  const m = wifiQr(wifi);
  const step = Math.floor(SIDE / (m.length + 2 * MARGIN)); // um número inteiro de pontos: os quadradinhos ficam nítidos
  const side = step * (m.length + 2 * MARGIN);
  const [x0, y0] = [middle - side / 2, 204];
  pdf.rect(x0, y0, side, side, { fill: "#ffffff" });
  pdf.begin("Figure", { alt: `QR Code para entrar na rede ${wifi.rede}` });
  for (const [x, y, width] of bands(m)) pdf.rect(x0 + (x + MARGIN) * step, y0 + (y + MARGIN) * step, width * step, step, { fill: "#000000" });
  pdf.end();
  let y = y0 + side + 34;
  pdf.begin("P");
  for (const row of wrap(wifi.rede, pdf.W - 120, 26, true)) {
    pdf.text(middle, y, row, { size: 26, bold: true, align: "center" });
    y += 32;
  }
  pdf.end();
  pdf.text(middle, y + 4, "Aponte a câmera do celular para entrar.", { size: 15, color: "#5f6977", align: "center" });
  return pdf.build();
}
