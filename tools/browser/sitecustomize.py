"""BROWSER=firefox ou webkit (o motor do Safari): os visuais, que pedem o Chromium, abrem o outro navegador, sem mudar nenhum deles.

O tools/test.py põe esta pasta no PYTHONPATH, e o Python a carrega sozinho. Só o que é do Chromium sai do pedido (as opções da linha de comando, o
canal, a permissão que o outro não tem); o que usa o protocolo do Chromium (new_cdp_session) não roda nos outros: esse visual não entra na lista deles
(o BROWSERS do tools/ci_plan.py)."""
import importlib.abc
import importlib.util
import os
import sys

NAME = os.environ.get("BROWSER", "")
PERMISSIONS = {"geolocation", "notifications"}  # as que os três têm
# o microfone e a câmera de mentira do Firefox, como as opções do Chromium; o WebKit do Playwright não tem nenhum
FAKE_DEVICES = {"media.navigator.streams.fake": True, "media.navigator.permission.disabled": True}
# no celular, o módulo só aceita o foco num campo que a pessoa tocou (o phone-keyboard.js), e o fill() e o press() destes dois põem o foco sem tocar
TOUCH = "(e) => e.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, composed: true }))"
# o WebKit do computador não deixa a página criar um toque (new Touch), com que os visuais arrastam o dedo; no iPhone, deixa
MAKE_TOUCH = """(() => { try { new Touch({ identifier: 1, target: document.documentElement }); } catch {
  window.Touch = function (o) { Object.assign(this, o); };
  window.TouchEvent = class extends UIEvent { constructor(name, { touches = [], targetTouches = [], changedTouches = [], ...o } = {}) { super(name, o); for (const [k, v] of Object.entries({ touches, targetTouches, changedTouches })) Object.defineProperty(this, k, { value: v }); } };
} })()"""
# o Firefox ignora os arquivos de um colar de mentira (new ClipboardEvent), com que os visuais colam uma foto; no de verdade, eles vêm
MAKE_PASTE = """(() => { const Real = window.ClipboardEvent; window.ClipboardEvent = class extends Real { constructor(name, o = {}) { super(name, o); if (o.clipboardData) Object.defineProperty(this, 'clipboardData', { value: o.clipboardData }); } }; })()"""


def swap(api):
    """Troca o navegador na API do Playwright (a sync_api ou a async_api)."""
    def without(cls, method, clean, then=lambda made: made):
        original = getattr(cls, method)
        setattr(cls, method, lambda self, *args, **options: then(original(self, *args, **clean(options))))

    def with_gestures(made):  # na sync_api, a resposta já é o contexto ou a página
        if hasattr(made, "add_init_script"):
            made.add_init_script(MAKE_TOUCH if NAME == "webkit" else MAKE_PASTE)
        return made

    def launch(options):
        options = {k: v for k, v in options.items() if k not in ("args", "channel", "ignore_default_args", "chromium_sandbox")}
        return {**options, "firefox_user_prefs": FAKE_DEVICES} if NAME == "firefox" else options

    def context(options):
        if NAME == "firefox":
            options.pop("is_mobile", None)
        if options.get("permissions"):
            options["permissions"] = [p for p in options["permissions"] if p in PERMISSIONS]
        return options

    api.Playwright.chromium = property(lambda self: getattr(self, NAME))
    without(api.BrowserType, "launch", launch)
    without(api.Browser, "new_context", context, with_gestures)
    without(api.Browser, "new_page", context, with_gestures)
    grant = api.BrowserContext.grant_permissions
    api.BrowserContext.grant_permissions = lambda self, permissions, **options: grant(self, [p for p in permissions if p in PERMISSIONS], **options)

    if api.__name__ == "playwright.sync_api":
        def touched(method):
            original = getattr(api.Locator, method)

            def write(self, value, **options):
                self.evaluate(TOUCH, timeout=options.get("timeout"))
                original(self, value, **options)
            setattr(api.Locator, method, write)
        for method in ("fill", "press", "press_sequentially", "type"):
            touched(method)


class Finder(importlib.abc.MetaPathFinder):
    """Troca na hora em que o teste importa o Playwright: os outros programas em Python não esperam por ele."""

    def find_spec(self, name, path=None, target=None):
        if name not in ("playwright.sync_api", "playwright.async_api"):
            return None
        sys.meta_path.remove(self)
        spec = importlib.util.find_spec(name)
        sys.meta_path.insert(0, self)
        load = spec.loader.exec_module

        def exec_module(module):
            load(module)
            swap(module)
        spec.loader.exec_module = exec_module
        return spec


if NAME in ("firefox", "webkit"):
    sys.meta_path.insert(0, Finder())
