"""O que os três relatórios têm igual: os ícones, os cartões do alto e o pé do PDF."""
from shared import pdf_partes
import html
import math
from shared import pdf
import re
from functools import wraps

from services import calc

# o ícone do app (icon.svg), com o $ na cor do app
ICONE_SVG = ('<svg class="ic" viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="14" fill="#0c0f13"/>'
             '<rect x="10" y="17" width="21" height="30" rx="3" fill="#1b2129"/><rect x="10" y="17" width="21" height="15" rx="3" fill="#262d37"/>'
             '<rect x="33" y="17" width="21" height="30" rx="3" fill="#1b2129"/><rect x="33" y="17" width="21" height="15" rx="3" fill="#262d37"/>'
             '<text x="20.5" y="41.5" font-family="Barlow Condensed,Arial Narrow,sans-serif" font-weight="700" font-size="25" text-anchor="middle" fill="#f3f5f8">R</text>'
             '<text x="43.5" y="41.5" font-family="Barlow Condensed,Arial Narrow,sans-serif" font-weight="700" font-size="25" text-anchor="middle" fill="var(--a)">$</text>'
             '<rect x="10" y="31.3" width="44" height="1.4" fill="#05070a"/></svg>')
# no fim do relatório, a marca da CorrerIA Code como no Mais › Sobre (a mesma do ResolvIA e do InventarIA): o raio no
# quadrado inclinado na cor do app, Correr IA Code e DESENVOLVIMENTO DE SOFTWARES
MARCA = ('<footer class="marca"><span class="raio" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M'
         + "L".join(f"{x} {y}" for x, y in pdf_partes.RAIO) + 'Z"/></svg></span><span><b class="nome">Correr<i>IA</i> Code</b>'
         '<small>desenvolvimento de softwares</small></span></footer>')
# Baixar PDF: a página fica num quadro da página do Home Assistant, e o app do Home Assistant no Android só baixa o que
# a página de cima pede (o link do quadro não faz nada lá). O link vai para lá e é clicado, como o Home Assistant faz
# com os backups (mesma origem, pelo ingress); sem isso (outra origem, sem quadro), o link baixa como sempre. O mesmo
# do ResolvIA (lib/report.js) e do InventarIA.
BAIXAR = ("try{var d=window.top.document,a=d.createElement('a');a.href=this.href;a.download=this.getAttribute('download')||'';a.target='_blank';"
          "a.style.display='none';d.body.appendChild(a);a.dispatchEvent(new MouseEvent('click'));d.body.removeChild(a);var b=this.querySelector('span')||this;"
          "b.textContent='Baixando…';setTimeout(function(){b.textContent='Baixar PDF'},4000);return false}catch(e){return true}")
# Os ícones da página (os mesmos da tela): cada seção, o Voltar e o Baixar PDF
ICONES_REL = {
    "trend": '<path d="m3 17 6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "bank": '<path d="M3 9.5 12 4l9 5.5"/><path d="M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18"/>',
    "sofa": '<path d="M5 10V7a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v3"/><path d="M3 18v-6a2 2 0 0 1 4 0v2h10v-2a2 2 0 0 1 4 0v6z"/><path d="M5 18v2M19 18v2"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    "back": '<path d="m15 6-6 6 6 6"/>',
    "download": '<path d="M12 4v11m-5-5 5 5 5-5"/><path d="M5 20h14"/>',
}


def svg_rel(nome):
    return (f'<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONES_REL.get(nome, ICONES_REL["trend"])}</svg>')


def icone_secao(titulo):
    """O ícone de uma seção do relatório: o dinheiro, os bens, de uma pessoa (de terceiros) e Por banco."""
    return "bank" if titulo == "Por banco" else "sofa" if titulo.startswith("Bens") else "user" if titulo.startswith("De ") else "trend"


RODAPE = "CorrerIA Code · desenvolvimento de softwares"  # quem faz o app (o mesmo do Mais › Sobre)


def valor_junto(pagina):
    """O «R$» de uma página do Relatório preso ao número (o espaço que não quebra), como no brl da tela: ele não fica
    sozinho no fim da linha. O PDF e os textos das ferramentas seguem com o espaço comum."""
    @wraps(pagina)
    def junto(*a, **k):  # a página sai em bytes (UTF-8)
        return re.sub(rb"(R|US)\$ (?=\d)", b"\\1$\xc2\xa0", pagina(*a, **k))
    return junto


