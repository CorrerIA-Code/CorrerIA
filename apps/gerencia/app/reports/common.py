"""O que os três relatórios têm igual: os ícones, os cartões do alto e o pé do PDF."""
from shared import pdf_parts
import html
import math
from shared import pdf
import re
from functools import wraps

from services import calc

# o ícone do app (icon.svg), com o $ na cor do app
SVG_ICON = ('<svg class="ic" viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="14" fill="#0c0f13"/>'
             '<rect x="10" y="17" width="21" height="30" rx="3" fill="#1b2129"/><rect x="10" y="17" width="21" height="15" rx="3" fill="#262d37"/>'
             '<rect x="33" y="17" width="21" height="30" rx="3" fill="#1b2129"/><rect x="33" y="17" width="21" height="15" rx="3" fill="#262d37"/>'
             '<text x="20.5" y="41.5" font-family="Barlow Condensed,Arial Narrow,sans-serif" font-weight="700" font-size="25" text-anchor="middle" fill="#f3f5f8">R</text>'
             '<text x="43.5" y="41.5" font-family="Barlow Condensed,Arial Narrow,sans-serif" font-weight="700" font-size="25" text-anchor="middle" fill="var(--a)">$</text>'
             '<rect x="10" y="31.3" width="44" height="1.4" fill="#05070a"/></svg>')
# no fim do relatório, a marca CorrerIA Code como no Mais › Sobre (a mesma do ResolvIA e do InventarIA): o raio no
# quadrado inclinado na cor do app, Correr IA Code e DESENVOLVIMENTO DE SOFTWARES
BRAND = ('<footer class="marca"><span class="raio" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M'
         + "L".join(f"{x} {y}" for x, y in pdf_parts.RADIUS) + 'Z"/></svg></span><span><b class="nome">Correr<i>IA</i> Code</b>'
         '<small>desenvolvimento de softwares</small></span></footer>')
# Baixar PDF: a página fica num quadro da página do Home Assistant, e o app dele no Android só baixa o que a página de cima pede. O link vai
# para lá e é clicado (mesma origem, pelo ingress); sem isso, o link baixa daqui mesmo. Igual no ResolvIA e no InventarIA.
DOWNLOAD = ("try{var d=window.top.document,a=d.createElement('a');a.href=this.href;a.download=this.getAttribute('download')||'';a.target='_blank';"
          "a.style.display='none';d.body.appendChild(a);a.dispatchEvent(new MouseEvent('click'));d.body.removeChild(a);var b=this.querySelector('span')||this;"
          "b.textContent='Baixando…';setTimeout(function(){b.textContent='Baixar PDF'},4000);return false}catch(e){return true}")
# Os ícones da página (os mesmos da tela): cada seção, o Voltar e o Baixar PDF
REPORT_ICONS = {
    "trend": '<path d="M16 7h6v6"/><path d="m22 7-8.5 8.5-5-5L2 17"/>',
    "bank": '<path d="M3 22h18M6 18v-7M10 18v-7M14 18v-7M18 18v-7"/><path d="m12 2 8 5H4z"/>',
    "car": '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
    "user": '<circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/>',
    "back": '<path d="m15 18-6-6 6-6"/>',
    "download": '<path d="M12 15V3"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/>',
}


def svg_rel(name):
    return (f'<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{REPORT_ICONS.get(name, REPORT_ICONS["trend"])}</svg>')


def section_icon(title):
    """O ícone de uma seção do relatório: o dinheiro, os bens, de uma pessoa (de terceiros) e Por banco."""
    return "bank" if title == "Por banco" else "car" if title.startswith("Bens") else "user" if title.startswith("De ") else "trend"


FOOTER = "CorrerIA Code · desenvolvimento de softwares"  # quem faz o app (o mesmo do Mais › Sobre)


def value_together(page):
    """O «R$» de uma página do Relatório preso ao número (o espaço que não quebra), como no brl da tela: ele não fica
    sozinho no fim da linha. O PDF e os textos das ferramentas seguem com o espaço comum."""
    @wraps(page)
    def together(*a, **k):  # a página sai em bytes (UTF-8)
        return re.sub(rb"(R|US)\$ (?=\d)", b"\\1$\xc2\xa0", page(*a, **k))
    return together


