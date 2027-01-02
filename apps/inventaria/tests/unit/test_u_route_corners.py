"""As rotas de ponta a ponta, na memória: o que cada uma manda para a regra, o que recusa e o que responde. Casa inventada, hoje 04/11/2026."""
import contextlib
import json
import os
import pathlib
import unittest
import unittest.mock as mock

from _ask import ask, ask_raw
from _boot import UnitBase, helpers, server as S

from ai import requests_inventaria, tools_inventaria
from data import restore, store
from integrations import apps as integrations_apps, cronologia, economia, gerencia, notify, resolvia
from routes import attachments as attachments_routes, items as items_routes, receipts as routes_receipts
from services import access, attachments, email_receipt, features, market_price, merge, news, news_batch, news_settings, opinion, phone_apps
import settings

TV, SOUND = "sal-007", "sal-009"
CODE = "A1b2C3d4E5f6G7h8I9j0K_"  # uma etiqueta de encostar
PDF = b"%PDF-1.4 nota inventada"


def told(*seen):
    """Uma função de mentira que guarda com o que foi chamada."""
    return lambda *a, **k: seen[0].append(a) or {"ok": True}


class News(UnitBase):
    def setUp(self):
        super().setUp()
        self.calls = []
        self.store.settings.update(ai=True, news=True)

    def patch(self, module, **names):
        for name in names:
            p = mock.patch.object(module, name, (lambda n: lambda *a, **k: self.calls.append((n, *a)) or {"de": n})(name))
            p.start()
            self.addCleanup(p.stop)

    def test_the_news_of_one_or_of_all(self):
        self.patch(news, news_of=1, app_news_of=1, news_dismiss=1, app_news_dismiss=1, news_clear=1)
        self.patch(news_batch, news_overview=1)
        for path in ("?item=" + TV, "?pacote=com.exemplo.app", ""):
            self.assertEqual(ask("GET", "/api/news" + path)[0], 200)
            self.assertEqual(ask("DELETE", "/api/news" + path)[0], 200)
        ask("DELETE", "/api/news?so=apps")
        self.assertEqual(self.calls, [("news_of", TV), ("news_dismiss", TV), ("app_news_of", "com.exemplo.app"), ("app_news_dismiss", "com.exemplo.app"),
                                      ("news_overview",), ("news_clear", ""), ("news_clear", "apps")])

    def test_the_features_and_the_opinion(self):
        self.patch(features, rec_of=1, rec_clear=1, rec_dismiss=1)
        self.patch(opinion, par_of=1, par_clear=1, par_dismiss=1)
        with mock.patch.object(opinion, "par_item", lambda iid: {"id": iid + "!"}):
            for path in ("recursos?item=" + TV, "parecer?item=con-001"):
                self.assertEqual(ask("GET", "/api/" + path)[0], 200)
                self.assertEqual(ask("DELETE", "/api/" + path)[0], 200)
            for path in ("recursos", "parecer"):
                ask("GET", "/api/" + path)
                ask("DELETE", "/api/" + path)
                ask("DELETE", "/api/" + path + "?todos=1")
                ask("DELETE", "/api/" + path + "?todos=2&item=x")
        self.assertEqual(self.calls, [("rec_of", TV), ("rec_dismiss", TV), ("par_of", "con-001!"), ("par_dismiss", "con-001"),
                                      ("rec_of", ""), ("rec_dismiss", ""), ("rec_clear",), ("rec_dismiss", "x"),
                                      ("par_of", "!"), ("par_dismiss", ""), ("par_clear",), ("par_dismiss", "x")])

    def test_the_apps(self):
        self.patch(phone_apps, app_remove=1, apps_add=1)
        ask("DELETE", "/api/news/app?pacote=com.exemplo.app")
        ask("DELETE", "/api/news/app")
        ask("POST", "/api/news/apps/adicionar", {"fotos": []}, X_Remote_User_Id="u-ana")
        ask("POST", "/api/news/apps/adicionar", {})
        self.assertEqual(self.calls, [("app_remove", "com.exemplo.app"), ("app_remove", ""), ("apps_add", {"fotos": []}, "u-ana"), ("apps_add", {}, "")])

    def test_who_gets_the_notice(self):
        """Quem está na tela vem marcado, e quem não tem celular aparece sem ele."""
        people = [{"id": "person.ana", "name": "Ana", "user_id": "u-ana", "phones": ["mobile_app_ana"]}, {"id": "person.beto", "name": "Beto", "user_id": "u-beto", "phones": []}]
        sent = []
        with mock.patch.object(notify, "news_people", lambda: people), mock.patch.object(notify, "send_news_notice", lambda n, who, test: sent.append((n, who, test)) or 1), \
                mock.patch.object(news_settings, "news_notify_target", lambda: "todos"):
            r = ask("GET", "/api/news/people", X_Remote_User_Id="u-ana")[1]["people"]
            self.assertEqual([(p["id"], p["phone"], p["eu"]) for p in r], [("person.ana", True, True), ("person.beto", False, False)])
            self.assertEqual([p["eu"] for p in ask("GET", "/api/news/people")[1]["people"]], [False, False])
            self.assertEqual(ask("POST", "/api/news/notify-test", {"who": "eu"}, X_Remote_User_Id="u-beto"), (200, {"ok": True, "sent": 1}))
            ask("POST", "/api/news/notify-test", {"who": "person.ana"})
            ask("POST", "/api/news/notify-test", {})
            self.assertEqual(ask("POST", "/api/news/notify-test", {"who": "mobile_app_ana"})[0], 400)
        self.assertEqual(sent, [(2, "person.beto", True), (2, "person.ana", True), (2, "todos", True)])

    def saved(self, **more):
        S.write_json_atomic(settings.NEWS_FILE, {"itens": {TV: {"at": "2026-11-01T10:00:00-03:00", "news": {"novidades": [{"titulo": "Firmware 4.2.0", "fonte": "https://f.exemplo/a", "data": "2026-10-20"}]}},
                                                          SOUND: {"at": "2026-11-01"}}, "apps": {"com.exemplo.app": {"at": "2026-11-02", "news": {"novidades": [{"titulo": "Plano novo"}]}}, "com.exemplo.vazio": {"at": "x"}}, **more})

    def test_dismissing_for_real(self):
        """O Apagar tira as de agora, guarda quais eram e diz quantas foram; o que não tem novidade diz por quê."""
        self.saved()
        r = ask("DELETE", "/api/news?item=" + TV)
        self.assertEqual((r[0], r[1]["news"]["novidades"], r[1]["news"]["apagadas"]), (200, [], 1))
        self.assertEqual(news.news_read()["apagadas"][TV], ["https://f.exemplo/a", "firmware 4.2.0"])
        self.assertEqual(ask("DELETE", "/api/news?item=nao-existe")[0], 404)
        self.assertEqual(ask("DELETE", "/api/news?item=" + SOUND), (200, {}), "o guardado torto não derruba")
        self.store.settings["news_apps"] = True
        self.assertEqual(ask("DELETE", "/api/news?pacote=com.exemplo.app")[1]["news"]["novidades"], [])
        for pkg in ("com.exemplo.vazio", "com.exemplo.nunca"):
            self.assertEqual(ask("DELETE", "/api/news?pacote=" + pkg)[0], 404)

    def test_renaming_an_app(self):
        """O nome dado vale até 120 letras, e vazio volta ao de antes."""
        self.store.settings["news_apps"] = True
        S.write_json_atomic(settings.APPS_FILE, {"apps": {"com.exemplo.app": {"nome": "App"}}})
        long = "N" * phone_apps.NAME
        self.assertEqual(ask("PUT", "/api/news/app/nome", {"pacote": "com.exemplo.app", "nome": "  Meu   app "})[0], 200)
        self.assertEqual(news.news_read()["apps_nomes"], {"com.exemplo.app": "Meu app"})
        self.assertEqual(ask("PUT", "/api/news/app/nome", {"pacote": "com.exemplo.app", "nome": long})[0], 200)
        self.assertEqual(ask("PUT", "/api/news/app/nome", {"pacote": "com.exemplo.app", "nome": long + "N"})[0], 400)
        self.assertEqual(news.news_read()["apps_nomes"], {"com.exemplo.app": long})
        ask("PUT", "/api/news/app/nome", {"pacote": "com.exemplo.app"})
        self.assertEqual(news.news_read()["apps_nomes"], {})
        self.assertEqual(ask("PUT", "/api/news/app/nome", {"pacote": "com.exemplo.outro", "nome": "X"})[0], 404)

    def test_the_features_of_a_cancelled_search(self):
        """Parar a busca dos recursos não grava o que ela achar depois."""
        for cancelled, kept in ((False, [TV]), (True, [])):
            saved = []
            with mock.patch.object(news, "item_to_search", lambda *a: (self.item(TV), "", "")), mock.patch.object(features, "ai_find_rec", lambda *a: {"recursos": []}), \
                    mock.patch.object(features, "rec_save", lambda iid, found: saved.append(iid)), mock.patch.object(features.jobs, "start", lambda kind, msg, make, error: make({"cancelled": cancelled})):
                self.assertIn("at", features.rec_job_start({})["rec"])
            self.assertEqual(saved, kept)

    def test_one_app_for_each_name(self):
        """Dois pacotes do mesmo app viram um: as novidades que ficam são as da última conferência; no empate, as do que ficou."""
        for old, new, stays in (("2026-11-01", "2026-11-03", "novo"), ("2026-11-03", "2026-11-01", "velho"), ("2026-11-03", "2026-11-03", "velho"), ("", "2026-11-03", "novo")):
            S.write_json_atomic(settings.APPS_FILE, {"apps": {"com.exemplo.fica": {"nome": "Música", "ultimo": "2026-11-04T10:00:00-03:00"}, "com.exemplo.sai": {"nome": "MUSICA", "ultimo": "2026-11-02T10:00:00-03:00"}}})
            S.write_json_atomic(settings.NEWS_FILE, {"apps": {"com.exemplo.fica": {"at": old, "news": {"produto": "velho"}}, "com.exemplo.sai": {"at": new, "news": {"produto": "novo"}}},
                                                     "apps_apagadas": {"com.exemplo.fica": ["a"]}, "apps_triagem": {"com.exemplo.fica": {"conferir": False}, "com.exemplo.sai": {"conferir": True}}})
            self.assertTrue(phone_apps.apps_dedupe())
            d = news.news_read()
            self.assertEqual({k: v["news"]["produto"] for k, v in d["apps"].items()}, {"com.exemplo.fica": stays}, (old, new))
            self.assertEqual(d["apps_triagem"], {"com.exemplo.fica": {"conferir": False}})
        S.write_json_atomic(settings.APPS_FILE, {"apps": {"com.exemplo.fica": {"nome": "Música", "ultimo": "2026-11-04T10:00:00-03:00"}, "com.exemplo.sai": {"nome": "MUSICA"}}})
        S.write_json_atomic(settings.NEWS_FILE, {"apps": {"com.exemplo.fica": {"at": "2026-11-01"}, "com.exemplo.sai": None}})
        self.assertTrue(phone_apps.apps_dedupe())
        self.assertEqual(news.news_read()["apps"], {"com.exemplo.fica": {"at": "2026-11-01"}}, "o guardado torto não toma o lugar")

    def test_it_looks_alone_only_when_due(self):
        """A conferência sozinha: na hora, com o Home Assistant ou com a IA de mentira; fora dela, nada."""
        class Stop(Exception):
            pass
        for token, due, goes in (("t", True, 1), ("t", False, 0), (None, True, 0)):
            started, turns = [], iter([None])

            def sleep(_s, turns=turns):
                try:
                    next(turns)
                except StopIteration:
                    raise Stop from None
            with mock.patch.object(news_batch.time, "sleep", sleep), mock.patch.object(news_batch, "news_auto_due", lambda now, due=due: due), mock.patch.object(settings, "SUPERVISOR_TOKEN", token), \
                    mock.patch.object(news_batch, "news_batch_start", lambda auto: started.append(auto)), contextlib.suppress(Stop):
                news_batch.news_auto_loop()
            self.assertEqual(len(started), goes, (token, due))


