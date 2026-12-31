"""Refaz as capturas do README (docs/*.png) com o servidor de verdade (app/server.py), os apps da família de
mentira (as ferramentas respondem textos inventados) e uma casa inventada (Ana, Beto, a Sala e a Cozinha).
Uso: python3 tools/readme_shots.py (precisa do playwright). Nada sai para a internet."""
import base64
import hashlib
import json
import os
import secrets
import sys
import threading
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from playwright.sync_api import sync_playwright  # noqa: E402

from tests.base import import_server, FakeGoal  # noqa: E402
S = import_server()
from integrations import apps  # noqa: E402
from tests.test_rounds import RoundApp, tool_def, WITH_ROOM  # noqa: E402

EXIT = os.path.join(ROOT, "docs")
HDR = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}
now = datetime.now().replace(second=0, microsecond=0)
iso = lambda m: (now - timedelta(minutes=m)).isoformat(timespec="seconds")  # noqa: E731

# os apps da família, com o assunto e as ferramentas de leitura que as capturas usam
APPS = {
    "cronologia": ("CronologIA", "agenda da família: compromissos, rotinas, remédios e recompensas",
                   [tool_def("resumo"), tool_def("agenda"), tool_def("cadastros", WITH_ROOM), tool_def("criar_compromisso", writes=True)],
                   {"cadastros": "TOTAL: 1\n- Regar as plantas (toda semana)", "agenda": "TOTAL: 0", "resumo": "TOTAL: 0"}),
    "gerencia": ("GerencIA", "finanças da casa: caixa, contas a pagar, cartões e investimentos",
                 [tool_def("resumo"), tool_def("lancamentos"), tool_def("lancar", writes=True)], {"resumo": "Saldo de hoje: R$ 2.340,00."}),
    "resolvia": ("ResolvIA", "listas de tarefas com prazos, pontos e repetição",
                 [tool_def("tarefas", WITH_ROOM), tool_def("criar_tarefa", writes=True)],
                 {"tarefas": "TOTAL: 2\n- Trocar a lâmpada do abajur (vence hoje)\n- Limpar o ar-condicionado"}),
    "inventario": ("InventarIA", "inventário da casa: cômodos, itens e valores",
                   [tool_def("resumo"), tool_def("buscar_itens", WITH_ROOM), tool_def("cadastrar_itens", writes=True)],
                   {"resumo": {"comodos": [{"nome": "Sala"}, {"nome": "Cozinha"}, {"nome": "Quarto"}], "opcoes": {"consumiveis": False}},
                    "buscar_itens": "TOTAL: 3\n- Sofá de 3 lugares\n- Televisão 55\"\n- Abajur"}),
    "economia": ("EconomIA", "lista de compras com o melhor preço perto de casa",
                 [tool_def("lista"), tool_def("por_na_lista", writes=True)], {"lista": "TOTAL: 2\n- Café\n- Detergente"}),
    "memoria": ("MemorIA", "cadernos de anotação que abrem na hora certa", [tool_def("resumo"), tool_def("buscar")], {"resumo": "3 blocos."}),
    "odisseia": ("OdisseIA", "filmes, séries, jogos e livros da casa", [tool_def("resumo"), tool_def("buscar")], {"resumo": "4 títulos."}),
}

CONVERSATION = [
    {"papel": "eu", "texto": "Quanto gastei com mercado este mês?", "em": iso(9)},
    {"papel": "ia", "texto": "Neste mês foram *R$ 612,30* em Mercado, em 7 compras. A maior foi de R$ 184,90 no dia 03.", "app": "GerencIA", "em": iso(9)},
    {"papel": "eu", "texto": "lança 45,90 de padaria no cartão do Banco Azul", "em": iso(8)},
    {"papel": "ia", "texto": "Vou fazer isto:\n- Lançar R$ 45,90 de Padaria hoje, no cartão do Banco Azul\n\nToque em *Sim* para confirmar.", "app": "GerencIA", "em": iso(8)},
    {"papel": "eu", "texto": "sim", "em": iso(7)},
    {"papel": "ia", "texto": "Feito!\n- Lançado: Padaria · R$ 45,90 · hoje · Mercado · Banco Azul · Ana (cartão de crédito, fatura de 10/12).", "app": "GerencIA", "em": iso(7)},
    {"papel": "eu", "texto": "o que tem na agenda amanhã?", "em": iso(2)},
    {"papel": "ia", "texto": "Amanhã:\n- *Dentista* às 15:00 (Ana)\n- Remédio do Beto às 20:00", "app": "CronologIA", "em": iso(2)},
]


