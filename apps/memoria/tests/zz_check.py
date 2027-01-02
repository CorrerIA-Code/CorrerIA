import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(permissions=["microphone", "notifications"]).new_page(); pg.goto(os.environ["MEMORIA_PREVIEW_URL"])
    print("taxa", pg.evaluate("""async () => { const r = []; for (const o of [{sampleRate: 16000}, {}]) try { const s = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true } }); const c = new AudioContext(o); r.push(c.sampleRate); const n = c.createMediaStreamSource(s); n.connect(c.destination); r.push('ligou'); } catch (e) { r.push(String(e)); } return r; }"""))
    print("avisos", pg.evaluate("() => [window.Notification && Notification.permission, !!window.PushManager, !!navigator.serviceWorker, typeof Notification !== 'undefined' && 'actions' in Notification.prototype]"))
    pg = b.new_context().new_page(); pg.goto(os.environ["MEMORIA_PREVIEW_URL"])
    print("sem permissão", pg.evaluate("async () => [window.Notification && Notification.permission, window.Notification && await Promise.race([Notification.requestPermission(), new Promise((r) => setTimeout(() => r('sem resposta'), 2500))])]"))
    b.close()
