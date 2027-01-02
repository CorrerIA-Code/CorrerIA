"""O servidor nos limites: quem pede, o que a tela recebe ao abrir, o que não se perde quando dois gravam juntos e a autorização do Mercado Livre.
Casa inventada (Ana, Exemplópolis)."""
import hashlib
import importlib
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from support import clean, server
import test_api_routes


class Moved(unittest.TestCase):
    def test_the_copy_waits_for_the_app(self):
        """Os dados do app de antes só entram quando é o app que abre: um programa que só carrega o servidor não os gasta."""
        share = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, share, True)
        body = b'{"de": "antes"}'
        os.makedirs(os.path.join(share, "mudanca", "dados"))
        with open(os.path.join(share, "mudanca", "dados", "antigo.json"), "wb") as f:
            f.write(body)
        with open(os.path.join(share, "mudanca", "mudanca.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "economia", "versao": "1", "em": "2026-06-20", "arquivos": {"antigo.json": {"tamanho": len(body), "sha256": hashlib.sha256(body).hexdigest()}}}, f)
        _S, folder, _ = server({"OFERTAS_SHARE": share})
        self.addCleanup(clean, folder)
        self.assertFalse(os.path.exists(os.path.join(folder, "antigo.json")))
        self.assertTrue(os.path.exists(os.path.join(share, "mudanca", "mudanca.json")))


class Asked(test_api_routes.RouteList):
    def tool(self, name="lista", key=None, hdr=None, **more):
        key = self.S.correria_key() if key is None else key
        return self.asks("POST", "/api/integracao/ferramentas", {"nome": name, "argumentos": {}, **more}, hdr={"Authorization": "Bearer " + key, **(hdr or {})})

    def test_the_two_conditions(self):
        """A chave certa e o CorrerIA ligado: falta um dos dois, e nada sai."""
        self.config(correria=True, lista=[{"produto": "Leite"}])
        self.assertEqual([self.tool()[0], self.tool(key="outra")[0]], [200, 401])
        self.config(correria=False, lista=[{"produto": "Leite"}])
        self.assertEqual(self.tool()[0], 401)

    def test_where_the_screen_is(self):
        """O endereço da tela que o CorrerIA abre é o que o Home Assistant diz; com os dois cabeçalhos, vale o de sempre."""
        noted = []
        with mock.patch.object(self.S.correria, "note_screen", noted.append):
            for hdr in ({"X-Ingress-Path": "/um"}, {"X-Forwarded-Prefix": "/dois"}, {"X-Ingress-Path": "/um", "X-Forwarded-Prefix": "/dois"}):
                self.asks("GET", "/api/rev", hdr=hdr)
        self.assertEqual(noted, ["/um", "/dois", "/um"])

    def test_who_asked(self):
        """O nome de quem usou por último: o que veio no pedido, o do cabeçalho ou CorrerIA."""
        self.config(correria=True)
        seen = []
        for hdr, more in (({}, {"cliente": "Claude"}), ({"X-App": "Relógio"}, {}), ({"X-App": "Painel"}, {"cliente": "Claude"}), ({}, {})):
            hdr = {k: v.encode().decode("latin-1") for k, v in hdr.items()}
            self.tool(hdr=hdr, **more)
            seen.append(self.S.CORRERIA_USAGE["ultimo"]["app"].encode("latin-1", "ignore").decode("utf-8", "ignore"))
        self.assertEqual(seen, ["Claude", "Relógio", "Claude", "CorrerIA"])

    def test_the_short_name_and_the_consumables(self):
        """«Pá» é um nome. E os consumíveis são lidos de novo só quando quem pergunta é o InventarIA."""
        self.config(reposicao={"usar": True, "inventario": True, "memoria": True}, lista=[{"produto": "Pá"}])
        read = []
        with mock.patch.object(self.S.inventory, "consumiveis_inventaria", lambda *a, **k: read.append(1)), mock.patch.object(self.S.purchases, "purchases_enabled", lambda cfg: ["InventarIA", "MemorIA"]):
            for app, name, want in (("InventarIA", "P%C3%A1", 200), ("InventarIA", "P", 400), ("MemorIA", "P%C3%A1", 200)):
                st, _ = self.asks("GET", "/api/integracao/compras?nome=" + name, hdr={"Authorization": "Bearer " + self.S.integration_key(), "X-App": app})
                self.assertEqual((app, name, st), (app, name, want))
        self.assertEqual(len(read), 2)

    def test_a_recording_at_the_limit(self):
        """A gravação que enche o tempo todo ainda é ouvida; a vazia e a bem maior, não."""
        with mock.patch.object(self.S.voice_input, "MAX_BYTES", 8000), mock.patch.object(self.S.speech, "spoken_text", lambda pcm: {"texto": str(len(pcm))}):
            self.assertEqual(self.asks("POST", "/api/voz", raw=b"\0" * 8000), (200, {"texto": "8000"}))
            self.assertEqual(self.asks("POST", "/api/voz", raw=b"\0" * 20000)[0], 413)
            self.assertEqual(self.asks("POST", "/api/voz", raw=b"")[0], 413)


class Opening(test_api_routes.RouteList):
    def test_what_the_page_gets(self):
        """Ao abrir: os amados da casa, as lojas da busca solta, onde cada item foi procurado, e o aviso dos folhetos que pararam."""
        S = self.S
        S.write_json(S.loose.SIMILAR, {"leite integral": ["sol"]})
        S.write_json(S.silent_stores.SEARCHED_ONES, {"leite integral": {"sol": "2026-06-20"}})
        loved = {"amados": [{"nome": "Leite integral", "porque": "é o da Ana"}], "odiados": []}
        given = []
        with mock.patch.object(S.tastes, "home_tastes", lambda *a, **k: loved), mock.patch.object(S.weekly, "none_since", lambda cfg: given.append(cfg) or "2026-06-01"):
            st, d = self.asks("GET", "/api/estado")
        self.assertEqual(st, 200)
        self.assertEqual(d["amados"]["Leite integral"]["nome"], "Leite integral")
        self.assertEqual((d["parecidos"], d["procurados"]), ({"leite integral": ["sol"]}, {"leite integral": {"sol": "2026-06-20"}}))
        self.assertEqual((d["folhetos"]["sem_desde"], [i["produto"] for i in given[0]["lista"]]), ("2026-06-01", ["Leite integral", "Café Pilão 500 g"]))

    def test_the_keys_card(self):
        """Nas Integrações, o número do app e o endereço de volta aparecem como foram gravados; a senha, nunca."""
        S = self.S
        S.write_secrets({"shopee": {"app_id": "777", "secret": "s1"}, "ml": {"app_id": "123", "secret": "s2", "url_retorno": "https://exemplo.com/volta"}})
        _st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual((d["shopee"]["app_id"], d["ml"]["app_id"], d["ml"]["url_retorno"]), ("777", "123", "https://exemplo.com/volta"))
        self.assertFalse({"s1", "s2"} & set(json.dumps(d).split('"')))

    def test_the_text_to_fix(self):
        with mock.patch.object(self.S.vocabulary, "fix_text", lambda t: t.upper()):
            self.assertEqual(self.asks("GET", "/api/corrigir?texto=leite")[1], {"texto": "LEITE"})
            self.assertEqual(self.asks("GET", "/api/corrigir")[1], {"texto": ""})


class Saving(test_api_routes.RouteList):
    def test_what_the_page_already_had_is_not_done_again(self):
        """A página abriu depois do item posto pelo CorrerIA e o apagou: outra mudança no meio não o traz de volta."""
        S = self.S
        add = lambda name: S.use_tool("por_na_lista", {"produto": name}, "CorrerIA")
        add("Açúcar")
        base = S.load_config()["rev"]
        add("Sal")
        mine = {**S.load_config(), "rev": base, "lista": [{"produto": "Leite integral"}]}
        st, d = self.asks("PUT", "/api/config", mine)
        self.assertEqual((st, d.get("mesclado"), [i["produto"] for i in d["config"]["lista"]]), (200, True, ["Leite integral", "Sal"]))

    def test_mercado_livre_asks_again(self):
        """Outro endereço de volta ou outra senha: a autorização de antes não vale mais. O endereço gravado volta para a tela."""
        S = self.S
        for change in ({"url_retorno": "https://outro.exemplo.com"}, {"secret": "nova"}):
            S.write_secrets({"ml": {"app_id": "123", "secret": "s2", "url_retorno": "https://exemplo.com", "access_token": "t", "refresh_token": "r", "expira": 9e9}})
            _st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "123", "secret": "", "url_retorno": "https://exemplo.com", **change}})
            self.assertEqual((d["ml"]["conectado"], d["ml"]["url_retorno"]), (False, change.get("url_retorno", "https://exemplo.com")))
            self.assertNotIn("access_token", S.secret_keys()["ml"])

    def test_the_sync_says_the_revision(self):
        """O Sincronizar agora devolve a revisão da lista, para a tela saber que mudou."""
        S = self.S
        with S.cfg_lock:
            S.write_config({**S.load_config(), "rev": S._new_rev()})
        rev = S.load_config()["rev"]
        self.assertGreater(rev, 0)
        with mock.patch.object(S.list_sync, "sync_list", lambda: None):
            self.assertEqual(self.asks("POST", "/api/sincronizar-lista", {})[1]["rev"], rev)