class Files(UnitBase):
    def test_a_backup_in_parts(self):
        """O envio em partes: o tamanho de verdade, a parte no lugar certo, e a que se repete não soma duas vezes."""
        st, r = ask("POST", "/api/upload", {"name": "N" * 300, "size": "10"})
        self.assertEqual((st, r["chunk"]), (201, 4 * 1024 * 1024))
        url = f"/api/upload/{r['id']}"
        part, meta = restore.upload_paths(r["id"])
        self.assertEqual(json.loads(pathlib.Path(meta).read_text(encoding="utf-8"))["name"], "N" * 200)
        self.assertEqual(ask("PUT", url, raw=b"12345"), (200, {"received": 5, "size": 10}))
        self.assertEqual(ask("PUT", url + "?offset=5", raw=b"678"), (200, {"received": 8, "size": 10}))
        self.assertEqual(ask("PUT", url + "?offset=5", raw=b"67"), (200, {"received": 7, "size": 10}), "a mesma parte de novo")
        self.assertEqual(ask("PUT", url + "?offset=7", raw=b"890"), (200, {"received": 10, "size": 10}))
        self.assertEqual(pathlib.Path(part).read_bytes(), b"1234567890")
        st, r = ask("PUT", url + "?offset=10", raw=b"1")
        self.assertEqual((st, r["error"]), (400, "O arquivo passou do tamanho informado."))
        for offset in ("-1", "11"):
            st, r = ask("PUT", url + "?offset=" + offset, raw=b"")
            self.assertEqual((st, r["received"]), (409, 10), "diz de onde continuar")
        self.assertEqual(ask("PUT", url + "?offset=um", raw=b"1")[0], 400)

    def test_a_part_too_big(self):
        """Cada parte vai até quatro vezes o pedaço combinado."""
        uid = ask("POST", "/api/upload", {"size": 100})[1]["id"]
        with mock.patch.object(restore, "UPLOAD_CHUNK", 10):
            self.assertEqual(ask("PUT", f"/api/upload/{uid}", raw=b"x" * 40)[0], 200)
            self.assertEqual(ask("PUT", f"/api/upload/{uid}", raw=b"x" * 41)[0], 413)

    def test_the_size_it_says(self):
        for size, sentence in ((4 * 1024 ** 3 + 1, restore.BIG_IMPORT), (0, restore.INCOMPLETE), (None, restore.INCOMPLETE), (-1, restore.INCOMPLETE), ("dez", restore.INCOMPLETE)):
            self.assertEqual(ask("POST", "/api/upload", {"size": size}), (400, {"error": sentence}), size)
        for size in (1, 4 * 1024 ** 3):
            self.assertEqual(ask("POST", "/api/upload", {"size": size})[0], 201, size)
        _part, meta = restore.upload_paths(ask("POST", "/api/upload", {"size": 1})[1]["id"])
        self.assertEqual(json.loads(pathlib.Path(meta).read_text(encoding="utf-8"))["name"], "")

    def test_an_attachment(self):
        """O anexo entra com o nome do arquivo da pessoa, baixa com ele, e a cópia menor é só da nota em imagem."""
        self.store.settings["anexos"] = True
        st, r = ask("POST", f"/api/items/{TV}/anexos?nome=Nota%20da%20TV%20%C3%A7.pdf", raw=PDF)
        self.assertEqual(st, 201)
        a = r["item"]["anexos"][0]
        self.assertEqual(a["nome"], "Nota da TV ç.pdf")
        head, _, body = ask_raw(f"GET /api/items/{TV}/anexos/{a['file']} HTTP/1.1\r\nHost: casa\r\nConnection: close\r\n\r\n".encode()).partition(b"\r\n\r\n")
        self.assertIn(b'filename="Nota da TV _.pdf"; filename*=UTF-8\'\'Nota%20da%20TV%20%C3%A7.pdf', head)
        self.assertEqual(body, PDF)
        self.assertEqual(ask("GET", f"/api/items/{TV}/anexos/{a['file']}/menor"), (404, {"error": "Este anexo é um PDF."}))
        photo = ask("POST", f"/api/items/{TV}/anexos", raw=helpers.jpeg())[1]["item"]["anexos"][1]
        self.assertEqual(photo["nome"], "foto.jpg")
        self.assertEqual(ask("GET", f"/api/items/{TV}/anexos/{photo['file']}/menor"), (200, helpers.jpeg()))
        self.assertEqual(ask("DELETE", f"/api/items/{TV}/anexos/{a['file']}")[0], 200)
        self.assertEqual([x["file"] for x in self.item(TV)["anexos"]], [photo["file"]])
        self.assertEqual(ask("DELETE", f"/api/items/{TV}/anexos/{a['file']}")[0], 404)

    def test_an_attachment_too_big(self):
        with mock.patch.object(settings, "ATTACHMENT_MAX", 30):
            self.assertEqual(ask("POST", f"/api/items/{TV}/anexos", raw=b"x" * 31), (413, {"error": "Cada anexo vai até 15 MB."}))
        with mock.patch.object(attachments, "attachment_store", mock.Mock(side_effect=settings.ApiError(400, "Este arquivo não abre."))):
            self.assertEqual(ask("POST", f"/api/items/{TV}/anexos", raw=b"x")[0], 400)
        self.assertEqual(ask_raw(f"POST /api/items/{TV}/anexos HTTP/1.1\r\nHost: casa\r\nContent-Length: muito\r\n\r\n".encode()).split()[1], b"400", "o pedido torto não é um anexo grande")

    def test_the_receipt_in_the_mail(self):
        seen = []
        with mock.patch.object(email_receipt, "invoice_search", told(seen)), mock.patch.object(email_receipt, "invoice_grab", told(seen)):
            ask("POST", f"/api/items/{TV}/nota", {"procurar": "loja"}, X_Remote_User_Id="u-ana")
            ask("POST", f"/api/items/{TV}/nota")
            ask("POST", f"/api/items/{TV}/nota/pegar", {"email": "e1"}, X_Remote_User_Id="u-ana")
            ask("POST", f"/api/items/{TV}/nota/pegar")
        self.assertEqual(seen, [(TV, "u-ana", "loja"), (TV, "", None), (TV, "u-ana", "e1"), (TV, "", None)])

    def test_the_report_for_the_insurance(self):
        """A partir de 1 real, só os itens da casa, com a cor pedida; sem dizer, os R$ 500 de início."""
        seen = []
        with mock.patch.object(S.insurance, "write", lambda f, d, color, ink, *a: seen.append((d, color, ink)) or f.write(PDF)), \
                mock.patch.object(S.insurance, "data", lambda items, label, minimum, **k: {"min": minimum, "itens": {i["id"]: label(i) for i in items}}), mock.patch.object(S.insurance, "file_name", lambda d: "seguro.pdf"):
            self.assertEqual(ask("GET", "/api/relatorio/seguro.pdf?min=500&cor=%23112233&tinta=%23ffffff"), (200, PDF))
            for minimum in (1, 10_000_000):
                self.assertEqual(ask("GET", f"/api/relatorio/seguro.pdf?min={minimum}")[0], 200)
            for minimum in ("0", "-5", "10000001", "cem"):
                self.assertEqual(ask("GET", f"/api/relatorio/seguro.pdf?min={minimum}")[0], 400, minimum)
            ask("GET", "/api/relatorio/seguro.pdf")
        d, color, ink = seen[0]
        self.assertEqual((d["min"], color, ink), (500, "#112233", "#ffffff"))
        self.assertEqual((len(d["itens"]), d["itens"][TV]), (38, ("SAL-007", "Sala de estar")))
        self.assertEqual(seen[-1][0]["min"], 500)

    def test_the_insurance_with_the_value_of_today(self):
        """Com o Valor de hoje, o relatório leva o de hoje e guarda o cheio; o item sem valor vale zero."""
        seen = []
        self.item(SOUND)["value"] = None
        with mock.patch.object(S.insurance, "write", lambda f, *a: f.write(PDF)), mock.patch.object(S.insurance, "file_name", lambda d: "seguro.pdf"), mock.patch.object(S.enabled, "deprec_enabled", lambda: True), \
                mock.patch.object(gerencia, "gerencia_rates", lambda: {"eletronicos": 10}), mock.patch.object(S.enabled, "item_today", lambda i, rates: 1234.567), \
                mock.patch.object(S.insurance, "data", lambda items, label, minimum, full=None, **k: seen.append(({i["id"]: i["value"] for i in items}, full)) or {}):
            self.assertEqual(ask("GET", "/api/relatorio/seguro.pdf")[0], 200)
        today, full = seen[0]
        self.assertEqual((today[TV], full[TV], full[SOUND]), (1234.57, 2300.0, 0.0))


