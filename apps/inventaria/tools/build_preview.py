#!/usr/bin/env python3
"""Monta a prévia do app (uma página só, para abrir no navegador ou publicar): a mesma interface, com o
servidor imitado em memória (preview/preview.js), os dados e as fotos de uma casa.

Uso: tools/build_preview.py <pasta-de-saida> [pasta-da-casa]
A casa padrão é a de teste (tests/fixtures/home, inventada). Para ver a sua, passe uma pasta com
inventario.json, photos/ e thumbs/ (um backup .zip descompactado), e não publique o resultado.
"""
import ast
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = f"{ROOT}/app/web"
SEED = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else f"{ROOT}/tests/fixtures/home"
OUT = sys.argv[1]

html = Path(f"{WEB}/index.html").read_text(encoding="utf-8")
css = Path(f"{WEB}/style.css").read_text(encoding="utf-8")
app = Path(f"{WEB}/app.js").read_text(encoding="utf-8")
# as caixas de seleção no visual do app (o mesmo arquivo dos outros apps), antes do app: o Voltar dela vem primeiro
speakers = Path(f"{WEB}/select-sheet.js").read_text(encoding="utf-8")
# os campos de texto que a pessoa aumenta (o mesmo arquivo dos outros apps)
fields = Path(f"{WEB}/text-areas.js").read_text(encoding="utf-8")
# o que a tela diz ao leitor de tela e as teclas (os mesmos arquivos dos outros apps), nesta ordem
accessibility, keys = (Path(f"{WEB}/{name}").read_text(encoding="utf-8") for name in ("accessibility.js", "keyboard-keys.js"))
# o Abrir tudo e o Fechar tudo (o mesmo arquivo dos outros apps)
fold = Path(f"{WEB}/fold-all.js").read_text(encoding="utf-8")
# a tela numa aba nova pelo botão do meio (o mesmo arquivo dos outros apps)
newtab = Path(f"{WEB}/new-tab.js").read_text(encoding="utf-8")
# o que a casa tem, com ou sem o Home Assistant (o mesmo arquivo dos outros apps)
appsdosite = Path(f"{WEB}/site-apps.js").read_text(encoding="utf-8")
# o Abrir do «Como faço para…?» (o mesmo arquivo dos outros apps)
openpath = Path(f"{WEB}/open-path.js").read_text(encoding="utf-8")
# o texto dos botões que nunca corta (o mesmo arquivo dos outros apps)
nocut = Path(f"{WEB}/no-clipping.js").read_text(encoding="utf-8")
# o código de barras de um produto, com a validade e o lote (o mesmo arquivo do EconomIA)
gs1 = Path(f"{WEB}/gs1.js").read_text(encoding="utf-8")
tag_reader = Path(f"{WEB}/tag-reader.js").read_text(encoding="utf-8")
# o fundo e os cartões do tema do Home Assistant (o mesmo arquivo dos outros apps)
theme_name = Path(f"{WEB}/ha-theme.js").read_text(encoding="utf-8")
law = json.dumps(json.loads(Path(f"{ROOT}/app/tables/consumer-law.json").read_text(encoding="utf-8")), ensure_ascii=False)
life = ast.literal_eval(re.search(r"^LIFE = (\{.*\})$", Path(f"{ROOT}/app/services/repair_or_replace.py").read_text(encoding="utf-8"), re.M)[1])
# o dia e a fonte de cada tabela do cartão Tabelas; o do limite do Google é o da leitura das fotos
tables = {name: json.loads(Path(f"{ROOT}/app/tables/{name}.json").read_text(encoding="utf-8")) for name in ("receipt-portals", "payment-codes", "product-codes", "google-limits")}
days = {name: {"conferida": x["updated"], "fonte": x["source"]} for name, x in tables.items()}
days["google-limits"] = {"conferida": tables["google-limits"]["data"]["servicos"]["fotos"]["lido"], "fonte": tables["google-limits"]["data"]["servicos"]["fotos"]["fonte"]}
prev = f"const LAW = {law};\nconst TABLE_DAYS = {json.dumps(days)};\nconst LIFE = {json.dumps(life)};\n" + "".join(Path(f"{ROOT}/preview/{n}.js").read_text(encoding="utf-8") for n in ("vehicle", "preview"))
version = re.search(r'^version:\s*"?([^"\s]+)"?\s*$', Path(f"{ROOT}/config.yaml").read_text(encoding="utf-8"), re.M).group(1)  # a versão fica só no config.yaml

# fontes: na prévia vêm do Google Fonts (mesma família Barlow)
css = re.sub(r"@font-face \{[^}]*\}\n", "", css)
css += """
/* aviso da prévia */
.pv-note { display: flex; gap: 10px; align-items: center; justify-content: center; flex-wrap: wrap; padding-block: 8px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
  background: var(--tag-soft); color: var(--ink); font-size: 14px; text-align: center; border-bottom: 1px solid var(--line); }
.pv-note a { font-weight: 600; }
"""

body = html[html.index("<svg width=\"0\""):html.index("<script src=\"select-sheet.js")]
body = body.replace('<div class="app">', '<div class="pv-note" role="note">Prévia do InventarIA: dá para clicar em tudo, mas as alterações ficam só nesta tela.</div>\n<div class="app">', 1)
theme = re.search(r"<script>try\{.*?</script>", html).group(0)
opening = re.search(r"<style data-opening>.*?</div>", html, re.S).group(0)  # a logo da abertura, como na página do app

page = f"""<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<title>Prévia do InventarIA</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&amp;family=Barlow+Condensed:wght@500;600;700&amp;family=Caveat:wght@400;700&amp;display=swap">
{theme}
{opening}
<style>
{css}
</style>
{body}
<script>
{speakers}
</script>
<script>
{theme_name}
</script>
<script>
{fields}
</script>
<script>
{accessibility}
</script>
<script>
{keys}
</script>
<script>
{newtab}
</script>
<script>
{appsdosite}
</script>
<script>
{openpath}
</script>
<script>
{fold}
</script>
<script>
{nocut}
</script>
<script>
{gs1}
</script>
<script>
{tag_reader}
</script>
<script>
{prev}
</script>
<script>
{app}
</script>
"""
page = page.replace("%%V%%", version)
sys.path.insert(0, f"{ROOT}/app")
from shared import release_notes  # noqa: E402  (Sobre › Novidades da versão, do CHANGELOG.md, como o servidor)
page = page.replace('"%%NOVIDADES%%"', json.dumps(release_notes.read(), ensure_ascii=False).replace("</", "<\\/"))
os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/index.html", "w", encoding="utf-8") as f:
    f.write(page)
shutil.copyfile(f"{SEED}/inventario.json", f"{OUT}/data.json")
for sub in ("photos", "thumbs"):
    os.makedirs(f"{OUT}/{sub}", exist_ok=True)
    for n in os.listdir(f"{SEED}/{sub}"):
        dst = f"{OUT}/{sub}/{n}"
        if not os.path.exists(dst):
            shutil.copyfile(f"{SEED}/{sub}/{n}", dst)
print("page", len(page.encode()), "bytes")