def _pdf_icon(doc, x, y, size, color):
    """O ícone do app (o mesmo do icon.svg: R$ em duas plaquinhas), com o $ na cor do app."""
    s = size / 64
    hx = pdf.rgb_color
    doc.rectangle(x, y, size, size, border=hx("#2b333e"), background=hx("#0c0f13"), esp=0.6, radius=14 * s)
    for tx in (10, 33):
        doc.rectangle(x + tx * s, y + 17 * s, 21 * s, 30 * s, background=hx("#1b2129"), radius=3 * s)
        doc.rectangle(x + tx * s, y + 17 * s, 21 * s, 15 * s, background=hx("#262d37"), radius=3 * s)
    with doc.artifact():  # as duas letras do ícone
        doc.text(x + 20.5 * s, y + 41 * s, "R", 23 * s, True, hx("#f3f5f8"), "centro")
        doc.text(x + 43.5 * s, y + 41 * s, "$", 23 * s, True, color, "centro")
    doc.rectangle(x + 10 * s, y + 31.3 * s, 44 * s, 1.4 * s, background=hx("#05070a"))


def _brl_sign(v):
    """R$ com o sinal de menos quando perde; perto de zero, um traço."""
    if abs(v) < 0.005:
        return "—"
    return calc.fmt_brl(v)


# as cores do PDF (sempre claro): o texto, o cinza, as linhas e o fundo do cartão
PDF_TXT, PDF_MUTED, PDF_LIN, PDF_LIN2 = (0.08, 0.10, 0.13), (0.36, 0.40, 0.45), (0.85, 0.87, 0.90), (0.92, 0.93, 0.95)


def _pdf_card(doc, M, W, COLOR, FONT, title, row):
    return pdf_parts.top_edge(doc, M, W, COLOR, FONT, "Gerenc", "finanças", title, [row], _pdf_icon) + 14


REPORT_ICONS.update({
    "gift": '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5C10 3 12 8 12 8s2-5 4.5-5a2.5 2.5 0 0 1 0 5"/>',
    "plane": '<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>',
    "percent": '<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
    "calendar": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/>',
    "wallet": '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
})
REPORT_ICONS.update({
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "bulb": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
})
# Cada número do resumo com o seu ícone, o nome em cima e o número embaixo; o que conta quantos de um total («2 de 5»), com o anel dos Remédios de
# hoje da CronologIA
IC_SUMMARY = {"Patrimônio": "wallet", "Investido": "trend", "Bens": "car", "De terceiros": "user", "Benefícios": "gift",
             "Saldo para usar": "wallet", "Milhas": "plane", "Metas que já dão": "target", "Investimentos no alvo": "trend",
             "Promoções": "percent", "Sobra com as dicas": "bulb"}
OF_TOTAL_RE = re.compile(r"^(\d+) de (\d+)$")


def ring_rel(done, total):
    """O anel de quantos de quantos: «feitos/total» no meio, verde com todos."""
    c, v, label_text = 2 * math.pi * 15, min(1, done / total) if total else 1, f"{done}/{total}"
    fg = f'<circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="{v * c:.2f} {c:.2f}"/>' if v > 0 else ""
    return (f'<span class="anel{" ok" if v >= 1 else ""}{" longo" if len(label_text) > 5 else ""}" role="img" aria-label="{done} de {total}">'
            f'<svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/>{fg}</svg><b>{label_text}</b></span>')


def board_summary(name, value):
    """Um número do resumo do relatório (a página e a tela do app): o ícone e o nome em cima, o número embaixo."""
    e, m = html.escape, OF_TOTAL_RE.match(str(value))
    top = f'<span class="hic">{svg_rel(IC_SUMMARY.get(name, "trend"))}</span><span class="rt">{e(name)}</span>'
    if m:
        return f'<div class="com-anel">{top}<b>{m[1]}</b>{ring_rel(int(m[1]), int(m[2]))}</div>'
    # um milhão ou mais não cabe no cartão de duas colunas do celular: a letra um pouco menor
    return f"<div>{top}<b{' class=longo' if len(str(value)) > 14 else ''}>{e(str(value))}</b></div>"