class House(UnitBase):
    def test_the_choices_of_the_house(self):
        """A IA e a voz escolhidas vão para a tela; sem escolha, vazio. A IA pode ser a do Home Assistant ou a de teste."""
        fields = ("ai_entity", "ai_search", "ai_chat", "voice_stt")
        self.assertEqual([ask("GET", "/api/data")[1]["settings"][f] for f in fields], [""] * 4)
        self.store.settings.update({f: "x." + f for f in fields})
        self.assertEqual([ask("GET", "/api/data")[1]["settings"][f] for f in fields], ["x." + f for f in fields])
        for mocked, on in ((True, True), (False, False)):
            with mock.patch.object(settings, "AI_MOCK", mocked):
                self.assertIs(ask("GET", "/api/data")[1]["features"]["ai"], on)
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "t"), mock.patch.object(items_routes.requests, "ai_enabled", lambda: False):
            self.assertIs(ask("GET", "/api/data")[1]["features"]["ai"], True)

    def test_the_way_to_another_module(self):
        """O caminho para outro módulo só vai para quem abre esse módulo."""
        for value, opens, goes in (("/app/x", True, "/app/x"), ("/app/x", False, None), ("", True, None), (None, True, None)):
            with mock.patch.object(items_routes.access_control, "opens", lambda *a, opens=opens: opens):
                self.assertEqual(items_routes.whose_opener(mock.Mock(headers={}), "memoria", value), goes, (value, opens))

    def test_many_new_items(self):
        for body in ({"items": {"name": "TV"}}, {"items": []}, {}, {"items": [{"room": "sala", "name": "TV"}], "roomPhoto": "x.jpg"}):
            self.assertEqual(ask("POST", "/api/items/batch", body)[0], 400, body)
        photo = {"room": "sala", "file": self.item(TV)["photos"][0]}
        self.assertEqual(ask("POST", "/api/items/batch", {"items": [{"room": "sala", "name": "TV"}], "roomPhoto": photo})[0], 201)

    def test_deleting_and_undoing(self):
        """O apagado vai para os Apagados; o Desfazer de quem acabou de criar, não."""
        ask("DELETE", f"/api/items/{TV}?desfazer=1")
        ask("DELETE", f"/api/items/{SOUND}")
        self.assertEqual([x["item"] for x in S.deleted_list()], [SOUND])

    def test_the_order_of_the_rooms(self):
        ids = [r["id"] for r in self.store.data["rooms"]][::-1]
        self.assertEqual([r["id"] for r in ask("POST", "/api/rooms/order", {"ids": [*ids, 5]})[1]["rooms"]], ids)
        self.assertEqual([r["id"] for r in ask("POST", "/api/rooms/order", {})[1]["rooms"]], ids, "sem a lista, nada muda")

    def test_the_smaller_copy_of_a_receipt(self):
        """A cópia menor é de uma nota em imagem, até o tamanho combinado."""
        self.store.settings["anexos"] = True
        side = attachments.SMALL_INVOICE_SIDE
        pdf, photo = (ask("POST", f"/api/items/{TV}/anexos", raw=raw)[1]["item"]["anexos"][-1]["file"] for raw in (PDF, helpers.jpeg()))
        for file, info, status in ((photo, (side, 10), 201), (photo, (side + 1, 10), 400), (photo, (10, side + 1), 400), (photo, None, 400), (pdf, (10, 10), 400)):
            with mock.patch.object(attachments_routes.pdf, "jpeg_info", lambda b, info=info: info):
                self.assertEqual(ask("POST", f"/api/items/{TV}/anexos/{file}/menor", raw=b"x")[0], status, info)