def prepare():
    fakes = []
    for app, (name, subject, item_list, responses) in APPS.items():
        a = RoundApp(name, item_list, responses)
        fakes.append(a)
        os.makedirs(os.path.join(S.SHARE_DIR, app), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, app, "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": app, "nome": name, "assunto": subject, "url": a.url, "chave": a.key, "versao": "2.0.0",
                       "ferramentas": "/api/integracao/ferramentas"}, f)
    # as Rondas nascem desligadas, e a Cor do dia muda todo dia: aqui, a cor do app
    S.save_config({"rondas_on": True, "cor_dia": False, "mcp": True, "whatsapp": True, "endereco": "https://casa-exemplo.duckdns.org:8443",
                     "endereco_mcp": "https://casa-exemplo.duckdns.org", "numero_id": FakeGoal.NUMBER_ID, "token": "EAA-exemplo-" + "0" * 20,
                     "segredo": "segredo-de-exemplo-1234", "pessoas": {"person.ana": "5511987650001", "person.beto": "5521912340002"}})
    S.STATE.update(conta={"numero": "+55 11 4000-0000", "nome": "CorrerIA Code"}, conta_em=iso(30), ultimo_webhook=iso(5))
    with open(S.CONVERSATIONS_FILE, "w", encoding="utf-8") as f:
        json.dump({"tela": {"u-ana": {"atual": "c1", "lista": [{"id": "c1", "titulo": "Quanto gastei com mercado este mês?", "criada": iso(9),
                                                                "atualizada": iso(2), "mensagens": CONVERSATION}]}}}, f)
    S.move_to_rows()  # a conversa inventada no lugar em que o módulo a guarda hoje
    return fakes


def mcp_request():
    cli = S.AUT.record({"client_name": "Gemini", "redirect_uris": ["https://gemini.google.com/mcp/callback"], "token_endpoint_auth_method": "none"})
    v = secrets.token_urlsafe(48)
    d = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    S.AUT.ask_for({"response_type": ["code"], "client_id": [cli["client_id"]], "code_challenge": [d], "code_challenge_method": ["S256"]}, "https://x")


def main():
    meta = FakeGoal()
    fakes = prepare()
    with mock.patch.object(S, "GRAPH", meta.url), mock.patch.object(S, "APPS", apps.Apps(S.SHARE_DIR, S.log, cache=0)), \
            mock.patch.object(S, "ha_people", return_value=[{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}]):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}/"
        with sync_playwright() as pw:
            nav = pw.chromium.launch()

            def page(tab=None):
                pg = nav.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark", device_scale_factor=2, extra_http_headers=HDR)
                pg.goto(url)
                pg.wait_for_selector(".ch-msg.ai-mark")
                pg.wait_for_timeout(500)
                if tab:
                    pg.click('[data-a="mais"]')
                    pg.click('[data-a="opcoes"]')
                    pg.wait_for_selector(".tab-row")
                    pg.click(f'.tab-row [data-v="{tab}"]')
                    pg.wait_for_timeout(500)
                return pg

            pg = page()
            pg.screenshot(path=f"{EXIT}/conversa.png")
            # a Ronda da casa na Sala: o que o app tem e a pergunta (a IA simulada lê o app)
            pg.click('[data-a="rondas"]')
            pg.wait_for_selector(".ch-round-where .btn")
            pg.click(".ch-round-where .btn >> text=Sala")
            pg.wait_for_selector(".ch-round-t >> text=Sala")
            pg.wait_for_timeout(600)
            pg.screenshot(path=f"{EXIT}/rondas.png")
            pg.close()
            pg = page("apps")
            pg.screenshot(path=f"{EXIT}/apps.png")
            pg.close()
            pg = page("whatsapp")
            pg.evaluate("""() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);  // o nome da fala de mentira dos testes
              while (w.nextNode()) w.currentNode.data = w.currentNode.data.replace('Fala simulada (teste)', 'Home Assistant Cloud'); }""")
            pg.screenshot(path=f"{EXIT}/whatsapp.png")
            pg.close()
            mcp_request()
            pg = page("mcp")
            pg.wait_for_selector(".request")
            pg.screenshot(path=f"{EXIT}/claude-gemini.png")
            pg.close()
            nav.close()
        srv.shutdown()
    for a in fakes + [meta]:
        a.close()
    print("ok")


if __name__ == "__main__":
    main()