class Routes(test_api_routes.RouteList):
    """Cada endereço leva à função dele o que a página mandou, e recusa o que veio sem nome."""

    def stub(self, module, **functions):
        for name, answer in functions.items():
            p = mock.patch.object(module, name, answer)
            p.start()
            self.addCleanup(p.stop)

    def get(self, address):
        return self.asks("GET", address)

    def post(self, address, body):
        return self.asks("POST", address, body)

    def test_cronologia_asks(self):
        """O CronologIA pergunta a limpeza e a hora de sair: com a chave e a opção ligada; falta uma, e não sai nada."""
        S = self.S
        on = {"apps": ["CronologIA"], "leave": True}
        self.stub(S.purchases, purchases_enabled=lambda cfg: on["apps"], cleanup_missing=lambda cfg: ["sabao"])
        self.stub(S.google_routes, leave_enabled=lambda cfg: on["leave"], time_to_leave=lambda d: {"local": d["local"]})
        key = S.integration_key()
        def both(key, app="CronologIA"):
            hdr = {"Authorization": "Bearer " + key, "X-App": app}
            st, d = self.asks("GET", "/api/integracao/limpeza", hdr=hdr)
            leave = self.asks("POST", "/api/integracao/sair", {"local": "Mercado Sol"}, hdr=hdr)
            return st, d.get("produtos"), leave[0], leave[1].get("local")
        self.assertEqual(both(key), (200, ["sabao"], 200, "Mercado Sol"))
        self.assertEqual(both("outra"), (401, None, 401, None))
        self.assertEqual(both(key, "MemorIA")[0], 401)
        on.update(apps=[], leave=False)
        self.assertEqual(both(key), (401, None, 401, None))

    def test_the_brands(self):
        """O item, a foto e a escolha da marca, com o que a página pediu; sem o item, o erro diz o que falta."""
        S = self.S
        self.stub(importlib.import_module("services.generics"), generics_only=lambda d, of: {"d": d, "de": of})
        self.stub(S.brands, item_brands=lambda name: "marcas de " + name, brand_photo=lambda i, big: (f"{i} {big}".encode(), "image/png"), choose_brand=lambda name, key: {"produto": f"{name} {key}"},
                  generic_item=lambda name, cfg: name == "Leite", request_brands=lambda name, once_more: f"busca {name} {once_more}")
        self.assertEqual(self.get("/api/marcas?item=Leite++integral&genericos_de=x")[1], {"d": "marcas de Leite integral", "de": "x"})
        self.assertEqual(self.get("/api/marcas?item=Leite")[1], {"d": "marcas de Leite", "de": ""})
        self.assertEqual(self.get("/api/marcas")[1], {"erro": "Mande o item."})
        self.assertEqual([self.get("/api/marcas/foto?id=7" + more)[1] for more in ("", "&grande=1")], [b"7 False", b"7 True"])
        self.assertEqual(self.post("/api/marcas/escolher", {"item": " Leite ", "chave": "sol"}), (200, {"produto": "Leite sol", "ok": True}))
        self.assertEqual(self.post("/api/marcas/escolher", {"item": "Leite"}), (200, {"produto": "Leite ", "ok": True}))
        self.assertEqual(self.post("/api/marcas/escolher", {"chave": "sol"})[0], 400)
        found = {"d": "busca Leite False", "de": None, "generico": True}
        self.assertEqual(self.post("/api/marcas", {"item": "Leite", "so_generico": True}), (202, found))
        self.assertEqual(self.post("/api/marcas", {"item": "Leite Sol", "so_generico": True}), (200, {"item": "Leite Sol", "generico": False}))
        self.assertEqual(self.post("/api/marcas", {"item": "Leite Sol"}), (202, {**found, "d": "busca Leite Sol False"}))
        S.write_config({**S.load_config(), "cep": ""})
        self.assertEqual(self.post("/api/marcas", {"item": "Leite"})[0], 400)

    def test_love_and_hate(self):
        """O coração da linha vai para o InventarIA; não é uma busca de marcas."""
        self.stub(self.S.tastes, mark_taste=lambda d: (200, {"gosto": d["item"]}))
        self.assertEqual(self.post("/api/gostos", {"item": "Leite"}), (200, {"gosto": "Leite"}))

    def test_rating_and_name(self):
        """Um produto de duas letras tem avaliação; o de uma, não. E o nome do item chega inteiro."""
        self.stub(self.S.reviews, rating_state=lambda p, now: {"p": p, "atual": now})
        self.stub(self.S.item_name, item_label=lambda t: t.upper())
        self.assertEqual([self.get("/api/avaliar?produto=" + p)[1] for p in ("TV&atual=LG", "TV", "T", "")], [{"p": "TV", "atual": "LG"}, {"p": "TV", "atual": None}, {"erro": "Mande o produto."}, {"erro": "Mande o produto."}])
        self.assertEqual([self.get("/api/nome-item" + q)[1] for q in ("?nome=leite", "")], [{"nome": "LEITE"}, {"nome": ""}])

    def test_the_way_to_the_stores(self):
        """O caminho de carro usa as lojas da última busca; sem caminho, a resposta diz por quê."""
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [{"id": "mercados"}]})
        cats = lambda of: [c["id"] for c in of.get("categorias") or []]
        self.stub(S.google_routes, store_routes=lambda cfg, of: cats(of), itinerary_route=lambda cfg, of, ids: {"cats": cats(of), "ids": ids} if ids else None, erro_das_rotas=lambda: "sem chave")
        self.assertEqual(self.get("/api/rotas")[1]["lojas"], ["mercados"])
        self.assertEqual(self.post("/api/rotas/roteiro", {"ids": ["a", 2]})[1], {"cats": ["mercados"], "ids": ["a", "2"]})
        self.assertEqual(self.post("/api/rotas/roteiro", {})[1], {"erro": "sem chave"})

    def test_bought_and_undone(self):
        """O Comprei hoje e o Desfazer dele: o nome de duas letras vale, e os dias vão de 1 a 3650 (ou nenhum)."""
        self.stub(self.S.inventory, inventaria_comprado=lambda name, days, *a: {"nome": name, "dias": days}, inventaria_desfazer=lambda name, until, *a: {"nome": name, "ate": until})
        for days, want in ((None, 200), (1, 200), (3650, 200), (0, 400), (3651, 400), (True, 400), ("7", 400)):
            self.assertEqual(self.post("/api/reposicao/comprado", {"nome": "Pá", "dias": days})[0], want, days)
        self.assertEqual([self.post("/api/reposicao/comprado", {"nome": n, "dias": 7})[0] for n in ("P", "")], [400, 400])
        self.assertEqual(self.post("/api/reposicao/comprado", {"nome": "Pá", "dias": 7})[1], {"nome": "Pá", "dias": 7})
        for name, until, want in (("Pá", "2026-06-20", 200), ("Pá", "", 200), ("Pá", "amanhã", 400), ("Pá", None, 400), ("P", "", 400), ("P", "2026-06-20", 400), ("", "", 400)):
            self.assertEqual(self.post("/api/reposicao/desfeito", {"nome": name, "dura_ate": until})[0], want, (name, until))
        self.assertEqual(self.post("/api/reposicao/desfeito", {"nome": " Pá ", "dura_ate": "2026-06-20"})[1], {"nome": "Pá", "ate": "2026-06-20"})


if __name__ == "__main__":
    unittest.main()