class Others(UnitBase):
    def test_the_repair(self):
        seen = []
        with mock.patch.object(market_price, "repair_of", lambda iid, price: seen.append((iid, price)) or {}):
            for price in ("", "0.01", "100000000", "150.555"):
                self.assertEqual(ask("GET", f"/api/conserto?item={TV}&preco={price}")[0], 200, price)
            ask("GET", "/api/conserto")
            for price in ("0", "-3", "100000000.01", "nan", "dez"):
                self.assertEqual(ask("GET", f"/api/conserto?item={TV}&preco={price}")[0], 400, price)
        self.assertEqual(seen, [(TV, None), (TV, 0.01), (TV, 100_000_000.0), (TV, 150.56), ("", None)])

    def test_the_tasks_say_who(self):
        """A tarefa nova e a concluída vão com o que a tela mandou e com quem está nela; sem o ResolvIA, as listas dizem o que ligar."""
        seen = []
        with mock.patch.object(resolvia, "resolvia_new", told(seen)), mock.patch.object(resolvia, "resolvia_complete", told(seen)):
            ask("POST", "/api/resolvia/tarefa", {"item": TV}, X_Remote_User_Display_Name="Ana")
            ask("POST", "/api/resolvia/tarefa")
            ask("POST", "/api/resolvia/concluir", {"item": TV}, X_Remote_User_Name="beto")
            ask("POST", "/api/resolvia/concluir", X_Remote_User_Name="B" * 61)
        self.assertEqual(seen, [({"item": TV}, "Ana"), ({}, None), ({"item": TV}, "beto"), ({}, "B" * 60)])
        self.assertEqual(ask("GET", "/api/resolvia/listas")[0], 409)
        with mock.patch.object(resolvia, "resolvia_on", lambda: True), mock.patch.object(resolvia, "resolvia_lists", lambda: [{"id": "todo.casa"}]):
            self.assertEqual(ask("GET", "/api/resolvia/listas"), (200, {"listas": [{"id": "todo.casa"}]}))

    def test_the_car(self):
        seen = []
        with mock.patch.object(cronologia, "car_of", lambda iid: seen.append(iid)):
            ask("GET", "/api/cronologia/carro?item=ben-001")
            self.assertEqual(ask("GET", "/api/cronologia/carro")[1], {"carro": None, "painel": None})
        self.assertEqual(seen, ["ben-001", ""])

    def test_the_shopping_list(self):
        """O Agora pergunta à lista de compras pelo que está acabando e pelas pilhas; o carrinho de um, só por ele."""
        seen = []
        with mock.patch.object(economia, "list_check", lambda end, use: seen.append((end, use))), mock.patch.object(economia, "running_out_consumables", lambda days: [days]), \
                mock.patch.object(S.devices, "batteries_to_buy", lambda: ["AAA"]), mock.patch.object(economia, "consumables_in_use", lambda: ["em uso"]), mock.patch.object(economia, "everyones_list", lambda: {"na_lista": []}):
            self.assertEqual(ask("GET", "/api/economia/na-lista")[1], {"na_lista": []})
        self.assertEqual(seen, [([7, "AAA"], ["em uso"])])

    def test_the_shopping_of_one(self):
        asked = []
        item = {"id": "con-001", "name": "Café em pó", "dur": 30}
        with mock.patch.object(economia, "economia_consumable", lambda iid: item if iid == "con-001" else {"id": "con-002", "name": "Sal"}), mock.patch.object(economia, "economia_request", lambda method, query="", body=None: asked.append((method, query, body)) or {}), \
                mock.patch.object(economia, "economia_purchases", lambda r: {"na_lista": False}), mock.patch.object(economia, "list_remember", lambda *a: None), mock.patch.object(economia, "_merged_purchases", lambda it, c: {"de": it["name"]}):
            self.assertEqual(ask("GET", "/api/economia/compras?item=con-001")[1], {"compras": {"de": "Café em pó"}})
            self.assertEqual(ask("POST", "/api/economia/compras", {"item": "con-001", "acao": "repor"})[0], 200)
            self.assertEqual(ask("POST", "/api/economia/compras", {"item": "con-002", "acao": "repor"})[0], 400, "sem a duração não se repõe")
        self.assertEqual(asked, [("GET", "?nome=Caf%C3%A9%20em%20p%C3%B3", None), ("POST", "", {"nome": "Café em pó", "acao": "repor", "dias": 30})])

    def test_merging(self):
        seen = []
        with mock.patch.object(merge, "merge_before", lambda ids: seen.append(ids) or {}), mock.patch.object(merge, "merge_items", lambda *a: seen.append(a) or {"item": {}, "saem": [{"id": "b"}], "codigo": "SAL-001"}):
            ask("GET", "/api/items/juntar?ids=a,,b")
            ask("GET", "/api/items/juntar")
            self.assertEqual(ask("POST", "/api/items/juntar", {"fica": "a", "ids": ["b"]}, X_Remote_User_Name="Ana")[1]["sairam"], ["b"])
            ask("POST", "/api/items/juntar", {"ids": ["b"], "mesmo": True})
        self.assertEqual(seen, [["a", "b"], [], ("a", ["b"], "Ana", True), ("", ["b"], None, False)])

    def test_who_opens(self):
        """Ver quem abre o módulo não muda nada; mudar leva o pedido."""
        fake = mock.Mock(state=lambda who: {"ve": who}, do_change=lambda who, body: {"muda": who, **body})
        with mock.patch.object(access, "ACCESS", fake):
            fake.bar.return_value = None
            self.assertEqual(ask("GET", "/api/acesso", X_Remote_User_Id="u-ana")[1], {"ve": "u-ana"})
            self.assertEqual(ask("POST", "/api/acesso", {"todos": True}, X_Remote_User_Id="u-ana")[1], {"muda": "u-ana", "todos": True})

    def test_a_sold_item_hides_the_money(self):
        """O fixo do GerencIA só aparece para quem abre o GerencIA."""
        view = {"itens": [{"id": "gerencia|1"}, {"id": "resolvia|2"}]}
        for opens, ids in ((True, ["gerencia|1", "resolvia|2"]), (False, ["resolvia|2"])):
            with mock.patch.object(S.sale, "sale_view", lambda iid: dict(view)), mock.patch.object(access, "opens_gerencia", lambda login, opens=opens: opens):
                self.assertEqual([x["id"] for x in ask("GET", f"/api/items/{TV}/ficou")[1]["itens"]], ids)

    def test_the_ai_memory(self):
        seen = []
        with mock.patch.object(S.ai_memory, "forget", lambda *a: seen.append(a[0])), mock.patch.object(S.ai_memory, "remember", lambda *a: seen.append(a[:3])), mock.patch.object(requests_inventaria, "memory_state", dict):
            ask("POST", "/api/memoria-ia", {"acao": "apagar", "id": "m1"})
            ask("POST", "/api/memoria-ia", {"acao": "nova", "texto": "A Ana prefere inox"}, X_Remote_User_Name="Ana")
            ask("POST", "/api/memoria-ia", {"texto": "x"})
        self.assertEqual(seen, ["m1", ("A Ana prefere inox", "InventarIA", "Ana"), ("x", "InventarIA", "")])

    def test_the_voice_and_the_material(self):
        seen = []
        self.store.settings["ai"] = True
        with mock.patch.object(S.speech, "VOICE_MAX", 100), mock.patch.object(S.speech, "voice_text", lambda pcm: seen.append(len(pcm)) or {}), mock.patch.object(S.photo_items, "ai_read_consumable", lambda body: seen.append(body) or {}):
            self.assertEqual(ask("POST", "/api/voice", raw=b"v" * 1124)[0], 200)
            self.assertEqual(ask("POST", "/api/voice", raw=b"v" * 1125)[0], 413)
            ask("POST", "/api/ai/consumivel", {"texto": "comprei café"})
            ask("POST", "/api/ai/consumivel")
        self.assertEqual(seen, [1124, {"texto": "comprei café"}, {}])

    def test_a_touch_tag(self):
        """A etiqueta ligada a um cômodo ou a uma zona, a de fora recusada, e o lugar que ela abre."""
        st, r = ask("PUT", "/api/rooms/sala/etiqueta", {"codigo": CODE})
        self.assertEqual((st, r["room"]["etiquetas"]), (200, [{"codigo": CODE, "zona": ""}]))
        self.assertEqual(ask("POST", "/api/etiqueta/toque", {"codigo": CODE})[1]["nome"], "Sala de estar")
        ask("PUT", "/api/rooms/sala/etiqueta", {"codigo": CODE, "zona": "Rack"})
        r = ask("POST", "/api/etiqueta/toque", {"codigo": CODE})[1]
        self.assertEqual((r["conhece"], r["nome"]), (True, "Rack"))
        self.assertTrue(r["lugar"].startswith("/comodo/sala"), r["lugar"])
        for body in ({"codigo": CODE, "zona": 3}, {"codigo": "curta"}, {}, {"codigo": None}):
            self.assertEqual(ask("PUT", "/api/rooms/sala/etiqueta", body)[0], 400, body)
        self.assertEqual(ask("POST", "/api/etiqueta/toque", {"codigo": "curta"})[0], 400)
        self.assertEqual(ask("PUT", "/api/rooms/sala/etiqueta", {"codigo": "", "zona": "Rack"})[0], 200, "vazio tira")
        self.assertEqual(ask("POST", "/api/etiqueta/toque", {"codigo": CODE}), (200, {"conhece": False}))


