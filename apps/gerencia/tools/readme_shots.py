"""Refaz as capturas de tela do README (docs/*.png) a partir da prévia, com os dados de exemplo (inventados).
Uso: python3 tools/build_preview.py && python3 tools/readme_shots.py   (precisa do playwright)

Celular de 390x844 (PNG 780x1688), tema escuro. O relógio fica parado em DIA, para as capturas saírem iguais a cada vez:
o exemplo é montado a partir de hoje, e a Cor do dia desse dia é o Azul, a cor do GerencIA."""
import os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW_SHOT = "file://" + os.path.join(ROOT, "preview", "gerencia-previa.html")
DOCS = os.path.join(ROOT, "docs")
DAY = "2026-11-18T10:00:00-03:00"
# o aviso "Exemplo. Para usar os seus valores, apague o exemplo." só existe na prévia
NO_NOTICE = ".example { display: none !important; }"

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark",
                    locale="pt-BR", timezone_id="America/Sao_Paulo")
    pg.clock.set_fixed_time(DAY)
    pg.goto(PREVIEW_SHOT)
    pg.add_style_tag(content=NO_NOTICE)
    pg.wait_for_timeout(1500)
    remove = lambda name: (pg.wait_for_timeout(700), pg.screenshot(path=os.path.join(DOCS, name)))
    remove("inicio.png")
    pg.click('#nav [data-v="caixa"]')
    pg.wait_for_timeout(400)
    pg.click('#app [data-a="cx-modo"][data-v="fluxo"]')
    remove("caixa.png")
    pg.click('#nav [data-v="investimentos"]')
    pg.wait_for_timeout(400)
    # a Evolução é um cartão da mesma tela, embaixo da Carteira
    pg.evaluate("document.querySelector('#inv-evolucao').scrollIntoView({ block: 'start', behavior: 'instant' }); scrollBy({ top: -18, behavior: 'instant' })")
    remove("invest.png")
    # Conversar com a IA, no Início: uma pergunta e um gasto, com o cartão de Confirmar
    pg.click('#nav [data-v="inicio"]')
    pg.wait_for_timeout(400)
    pg.locator('.header [data-a="chat"]').first.click()
    pg.wait_for_selector(".ch-empty")
    for text in ["Quais são as próximas contas?", "Gastei 45 no mercado no cartão"]:
        pg.fill("#ch-txt", text)
        pg.click('[data-a="ch-enviar"]')
        pg.wait_for_timeout(1200)
    remove("chat.png")
    b.close()
print("capturas em", DOCS)