def _icone_pdf(doc, x, y, tam, cor):
    """O ícone do app (o mesmo do icon.svg: R$ em duas plaquinhas), com o $ na cor do app."""
    s = tam / 64
    hx = pdf.cor_rgb
    doc.retangulo(x, y, tam, tam, borda=hx("#2b333e"), fundo=hx("#0c0f13"), esp=0.6, raio=14 * s)
    for tx in (10, 33):
        doc.retangulo(x + tx * s, y + 17 * s, 21 * s, 30 * s, fundo=hx("#1b2129"), raio=3 * s)
        doc.retangulo(x + tx * s, y + 17 * s, 21 * s, 15 * s, fundo=hx("#262d37"), raio=3 * s)
    doc.texto(x + 20.5 * s, y + 41 * s, "R", 23 * s, True, hx("#f3f5f8"), "centro")
    doc.texto(x + 43.5 * s, y + 41 * s, "$", 23 * s, True, cor, "centro")
    doc.retangulo(x + 10 * s, y + 31.3 * s, 44 * s, 1.4 * s, fundo=hx("#05070a"))


def _brl_sinal(v):
    """R$ com o sinal de menos quando perde; perto de zero, um traço."""
    if abs(v) < 0.005:
        return "—"
    return calc.fmt_brl(v)


# as cores do PDF (sempre claro): o texto, o cinza, as linhas e o fundo do cartão
PDF_TXT, PDF_MUT, PDF_LIN, PDF_LIN2 = (0.08, 0.10, 0.13), (0.36, 0.40, 0.45), (0.85, 0.87, 0.90), (0.92, 0.93, 0.95)


def _pdf_cartao(doc, M, W, COR, LETRA, titulo, linha):
    return pdf_partes.alto(doc, M, W, COR, LETRA, "Gerenc", "finanças", titulo, [linha], _icone_pdf) + 14


ICONES_REL.update({
    "gift": '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5C10 3 12 8 12 8s2-5 4.5-5a2.5 2.5 0 0 1 0 5"/>',
    "plane": '<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>',
    "percent": '<path d="M19 5 5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "wallet": '<path d="M4 7h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a1 1 0 0 1-1-1V7Z"/><path d="M4 7V6a2 2 0 0 1 2-2h10"/>',
})
ICONES_REL.update({
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "bulb": '<path d="M9 18h6M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2Z"/>',
})
# Cada número do resumo com o seu ícone, o nome em cima e o número embaixo; o que conta quantos de um total («2 de 5»), com o anel dos Remédios de
# hoje da CronologIA
IC_RESUMO = {"Patrimônio": "wallet", "Investido": "trend", "Bens": "sofa", "De terceiros": "user", "Benefícios": "gift",
             "Saldo para usar": "wallet", "Milhas": "plane", "Metas que já dão": "target", "Investimentos no alvo": "trend",
             "Promoções": "percent", "Sobra com as dicas": "bulb"}
DE_TOTAL_RE = re.compile(r"^(\d+) de (\d+)$")


def anel_rel(feitos, total):
    """O anel de quantos de quantos: «feitos/total» no meio, verde com todos."""
    c, v, rot = 2 * math.pi * 15, min(1, feitos / total) if total else 1, f"{feitos}/{total}"
    fg = f'<circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="{v * c:.2f} {c:.2f}"/>' if v > 0 else ""
    return (f'<span class="anel{" ok" if v >= 1 else ""}{" longo" if len(rot) > 5 else ""}" role="img" aria-label="{feitos} de {total}">'
            f'<svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/>{fg}</svg><b>{rot}</b></span>')


def quadro_resumo(nome, valor):
    """Um número do resumo do relatório (a página e a tela do app): o ícone e o nome em cima, o número embaixo."""
    e, m = html.escape, DE_TOTAL_RE.match(str(valor))
    topo = f'<span class="hic">{svg_rel(IC_RESUMO.get(nome, "trend"))}</span><span class="rt">{e(nome)}</span>'
    if m:
        return f'<div class="com-anel">{topo}<b>{m[1]}</b>{anel_rel(int(m[1]), int(m[2]))}</div>'
    # um milhão ou mais (R$ 1.218.500,00) não cabia no cartão de duas colunas do celular: a letra um pouco menor
    return f"<div>{topo}<b{' class=longo' if len(str(valor)) > 14 else ''}>{e(str(valor))}</b></div>"