class Invoices(UnitBase):
    def test_the_screen_in_the_chrome(self):
        """A tela da nota: a que o Chrome diz agora ou, calado, a do arquivo; e o pedido sem corpo não derruba."""
        asked = []
        for says, screen in (({"tela": "/nova"}, "/nova"), ({}, "/velha")):
            with mock.patch.object(routes_receipts.correria_browser, "correria_chrome_info", lambda: {"disponivel": True, "ligado": True, "tela": "/velha"}), \
                    mock.patch.object(routes_receipts.correria_browser, "correria_chrome_call", lambda method, path, body=None, timeout=0, says=says: asked.append(body) or says):
                self.assertEqual(ask("GET", "/api/nfce/estado")[1]["chrome"]["tela"], screen)
                ask("POST", "/api/nfce/tela", {"largura": 390, "altura": 700})
                ask("POST", "/api/nfce/tela")
        self.assertEqual([x for x in asked if x], [{"largura": 390, "altura": 700}, {"largura": None, "altura": None}] * 2)

    def test_reading_from_the_chrome(self):
        """O endereço é o da página que abriu; sem ele, o do pedido."""
        seen = []
        for page, want in (({"html": "<p>", "url": "https://nota.exemplo/aberta"}, ("<p>", "https://nota.exemplo/aberta")), ({"html": "<p>"}, ("<p>", "https://nota.exemplo/pedida")), ({}, ("", "https://nota.exemplo/pedida"))):
            with mock.patch.object(routes_receipts.correria_browser, "correria_chrome_call", lambda *a, page=page, **k: page), \
                    mock.patch.object(routes_receipts.nfce, "parse_content", mock.Mock(side_effect=lambda html, url: seen.append((html, url)) or (_ for _ in ()).throw(ValueError("Não é uma nota.")))):
                self.assertEqual(ask("POST", "/api/nfce/ler", {"url": "https://nota.exemplo/pedida"}), (400, {"error": "Não é uma nota."}))
            self.assertEqual(seen[-1], want)

    def test_the_example_names(self):
        """Sem o Home Assistant, a IA de mentira usa o nome da nota, e o destino já escolhido fica."""
        self.store.settings.update(ai=True, consumiveis=True)
        with mock.patch.object(settings, "AI_MOCK", True), mock.patch.object(S.barcodes, "enrich_by_ean", lambda entries, *a, **k: 0):
            r = ask("POST", "/api/nfce/identificar", {"itens": [{"nome": "jarra", "nome_original": "JARRA VD"}, {"nome": "pote azul", "destino": "item"}]})[1]
        self.assertEqual([(x["nome"].lower(), x["destino"]) for x in r["itens"]], [("jarra vd", "consumivel"), ("pote azul", "item")])


