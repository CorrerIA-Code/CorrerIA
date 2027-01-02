import difflib, os, subprocess, sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(R / "tools"))
import compare_screens as C, manual_shots as M
from playwright.sync_api import sync_playwright
out = tempfile.mkdtemp()
subprocess.run([sys.executable, str(R / "site/demo/build.py"), out], check=True, stdout=subprocess.DEVNULL)
TEXT = """() => { const out = []; const go = (n) => { if (n.nodeType === 3) { const t = n.textContent.replace(/\\s+/g, ' ').trim(); if (t && n.parentElement && n.parentElement.getClientRects().length && !/^(STYLE|SCRIPT|OPTION|TITLE)$/.test(n.parentElement.tagName)) out.push(t); return; } for (const c of (n.shadowRoot || n).childNodes) go(c); if (n.tagName === 'SLOT') n.assignedNodes().forEach(go); }; go(document.body); return out; }"""
with sync_playwright() as p:
    b, base = M.browser(p), M.serve(out)
    for app in ('inventaria', 'economia'):
        page = M.open_app(b, base, app, now=C.NOW)
        ways = {"inventaria": ["Agora", "Buscar", "Consumíveis", "Bens"], "economia": ["Agora", "Ofertas"]}[app]
        page.context.close()
        other = {w: next((x for x in ways if x != w), None) for w in ways}
        for w in ways[:9]:
            page = None
            try:
                c = M.open_app
                # relógio que anda, instalado antes da página
                new = b.new_context
                page = M.open_app(b, base, app)
                page.clock.install(time="2026-12-29T23:57:30-03:00"); page.reload(); page.wait_for_timeout(800)
                page.evaluate("() => window.__house()"); page.clock.run_for(1500); page.wait_for_timeout(300)
                M.clean(page); page.evaluate("(w) => [...document.querySelectorAll('nav button, nav a, .tabs button, .tabbar button')].find((b) => b.getClientRects().length && b.textContent.includes(w)).click()", w); page.clock.run_for(1500); page.wait_for_timeout(400)
                a = page.evaluate(TEXT)
                for _ in range(8): page.clock.run_for(30000); page.wait_for_timeout(60)
                page.evaluate("() => { dispatchEvent(new Event('focus')); document.dispatchEvent(new Event('visibilitychange')); }"); page.clock.run_for(1000); page.wait_for_timeout(300)
                t1 = page.evaluate(TEXT); h = page.evaluate("() => new Date().toString()")
                for x in (other[w], w): page.evaluate("(w) => [...document.querySelectorAll('nav button, nav a, .tabs button, .tabbar button')].find((b) => b.getClientRects().length && b.textContent.includes(w)).click()", x); page.clock.run_for(1500); page.wait_for_timeout(300)
                t2 = page.evaluate(TEXT)
                d = [l for l in difflib.unified_diff(t1, t2, lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
                print([x for x in a if "dia" in x or "hoje" in x.lower() or "amanhã" in x][:12]); print(f"{app} › {w} [{h[:24]}] virou sozinha: {a != t1}; parada até tocar: {len(d)}", d[:14])
            except Exception as e:
                print(f"{app} › {w} erro {str(e)[:160]!r}")
            finally:
                if page: page.context.close()
    b.close()
