"""Monta preview/gerencia-previa.html: o app inteiro num arquivo só, com dados de exemplo (window.GERENCIA_DEMO),
para abrir sem servidor (ou publicar como página). Uso: python3 tools/build_preview.py [saida.html]"""
import base64
import json
import os
import re
import sys
from pathlib import Path

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "app"))
from shared import release_notes  # noqa: E402  (o Sobre › Novidades da versão, do CHANGELOG.md, como o servidor)
W = os.path.join(RAIZ, "app", "www")
SAIDA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "preview", "gerencia-previa.html")

css = Path(os.path.join(W, "styles.css")).read_text(encoding="utf-8")
js = Path(os.path.join(W, "app.js")).read_text(encoding="utf-8")
# as caixas de seleção no visual do app (o mesmo arquivo dos outros apps), antes do app: o Voltar dela vem primeiro
caixas = Path(os.path.join(W, "select-sheet.js")).read_text(encoding="utf-8")
# os campos de texto que a pessoa aumenta (o mesmo arquivo dos outros apps)
campos = Path(os.path.join(W, "text-areas.js")).read_text(encoding="utf-8")
# o Abrir tudo e o Fechar tudo (o mesmo arquivo dos outros apps)
dobrar = Path(os.path.join(W, "fold-all.js")).read_text(encoding="utf-8")
# a tela numa aba nova pelo botão do meio (o mesmo arquivo dos outros apps)
abanova = Path(os.path.join(W, "new-tab.js")).read_text(encoding="utf-8")
# as teclas do computador e o que a tela diz ao leitor de tela (os mesmos arquivos dos outros apps)
accessibility, keys = (Path(os.path.join(W, name)).read_text(encoding="utf-8") for name in ("accessibility.js", "keyboard-keys.js"))
# o que a casa tem, com ou sem o Home Assistant (o mesmo arquivo dos outros apps)
appsdosite = Path(os.path.join(W, "site-apps.js")).read_text(encoding="utf-8")
# o Abrir do «Como faço para…?» (o mesmo arquivo dos outros apps)
abrecaminho = Path(os.path.join(W, "open-path.js")).read_text(encoding="utf-8")
# o texto dos botões que nunca corta (o mesmo arquivo dos outros apps)
semcorte = Path(os.path.join(W, "no-clipping.js")).read_text(encoding="utf-8")
# o fundo e os cartões do tema do Home Assistant (o mesmo arquivo dos outros apps)
tema = Path(os.path.join(W, "ha-theme.js")).read_text(encoding="utf-8")
assert "</script" not in js and "</script" not in caixas and "</script" not in campos and "</script" not in tema and "</script" not in semcorte


def embute(m):
    b64 = base64.b64encode(Path(os.path.join(W, "fonts", m.group(1) + ".woff2")).read_bytes()).decode()
    return f'url("data:font/woff2;base64,{b64}") format("woff2")'


css = re.sub(r'url\("fonts/([\w-]+)\.woff2"\) format\("woff2"\), url\("fonts/[\w-]+\.woff"\) format\("woff"\)', embute, css)
assert "fonts/" not in css
# a logo da abertura, como na página do app
opening = re.search(r"<style data-opening>.*?</div>", Path(os.path.join(W, "index.html")).read_text(encoding="utf-8"), re.S).group(0)
versoes = json.dumps(release_notes.ler(), ensure_ascii=False).replace("</", "<\\/")
html = f'''<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>GerencIA</title>
<meta name="theme-color" content="#111111">
{opening}
<style>
{css}
</style>
<main id="app"></main>
<nav id="nav" aria-label="Menu principal"><div class="in"></div></nav>
<div id="folhas"></div>
<div id="toast" role="status"></div>
<input type="file" id="arquivo" accept=".zip,.json" hidden>
<script>window.GERENCIA_DEMO = true; window.GERENCIA_NOVIDADES = {versoes};</script>
<script>
{caixas}
</script>
<script>
{tema}
</script>
<script>
{campos}
</script>
<script>
{accessibility}
</script>
<script>
{keys}
</script>
<script>
{abanova}
</script>
<script>
{appsdosite}
</script>
<script>
{abrecaminho}
</script>
<script>
{dobrar}
</script>
<script>
{semcorte}
</script>
<script>
{js}
</script>
'''
os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
Path(SAIDA).write_text(html, encoding="utf-8")
print(SAIDA, len(html), "bytes")