class Server(UnitBase):
    def head(self, *lines, ip="127.0.0.1", body=b""):
        return ask_raw("\r\n".join(lines).encode() + b"\r\n\r\n" + body, ip)

    def test_a_body_in_pieces(self):
        """O corpo mandado em pedaços: juntos até o limite, e o torto recusado."""
        say = lambda body: self.head("POST /api/rooms HTTP/1.1", "Host: casa", "Connection: close", "Transfer-Encoding: chunked", body=body)  # noqa: E731
        ok = say(b'8\r\n{"name":\r\nA;x=1\r\n"Despensa"\r\n1\r\n}\r\n0\r\nX-Fim: 1\r\n\r\n')
        self.assertEqual(ok.split()[1][:2], b"20")
        self.assertIn("Despensa", [r["name"] for r in self.store.data["rooms"]])
        for bad in (b"zz\r\n{}\r\n0\r\n\r\n", b"-2\r\n{}\r\n0\r\n\r\n"):
            self.assertEqual(say(bad).split()[1], b"400", bad)
        handler = mock.Mock(headers={"Transfer-Encoding": "chunked"})
        for size, fits in ((6, True), (5, False)):
            handler.rfile = S.io.BytesIO(b"3\r\nabc\r\n3\r\ndef\r\n0\r\n\r\n")
            if fits:
                self.assertEqual(S.Handler.read_raw(handler, size), b"abcdef")
            else:
                self.assertApiError(413, S.Handler.read_raw, handler, size)

    def test_a_crooked_body(self):
        self.assertEqual(ask("POST", "/api/rooms", raw=b"[1]"), (400, {"error": "Pedido inválido."}))
        self.assertEqual(ask("POST", "/api/rooms", raw=b"{")[1], {"error": "Pedido inválido (JSON)."})
        self.assertEqual(ask("POST", "/api/rooms", raw=b"")[1], {"error": "Preencha o campo nome do cômodo."})

    def test_two_requests_in_one_connection(self):
        """O corpo que a rota não leu não sobra para o pedido seguinte, e o que ela leu não engole o seguinte."""
        again = b"GET /api/health HTTP/1.1\r\nHost: casa\r\nConnection: close\r\n\r\n"
        for path, body, status in (("/api/nao-existe", b"{}", b"404"), ("/api/nao-existe", b"1", b"404"), ("/api/nao-existe", b"", b"404"), ("/api/rooms", b'{"name": "Sotao"}', b"201")):
            first = f"POST {path} HTTP/1.1\r\nHost: casa\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
            self.assertEqual(S.re.findall(rb"HTTP/1\.1 (\d+)", ask_raw(first + again)), [status, b"200"], (path, body))

    def test_a_method_nobody_has(self):
        answer = self.head("PATCH /api/rooms HTTP/1.1", "Host: casa")
        self.assertEqual(answer.split()[1], b"501")
        self.assertTrue(answer.endswith('{"error": "Método não aceito."}'.encode()))
        self.assertIn(b"text/html", self.head("GET / HTTP/1.1", *["X: 1"] * 200), "os outros erros são os do Python")
        self.assertEqual(self.head("GET /api/health HTTP/9.9").split()[1], b"505")
        self.assertEqual(self.head("POST /api/rooms").split(b" ")[1], b"400", "o pedido sem a versão também tem a linha do status")

    def test_who_gets_in(self):
        """Fora do modo de teste, só o Home Assistant fala com a tela; outro módulo entra com a chave dele, e o que não abriu é dito."""
        with mock.patch.object(settings, "DEV", False), mock.patch.object(settings, "ALLOWED_IPS", {"172.30.32.2"}), mock.patch.object(access.ACCESS, "bar", lambda headers, ip: None):
            self.assertEqual(ask("GET", "/api/rev", ip="192.0.2.7"), (403, {"error": "Abra o InventarIA pelo Home Assistant."}))
            self.assertEqual(ask("GET", "/api/rev", ip="172.30.32.2")[0], 200)
        self.assertEqual(ask("GET", "/api/integracao/comodos"), (401, {"error": "Chave inválida."}))
        with mock.patch.object(integrations_apps.CONNECTION, "authorized", lambda headers: True):
            self.assertEqual(ask("GET", "/api/integracao/comodos")[0], 200)
            with mock.patch.object(store.STORE, "bad", True):
                self.assertEqual(ask("GET", "/api/integracao/comodos")[0], 503)
        for on, key, status in ((True, True, 200), (True, False, 401), (False, True, 401)):
            with mock.patch.object(integrations_apps, "correria_enabled", lambda on=on: on), mock.patch.object(integrations_apps.CORRERIA, "authorized", lambda headers, mark, key=key: key):
                st, r = ask("GET", "/api/integracao/ferramentas")
                self.assertEqual(st, status)
                self.assertIn("erro" if status == 401 else "ferramentas", r)

    def test_who_is_kept_out(self):
        """Quem não pode abrir vê a página que explica; num pedido, o erro com o código."""
        with mock.patch.object(access.ACCESS, "bar", lambda headers, ip: (403, "O InventarIA é só de quem administra.")):
            for path in ("/", "/index.html"):
                st, page = ask("GET", path)
                self.assertEqual((st, b"<html" in page.lower()), (403, True), path)
            for method, path in (("GET", "/api/rev"), ("POST", "/"), ("GET", "/app.js")):
                self.assertEqual(ask(method, path), (403, {"error": "O InventarIA é só de quem administra.", "codigo": "sem_acesso"}), path)

    def test_the_address_of_the_screen(self):
        """O endereço da tela vem do Ingress, no cabeçalho de sempre ou no do Home Assistant 2027.12."""
        seen = []
        with mock.patch.object(integrations_apps.CORRERIA, "invoice_screen", seen.append):
            ask("GET", "/api/rev", X_Ingress_Path="/api/hassio_ingress/a", X_Forwarded_Prefix="/b")
            ask("GET", "/api/rev", X_Forwarded_Prefix="/b")
        self.assertEqual(seen, ["/api/hassio_ingress/a", "/b"])

    def test_only_who_manages(self):
        """O que é de quem administra é conferido nos pedidos que gravam, e cada endereço responde só no método dele."""
        asked = []
        with mock.patch.object(S.Handler, "admins_only", lambda h, path: asked.append(path)):
            ask("GET", "/api/rev")
            ask("POST", "/api/rooms", {"name": "Porão"})
            self.assertEqual(ask("POST", "/api/rev", {}), (404, {"error": "Endereço não encontrado."}))
            self.assertEqual(ask("PUT", "/app.js", {})[0], 404)
        self.assertEqual(asked, ["/api/rooms", "/api/rev"])
        self.assertIn(b"<html", ask("GET", "/")[1].lower())

    def test_the_tool_the_correria_calls(self):
        """Quem pediu fica anotado (o Agora, de minuto em minuto, não), e o dinheiro da venda só vai por quem abre o GerencIA."""
        used = os.path.join(settings.DATA_DIR, "correria_uso.json")
        people = [{"id": "person.ana", "user_id": "u-ana", "name": "Ana", "phones": []}]
        calls, opens = [], lambda login: login == "u-ana"
        with mock.patch.object(integrations_apps, "correria_enabled", lambda: True), mock.patch.object(integrations_apps.CORRERIA, "authorized", lambda headers, mark: True), mock.patch.object(notify, "news_people", lambda: people), \
                mock.patch.object(access, "opens_gerencia", opens), mock.patch.object(tools_inventaria, "call_fn", lambda name, args, person, client, **k: calls.append((name, client)) or "Feito."):
            use = lambda name, who="person.ana", **more: ask("POST", "/api/integracao/ferramentas", {"nome": name, "pessoa": {"id": who, "nome": "Ana"}, **more})[0]  # noqa: E731
            self.assertEqual(use("agora"), 200)
            self.assertFalse(os.path.exists(used))
            self.assertEqual(use("resumo", cliente="  Claude   no celular " + "x" * 60), 200)
            with open(used, encoding="utf-8") as f:
                self.assertEqual((lambda d: (d["nome"], d["app"]))(json.load(f)), ("resumo", ("Claude no celular " + "x" * 60)[:40]))
            self.assertEqual([use("receber_venda"), use("receber_venda", "person.beto"), use("marcar_vendido", "person.beto"), use("marcar_vendido", "person.beto", argumentos={"receber_no_gerencia": True}),
                              use("marcar_vendido", argumentos={"receber_no_gerencia": True}), use("editar_item", "person.beto", argumentos={"receber_no_gerencia": True})], [200, 400, 200, 400, 200, 200])
            with mock.patch.object(settings.log, "info") as log:
                use("editar_item", cliente="Claude")
                self.assertEqual(log.call_args[0][1:4], ("Claude", " (Ana)", "editar_item"))
        self.assertEqual(calls[0], ("agora", "CorrerIA"))

    def test_the_photo_for_the_shopping(self):
        """A foto de um consumível vai ao EconomIA; a de um item da casa, não."""
        self.store.settings["consumiveis"] = True
        room = self.store.create_room({"kind": "consumiveis"})
        with_photo, without = self.store.create_items([{"room": room["id"], "name": "Café", "photos": [self.item(TV)["photos"][0]]}, {"room": room["id"], "name": "Sal"}], "Ana")
        with mock.patch.object(integrations_apps.CONNECTION, "authorized", lambda headers: True):
            get = lambda iid: ask("GET", f"/api/integracao/consumiveis/{iid}/foto")[0]  # noqa: E731
            self.assertEqual([get(with_photo["id"]), get(without["id"]), get(TV), get("nenhum")], [200, 404, 404, 404])
            self.store.settings["consumiveis"] = False
            self.assertEqual(get(with_photo["id"]), 404)


if __name__ == "__main__":
    unittest.main()
