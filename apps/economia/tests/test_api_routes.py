"""Cada rota da API (a classe Painel do server.py) no mesmo processo, com o Home Assistant e as lojas falsas: os caminhos
de sucesso e os de erro (corpo inválido ou grande, IA desligada, HA fora, busca ou teste já rodando), o acesso só pelo
ingress e as chaves que nunca voltam. O test_api.py e o test_api_flows.py fazem o mesmo com o servidor num processo."""
import sys
import base64
import http.client
import io
import json
import os
import socket
import threading
import urllib.error
import urllib.request
import zipfile
from unittest import mock

from support import CEP, Scenario, category, spoils, kept, prod, bad, read_screen

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 32).decode()


class RouteList(Scenario):
    def setUp(self):
        super().setUp()
        S = self.S
        self.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        self.srv.daemon_threads = True
        self.srv.handle_error = lambda *a: None  # cliente que fecha antes da resposta (os testes de tamanho)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.config(lista=[{"produto": "Leite integral"}, {"produto": "Café Pilão 500 g"}])

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def asks(self, method, full_path, body=None, raw=None, hdr=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        h = dict({"Content-Type": "application/json"} if data is not None else {}, **(hdr or {}))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                self.hdr, d = r.headers, r.read()
                st = r.status
        except urllib.error.HTTPError as e:
            self.hdr, d, st = e.headers, e.read(), e.code
        if self.hdr.get("Content-Type", "").startswith("application/json"):
            return st, json.loads(d)
        return st, d

    def size_only(self, method, full_path, dimension):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest(method, full_path)
        c.putheader("Content-Length", str(dimension))
        c.endheaders()
        r = c.getresponse()
        d = json.loads(r.read() or b"{}")
        c.close()
        return r.status, d

    def wait_reading(self, job):
        return self.waits(lambda: self.S.READINGS[job] if self.S.READINGS[job]["status"] != "lendo" else None)


class Page(RouteList):
    def test_pagina_e_index(self):
        import gzip as _gzip
        for c in ("/", "/index.html"):
            st, html = self.asks("GET", c)
            self.assertEqual(st, 200)
            self.assertIn(b"<title>EconomIA</title>", html)
            self.assertEqual(self.hdr["Cache-Control"], "no-cache")
            self.assertEqual(self.hdr["X-Content-Type-Options"], "nosniff")
            self.assertEqual(self.hdr["Referrer-Policy"], "same-origin")
            self.assertEqual(self.hdr["Cross-Origin-Resource-Policy"], "same-origin")
            self.assertIn("frame-ancestors 'self'", self.hdr.get("Content-Security-Policy", ""))
            # a página tem os scripts escritos nela: rodam pelo hash, nunca pelo 'unsafe-inline' (security.py)
            self.assertIn("script-src 'self' 'sha256-", self.hdr.get("Content-Security-Policy", ""))
            self.assertNotIn("'unsafe-inline' ", self.hdr["Content-Security-Policy"].split("style-src")[0])
            self.assertIn("geolocation=()", self.hdr.get("Permissions-Policy", ""))
        etag, csp = self.hdr["ETag"], self.hdr.get("Content-Security-Policy")
        self.assertTrue(etag)
        st304, _ = self.asks("GET", "/", hdr={"If-None-Match": etag})
        # o 304 leva a mesma CSP: o navegador troca a guardada pela do 304, e sem os hashes os scripts da página não rodavam
        self.assertEqual((st304, self.hdr.get("Content-Security-Policy")), (304, csp))
        stgz, raw = self.asks("GET", "/", hdr={"Accept-Encoding": "gzip"})
        self.assertEqual((stgz, self.hdr.get("Content-Encoding"), self.hdr.get("Vary")), (200, "gzip", "Accept-Encoding"))
        self.assertIn(b"<title>EconomIA</title>", _gzip.decompress(raw))

    def test_fontes(self):
        st, d = self.asks("GET", "/fonts/barlow-condensed-700.woff")
        self.assertEqual((st, self.hdr["Content-Type"], d[:4]), (200, "font/woff", b"wOFF"))
        self.assertEqual(self.hdr["Cache-Control"], "public, max-age=604800", "7 dias, como nos outros apps (shared/python/http_app.py)")
        self.assertEqual(self.asks("GET", "/fonts/barlow-condensed-700.woff", hdr={"If-None-Match": self.hdr["ETag"]})[0], 304)
        self.assertEqual(self.asks("GET", "/fonts/nao-existe.woff")[0], 404)
        st, d = self.asks("GET", "/fonts/OFL.txt")
        self.assertEqual(st, 200, "a licença das fontes (nome com maiúsculas) também abre")
        self.assertIn(b"SIL", d)
        self.assertEqual(self.asks("GET", "/fonts/../server.py")[0], 404, "só nomes simples de fonte")

    def test_saude_e_rota_que_nao_existe(self):
        self.assertEqual(self.asks("GET", "/api/saude"), (200, {"ok": True}))
        self.assertEqual(self.asks("GET", "/api/nada"), (404, {"erro": "Não encontrado"}))
        self.assertEqual(self.asks("PUT", "/api/nada", {"a": 1}), (404, {"erro": "Não encontrado"}))
        self.assertEqual(self.asks("POST", "/api/nada", {"a": 1}), (404, {"erro": "Não encontrado"}))

    def test_so_pelo_ingress(self):
        S = self.S
        S.ALLOW_ALL, S.INGRESS_IPS = False, {"172.30.32.2"}
        st, d = self.asks("GET", "/api/estado")
        self.assertEqual((st, d), (403, {"erro": "Acesso só pelo Home Assistant."}))
        self.assertEqual(self.asks("PUT", "/api/config", {"cep": "1"})[0], 403)
        self.assertEqual(self.asks("POST", "/api/buscar")[0], 403)
        self.assertNotEqual(S.load_config().get("cep"), "1", "nada gravado")


class State(RouteList):
    def test_does_not_read_the_same_thing_again(self):
        """A página pede o estado a cada 45 s: o config e as ofertas passam adiante, em vez de serem lidos de novo."""
        self.config(lista=[{"produto": "Café"}])
        sys.modules["services.number_options"].number("google_pct")  # as opções já lidas, como depois do primeiro pedido
        for route, config_times, offer_times in (("/api/estado", 2, 2), ("/api/graficos", 2, 1)):  # a outra é a de quem confere as lojas e a de quem vê se os dados abriram
            read, asked = self.S.read_json, []
            with mock.patch.object(self.S, "_open_config", side_effect=self.S._open_config) as opened, \
                    mock.patch.object(self.S, "read_json", side_effect=lambda path, *a: asked.append(path) or read(path, *a)):
                self.assertEqual(self.asks("GET", route)[0], 200)
            self.assertEqual((opened.call_count, asked.count(self.S.OFFERS)), (config_times, offer_times), route)

    def test_the_open_screen_asks_if_anything_changed_without_reading_the_house(self):
        S, read, seen = self.S, self.S.DATABASE.read, []
        rev = lambda: self.asks("GET", "/api/rev")[1]  # noqa: E731
        with mock.patch.object(S.DATABASE, "read", side_effect=lambda doc: seen.append(doc) or read(doc)):
            first = rev()
            self.assertEqual(sorted(first), ["correria", "dados", "rev", "sem_banco", "sync"])
            seen.clear()
            self.assertEqual([rev() for _ in range(3)], [first] * 3)
            # a sincronização e o CorrerIA mudam sem mexer na revisão
            with mock.patch.dict(S.SYNC, ultima="2026-12-30T10:00:00", erro="A lista saiu do Home Assistant."), mock.patch.dict(S.CORRERIA_USAGE, ultimo={"app": "Claude"}):
                now = rev()
            self.assertEqual((now["sync"]["ultima"], now["sync"]["erro"], now["correria"]), ("2026-12-30T10:00:00", "A lista saiu do Home Assistant.", {"ligada": False, "ultimo": {"app": "Claude"}}))
            self.assertEqual((now["rev"], seen), (first["rev"], []), "nada mudou no banco: nada é lido")
            S.write_config({**S.load_config(), "lista": [{"produto": "Arroz"}], "correria": True})
            seen.clear()
            after = rev()
            self.assertEqual((after["rev"], after["correria"]["ligada"]), (S.load_config()["rev"], True))
            self.assertGreater(after["rev"], first["rev"])
            seen.clear()
            self.assertEqual((rev(), seen), (after, []))
            S.DATABASE.write("ofertas", {"lista": [], "categorias": []})  # outro documento no mesmo banco
            self.assertEqual((rev(), seen), (after, ["config"]))
        everything = self.asks("GET", "/api/estado")[1]
        self.assertEqual({k: everything[k] for k in after if k != "rev"}, {k: v for k, v in after.items() if k != "rev"}, "o mesmo que o estado diz")

    def test_estado_com_o_usuario_do_ingress(self):
        _st, d = self.asks("GET", "/api/estado", hdr={"X-Remote-User-Display-Name": "Davi"})
        self.assertEqual(d["usuario"], "Davi")
        self.assertEqual(set(d), {"config", "ofertas", "comparacoes", "usuario", "busca", "sync", "uso_ia", "clubes", "nomes_dos_clubes", "lojas_online", "buscas", "similares", "parecidos", "procurados", "precos_dia", "correria", "atalho", "carrinho", "amados", "dados", "sem_banco", "sem_resposta", "farmacia_popular", "reclame_aqui", "pela_api", "baixas", "tabelas", "folhetos"})
        self.assertEqual(d["dados"], {}, "nada a contar do arquivo dos dados")
        self.assertIsNone(self.asks("GET", "/api/estado")[1]["usuario"])

    def test_o_caminho_do_atalho_no_celular(self):
        # Opções › Atalho no celular: o painel do app no Home Assistant, pelo nome do contêiner (o slug com traços)
        self.assertEqual(self.S.shortcut("a1b2c3d4-ofertas-do-bairro"), "/app/a1b2c3d4_ofertas_do_bairro")
        self.assertEqual(self.S.shortcut("local-ofertas-do-bairro"), "/app/local_ofertas_do_bairro")
        for h in ("meu-computador", "ofertas-do-bairro", "a1b2-resolvia", "A1-ofertas-do-bairro"):
            self.assertIsNone(self.S.shortcut(h), h)
        with mock.patch.dict(os.environ, {"OFERTAS_HOST": "a1b2c3d4-ofertas-do-bairro"}):
            self.assertEqual(self.asks("GET", "/api/estado")[1]["atalho"], "/app/a1b2c3d4_ofertas_do_bairro")

    def test_busca_e_uso(self):
        # Mais a fila e o estado de cada item pedido; sem as marcas de tempo e de vez
        self.assertEqual(self.asks("GET", "/api/busca")[1], dict({k: v for k, v in self.S.SEARCH.items() if k not in ("desde", "expira", "vez", "oferta")},
                                                               fila=0, comparando=[], tudo="", itens={}))
        self.assertEqual(self.asks("GET", "/api/uso-ia")[1]["hoje"]["chamadas"], 0)

    def test_corrigir_sem_vocabulario(self):
        self.assertEqual(self.asks("GET", "/api/corrigir?texto=leite")[1], {"texto": None})

    def test_sugestoes_ao_digitar(self):
        self.assertIn("Tira manchas Vanish", self.asks("GET", "/api/sugestoes?q=vanish")[1]["nomes"], "1.33.0: a lista pronta")
        self.S.ITEMS_FILE = ""  # daqui para baixo, só o vocabulário das lojas
        self.assertEqual(self.asks("GET", "/api/sugestoes?q=sab%C3%A3o")[1], {"nomes": []}, "sem vocabulário, nenhuma")
        self.S.learn_names(["Sabão em Pó Marca Um 1kg", "Sabão em Pó Marca Dois 2kg", "Sabão Líquido Marca Um 1L"], ["Marca Um", "Marca Dois"])
        self.S.write_vocab()  # como depois de uma busca: o vocabulário novo refaz as contas
        self.assertEqual(self.asks("GET", "/api/sugestoes?q=sab%C3%A3o")[1], {"nomes": ["Sabão em pó"]}, "visto duas vezes; o líquido, uma")
        self.assertEqual(self.asks("GET", "/api/sugestoes")[1], {"nomes": []}, "sem o texto")

    def test_o_carrinho_com_a_pagina_de_erro_do_site(self):
        S = self.S
        S.simulate_cart = lambda *a: json.loads("<html>em manutenção</html>")
        self.assertEqual(self.asks("POST", "/api/carrinho", {"loja": "Mercado Sol", "itens": [{"produto": "Leite integral"}]}),
                         (502, {"erro": "O site da loja não respondeu. Tente de novo."}), "1.144.0: era «Expecting value: line 1 column 1 (char 0)»")
        S.simulate_cart = lambda *a: (_ for _ in ()).throw(S.SearchError("O Mercado Sol não entrega no seu CEP."))
        self.assertEqual(self.asks("POST", "/api/carrinho", {"loja": "Mercado Sol", "itens": []}), (400, {"erro": "O Mercado Sol não entrega no seu CEP."}))

    def test_produto_por_codigo_com_erro(self):
        S = self.S
        S.product_by_ean = lambda e, c: (_ for _ in ()).throw(RuntimeError("caiu"))
        self.assertEqual(self.asks("GET", "/api/produto-por-codigo?ean=7891000100103")[1], {"ok": False, "msg": "Não consegui procurar agora. Tente de novo."})
        self.assertTrue(any("caiu)" in m for m in self.log), "1.144.0: o texto do programa só no Registro")

    def test_produto_por_codigo_na_loja(self):
        self.stores.catalog["giassi"] = [prod("Leite Integral Tirol 1L", 4.89, ean="7891000100103")]
        _st, d = self.asks("GET", "/api/produto-por-codigo?ean=7891000100103")
        self.assertEqual((d["ok"], d["fonte"], d["preco"]), (True, "Giassi", 4.89))


class Config(RouteList):
    def test_revisao_antiga_junta_o_que_veio_do_ha(self):
        S = self.S
        rev = S.load_config()["rev"]
        S.JOURNAL.append({"tipo": "novo", "produto": "Pão francês", "rev": rev + 1})
        S.write_config(S.load_config())  # o HA gravou depois
        _st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Leite integral"}]})
        self.assertTrue(d["mesclado"])
        self.assertEqual([i["produto"] for i in d["config"]["lista"]], ["Leite integral", "Pão francês"])
        self.assertEqual(d["config"]["rev"], rev + 2)

    def test_revisao_em_dia_nao_mistura(self):
        rev = self.S.load_config()["rev"]
        self.S.JOURNAL.append({"tipo": "novo", "produto": "Pão francês", "rev": rev})
        _st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": []})
        self.assertEqual((d["mesclado"], d["config"]["lista"]), (False, []))

    def test_revisao_velha_que_o_diario_nao_cobre_da_409(self):
        """A revisão completa: o celular aberto desde ontem não grava por cima do que o computador pôs (antes: «Salvo» e
        os itens do computador sumiam). 409 com a configuração de agora; a mesma página (X-Pagina), com o Salvar de antes
        ainda a caminho, grava; a cor, o restaurar e o Começar do zero não entram no diário; depois de reiniciar, 409."""
        S = self.S
        pc, cel = {"X-Pagina": "pc-ana"}, {"X-Pagina": "celular-beto"}
        rev = S.load_config()["rev"]
        st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Arroz"}]}, hdr=pc)
        self.assertEqual((st, d["config"]["rev"]), (200, rev + 1))
        st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Arroz"}, {"produto": "Feijão"}]}, hdr=pc)
        self.assertEqual((st, d["mesclado"], d["config"]["rev"]), (200, False, rev + 2), "a mesma página, dois Salvar seguidos: grava")
        st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Leite integral"}]}, hdr=cel)
        self.assertEqual((st, d["erro"]), (409, "A lista mudou em outro aparelho. Confira e tente de novo."))
        self.assertEqual([i["produto"] for i in d["config"]["lista"]], ["Arroz", "Feijão"], "volta o que está gravado, para a página mostrar")
        self.assertEqual([i["produto"] for i in S.load_config()["lista"]], ["Arroz", "Feijão"], "nada foi gravado por cima")
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": []})[0], 409, "sem dizer a página: também")
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": -10 ** 12, "cep": CEP, "lista": []}, hdr=pc)[0], 409, "muito para trás: nem confere")
        # a cor da casa (outro aparelho) não entra no diário; a da mesma página, sim
        rev = S.load_config()["rev"]
        S.write_color("azul", False)
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": []}, hdr=cel)[0], 409)
        rev = S.load_config()["rev"]
        self.assertEqual(self.asks("POST", "/api/cor", {"cor": "verde", "cor_dia": False}, hdr=cel)[1]["rev"], rev + 1)
        st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [], "cor": "verde", "cor_dia": False}, hdr=cel)
        self.assertEqual((st, d["config"]["cor"]), (200, "verde"))
        # Começar do zero em outro aparelho
        rev = S.load_config()["rev"]
        S.reset()
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Café"}]}, hdr=pc)[0], 409)
        # depois de reiniciar: o diário e as páginas de antes ficam na memória do processo que acabou
        rev = S.load_config()["rev"]
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": []}, hdr=pc)[0], 200)
        S.JOURNAL.clear()
        S.REV_PAGE.clear()
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": [{"produto": "Café"}]}, hdr=pc)[0], 409)
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": "abc", "cep": CEP}), (400, {"erro": "Revisão inválida."}))
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": [1], "cep": CEP})[0], 400)
        # a página: manda o X-Pagina no Salvar e na cor, e no 409 junta o que está gravado com o que mudou e manda de novo
        page = read_screen()
        self.assertIn("fetch('api/config', {method:'PUT', headers:{'Content-Type':'application/json', 'X-Pagina':PAGE}", page)
        self.assertIn("fetch('api/cor', {method:'POST', headers:{'Content-Type':'application/json', 'X-Pagina':PAGE}", page)
        self.assertIn("if (r.status === 409 && occasion < 6) return r.json().then(function(j){", page)
        self.assertIn("mergeWith(j.config); everything();", page)

    def test_o_disco_cheio_responde_com_o_motivo(self):
        """O erro ao gravar fechava a conexão, e a página dizia «Sem conexão»; agora 500 com o motivo, e nada muda."""
        S = self.S
        rev = S.load_config()["rev"]
        with mock.patch.object(S, "write_config", side_effect=OSError(28, "No space left on device")):
            st, d = self.asks("PUT", "/api/config", {"rev": rev, "cep": CEP, "lista": []})
        self.assertEqual((st, d), (500, {"erro": "Não consegui salvar. Veja se há espaço livre no Home Assistant e tente de novo."}))
        self.assertTrue(any("gravar o config.json" in m and "No space left" in m for m in self.log), self.log)
        self.assertEqual((S.load_config()["rev"], len(S.load_config()["lista"])), (rev, 2), "a lista fica como estava")

    def test_ferramenta_que_quebra_responde(self):
        """A revisão: um erro que não é ToolError (um tipo inesperado num argumento) fechava a conexão sem resposta."""
        S = self.S
        self.config(lista=[{"produto": "Café"}], correria=True)
        hdr = {"Authorization": "Bearer " + S.correria_key(), "X-App": "CorrerIA"}
        with mock.patch.dict(S.TOOL_IMPL, {"lista": lambda a, cfg, of: 1 / 0}):
            st, d = self.asks("POST", "/api/integracao/ferramentas", {"nome": "lista"}, hdr=hdr)
        self.assertEqual((st, d), (500, {"erro": "O EconomIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do EconomIA."}))
        self.assertTrue(any("ferramenta lista" in m and "division by zero" in m for m in self.log))
        # mudar_opcoes com uma lista dentro da lista: antes, TypeError (unhashable) e a conexão fechava
        st, d = self.asks("POST", "/api/integracao/ferramentas", {"nome": "mudar_opcoes", "argumentos": {"tipos": [["mercados"]]}}, hdr=hdr)
        self.assertEqual((st, d["erro"]), (400, "tipos: pelo menos um de mercados, farmacias, petshops e online."))

    def test_o_diario_cortado_nao_cobre_a_revisao_que_perdeu_entradas(self):
        """O diário guarda as últimas JOURNAL_MAX mudanças: a revisão que perdeu uma parte delas não é juntada pela metade."""
        S = self.S
        S.JOURNAL_MAX = 3
        S._in_journal([{"tipo": "novo", "produto": "A"}], 10)
        S._in_journal([{"tipo": "novo", "produto": "B"}, {"tipo": "novo", "produto": "C"}], 11)
        self.assertEqual(S.JOURNAL_CUTOFF["rev"], 0)
        S._in_journal([{"tipo": "novo", "produto": "D"}, {"tipo": "novo", "produto": "E"}], 12)
        self.assertEqual([d["produto"] for d in S.JOURNAL], ["C", "D", "E"])
        self.assertEqual(S.JOURNAL_CUTOFF["rev"], 11, "a 11 perdeu o B")
        self.assertTrue(S._without_merging(10, 12, ""), "a 11 não está inteira no diário")
        self.assertFalse(S._without_merging(11, 12, ""))
        S.REV_PAGE.clear()
        for r in range(20, 25):
            S._of_page(r, "pc-ana")
        S._of_page(26, "")
        self.assertEqual(S.REV_PAGE, {22: "pc-ana", 23: "pc-ana", 24: "pc-ana"}, "ficam as últimas; sem o X-Pagina, nada")

    def test_guarda_versao_e_falha_da_versao_nao_impede(self):
        S = self.S
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP})
        self.assertEqual(len(S.list_versions()), 1, "cópia automática antes de gravar")
        S.store_version = lambda *a, **k: (_ for _ in ()).throw(OSError("disco cheio"))
        st, d = self.asks("PUT", "/api/config", {"rev": 99, "cep": "2"})
        self.assertEqual((st, d["config"]["cep"]), (200, "2"))
        self.assertIn("versão anterior: disco cheio", self.log)

    def test_beneficios_do_clube_pela_rota(self):
        """POST /api/clube/beneficios; o que a IA achou vai para a página em /api/estado (clubes)."""
        self.ha.ai_answers(("benefícios do clube", "da loja Mercado Sol"), {"clube": "Clube Sol", "beneficios": [{"titulo": "Preço de clube", "detalhe": "Nos produtos marcados."}]})
        st, d = self.asks("POST", "/api/clube/beneficios", {"nome": "Mercado Sol"})
        self.assertEqual((st, d["clube"]), (200, "Clube Sol"))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["clubes"][self.S.store_key("Mercado Sol")]["beneficios"][0]["titulo"], "Preço de clube")
        self.assertEqual(self.asks("POST", "/api/clube/beneficios", {"nome": ""}), (400, {"erro": "Qual loja?"}))
        self.assertEqual(self.asks("POST", "/api/clube/beneficios", raw=b"[1]")[0], 400)
        self.config(usar_ia=False)
        self.assertEqual(self.asks("POST", "/api/clube/beneficios", {"nome": "Mercado Sol"})[0], 409)

    def test_mercados_da_regiao_pela_rota(self):
        """POST /api/regiao/atualizar (Mais › Lojas › Compras online); não durante a busca."""
        st, d = self.asks("POST", "/api/regiao/atualizar", {"mercados_entrega": False})
        self.assertEqual((st, d), (200, {"ok": True, "msg": ""}))
        st, d = self.asks("POST", "/api/regiao/atualizar", raw=b"[1]")
        self.assertEqual(st, 200, "corpo estranho: vale a configuração gravada")
        self.S.SEARCH["rodando"] = True
        try:
            self.assertEqual(self.asks("POST", "/api/regiao/atualizar", {})[1], {"ok": False, "msg": "Espere a busca terminar."})
        finally:
            self.S.SEARCH["rodando"] = False

    def test_ligar_sensores_publica_no_ha(self):
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "sensores": True})
        self.waits(lambda: "sensor.economia_ia_hoje" in self.ha.states, msg="o sensor não apareceu")
        # Com o Usar IA desligado, o sensor da IA sai e os da lista ficam
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "sensores": True, "usar_ia": False})
        self.waits(lambda: "sensor.economia_ia_hoje" not in self.ha.states, msg="sem a IA, o sensor da IA não saiu")
        self.assertIn("sensor.economia_melhor_loja", self.ha.states, "os da lista ficam")
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "sensores": True, "usar_ia": True})
        self.waits(lambda: "sensor.economia_ia_hoje" in self.ha.states, msg="com a IA de novo, o sensor não voltou")
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "sensores": False})
        self.waits(lambda: "sensor.economia_ia_hoje" not in self.ha.states, msg="o sensor não saiu")

    def test_desligar_os_postos_tira_o_sensor_da_gasolina(self):
        # O sensor da gasolina só com os Postos de combustível, na hora
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "sensores": True})
        self.waits(lambda: "sensor.economia_gasolina" in self.ha.states, msg="o sensor da gasolina não apareceu")
        self.asks("PUT", "/api/config", {"rev": 99, "cep": CEP, "sensores": True, "postos": False})
        self.waits(lambda: "sensor.economia_gasolina" not in self.ha.states, msg="sem os Postos, o sensor da gasolina não saiu")
        self.assertIn("sensor.economia_hora_de_repor", self.ha.states, "o da hora de repor fica")

    def test_corpo_vazio_invalido_ou_grande(self):
        self.assertEqual(self.asks("PUT", "/api/config", raw=b""), (400, {"erro": "O pedido veio vazio."}))
        self.assertEqual(self.asks("PUT", "/api/config", raw=b"[1]"), (400, {"erro": "Conteúdo inválido."}))
        self.assertEqual(self.asks("PUT", "/api/config", raw="ç".encode("latin-1")), (400, {"erro": "Conteúdo inválido."}))
        self.assertEqual(self.size_only("PUT", "/api/config", 8 * self.S.MAX_BODY + 1)[0], 413)

    def test_corpo_invalido_em_cada_rota(self):
        for method, route in (("PUT", "/api/integracoes"), ("PUT", "/api/ofertas"), ("POST", "/api/ler-encarte"), ("POST", "/api/ler-lista"),
                             ("POST", "/api/integracoes/ml/conectar"), ("POST", "/api/memoria-ia"), ("POST", "/api/cor"), ("POST", "/api/graficos/ordem"),
                             ("POST", "/api/backup/restaurar"), ("POST", "/api/versoes/restaurar"), ("POST", "/api/versoes/guardar"),
                             ("POST", "/api/importar/planilha"), ("POST", "/api/testar-ia"), ("POST", "/api/chat"), ("POST", "/api/reposicao/comprado"), ("POST", "/api/reposicao/desfeito"),
                             ("POST", "/api/limpar-preco"), ("POST", "/api/avaliar"), ("POST", "/api/marcas"), ("POST", "/api/marcas/escolher"),
                             ("POST", "/api/gostos"), ("POST", "/api/carrinho"), ("POST", "/api/comparar"), ("POST", "/api/buscar-itens")):
            with self.subTest(rota=route):
                self.assertEqual(self.asks(method, route, raw=b'["nao", "objeto"]'), (400, {"erro": "Conteúdo inválido."}))
        self.assertEqual(self.S.secret_keys(), {}, "nada gravado")
        self.assertIsNone(self.S.read_json(self.S.OFFERS))

    def test_put_ofertas(self):
        self.assertEqual(self.asks("PUT", "/api/ofertas", {"lista": []}), (400, {"erro": "Faltou a lista de categorias."}))
        self.assertEqual(self.asks("PUT", "/api/ofertas", {"categorias": [], "lista": []}), (200, {"ok": True}))
        self.assertEqual(self.S.read_json(self.S.OFFERS), {"categorias": [], "lista": []})

    def test_limpar_o_preco_de_um_item(self):
        """O item volta a ficar sem preço, e só ele."""
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [], "lista": [{"produto": "Leite integral", "precos": {}}, {"produto": "Café Pilão 500 g", "precos": {}}],
                                  "relatorio": {"sem_preco": ["LEITE integral", "Arroz"], "sugestoes": {"Leite integral": ["Leite"], "Arroz": ["Arroz 5 kg"]}}})
        stored = (S.SIMILAR, S.SEARCHED_ONES, S.BRANDS, S.SIMILAR_FILE)
        for file in stored:
            S.write_json(file, {"leite integral": {"x": 1}, "cafe pilao 500 g": {"x": 2}})
        self.assertEqual(self.asks("POST", "/api/limpar-preco", {"produto": "  Leite   integral "}), (200, {"ok": True, "produto": "Leite integral"}))
        of = S.read_json(S.OFFERS)
        self.assertEqual([i["produto"] for i in of["lista"]], ["Café Pilão 500 g"])
        self.assertEqual(of["relatorio"], {"sem_preco": ["Arroz"], "sugestoes": {"Arroz": ["Arroz 5 kg"]}})
        self.assertEqual([list(S.read_json(file)) for file in stored], [["cafe pilao 500 g"]] * 4)
        self.assertEqual(self.asks("POST", "/api/limpar-preco", {"produto": " "}), (400, {"erro": "Mande o produto."}))
        long = "Ração seca Bom Bicho para gatos adultos castrados, sabor salmão com arroz integral, vegetais selecionados e fibras naturais, pacote econômico com fecho que abre e fecha, de 10,1 kg"
        S.write_json(S.OFFERS, {"categorias": [], "lista": [{"produto": long, "precos": {}}], "relatorio": {}})
        self.assertEqual(self.asks("POST", "/api/limpar-preco", {"produto": long}), (200, {"ok": True, "produto": long}))
        self.assertEqual(S.read_json(S.OFFERS)["lista"], [], "o nome vai até 200 letras: cortado com 160, dizia que limpou e o preço ficava")

    def test_a_memoria_da_ia(self):
        st, d = self.asks("POST", "/api/memoria-ia", {"acao": "nova", "texto": "O café é sempre o da marca azul"}, hdr={"X-Remote-User-Name": "ana"})
        self.assertEqual((st, [x["texto"] for x in d["lista"]]), (200, ["O café é sempre o da marca azul"]))
        self.assertEqual(self.asks("POST", "/api/memoria-ia", {"acao": "nova", "texto": " "}), (400, {"erro": "Escreva o que é para lembrar."}))

    def test_o_inventaria_pela_rota_das_compras(self):
        S = self.S
        self.config(lista=[{"produto": "Leite integral"}], repor={"inventario": True})
        S.publish_integration()
        hdr = {"Authorization": "Bearer " + S.read_json(S.INTEGRATION_FILE)["chave"]}
        st, d = self.asks("POST", "/api/integracao/compras", {"nome": "Creme de mãos", "acao": "lista"}, hdr=hdr)
        self.assertEqual((st, d["na_lista"], bool(d["texto"])), (200, True, True))
        self.assertIn("Creme de mãos", [i["produto"] for i in S.load_config()["lista"]])
        self.assertEqual(self.asks("POST", "/api/integracao/compras", {"nome": "Creme de mãos", "acao": "outra"}, hdr=hdr)[0], 400)
        self.assertEqual(self.asks("POST", "/api/integracao/compras", raw=b"[1]", hdr=hdr), (400, {"erro": "Conteúdo inválido."}))
        self.assertEqual(self.asks("GET", "/api/integracao/compras?nome=", hdr=hdr), (400, {"erro": "Mande nome."}))
        self.assertEqual(self.asks("POST", "/api/integracao/compras", {"nome": "Creme de mãos", "acao": "lista"})[0], 401, "sem a chave")


class Integrations(RouteList):
    def test_shopee_guarda_mantem_e_apaga(self):
        S = self.S
        _st, d = self.asks("PUT", "/api/integracoes", {"shopee": {"app_id": " 183 0000 0001 ", "secret": "s1"}})
        self.assertEqual(d["shopee"], {"app_id": "18300000001", "tem_senha": True})
        self.asks("PUT", "/api/integracoes", {"shopee": {"app_id": "18300000001", "secret": ""}})
        self.assertEqual(S.secret_keys()["shopee"]["secret"], "s1", "senha em branco mantém a guardada")
        self.asks("PUT", "/api/integracoes", {"shopee": {"app_id": "999", "secret": ""}})
        self.assertEqual(S.secret_keys()["shopee"]["secret"], "", "outro App ID: a senha antiga não vale")
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"shopee": {"app_id": "", "secret": "x"}})[0], 400)
        self.asks("PUT", "/api/integracoes", {"shopee": None})
        self.assertNotIn("shopee", S.secret_keys())

    def test_aliexpress_guarda_mantem_e_apaga(self):
        """App Key e App Secret, como a Shopee; o App Secret nunca volta."""
        S = self.S
        st, d = self.asks("PUT", "/api/integracoes", {"aliexpress": {"app_key": " 512 345 ", "secret": " seg redo "}})
        self.assertEqual(d["aliexpress"], {"app_key": "512345", "tem_senha": True})
        self.assertEqual(S.secret_keys()["aliexpress"], {"app_key": "512345", "secret": "segredo"})
        self.asks("PUT", "/api/integracoes", {"aliexpress": {"app_key": "512345", "secret": ""}})
        self.assertEqual(S.secret_keys()["aliexpress"]["secret"], "segredo", "App Secret em branco mantém o guardado")
        _st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual(d["aliexpress"], {"app_key": "512345", "tem_senha": True})
        self.assertNotIn("segredo", json.dumps(d))
        self.asks("PUT", "/api/integracoes", {"aliexpress": {"app_key": "999", "secret": ""}})
        self.assertEqual(S.secret_keys()["aliexpress"]["secret"], "", "outro App Key: o App Secret antigo não vale")
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"aliexpress": {"app_key": "", "secret": "x"}}), (400, {"erro": "Falta o App Key do AliExpress."}))
        self.asks("PUT", "/api/integracoes", {"aliexpress": None})
        self.assertNotIn("aliexpress", S.secret_keys())

    def test_serpapi_guarda_mantem_e_apaga(self):
        S = self.S
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"serpapi": {"key": " "}}), (400, {"erro": "Falta a chave do SerpApi."}))
        _st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"key": " chave 123 "}})
        self.assertEqual(S.secret_keys()["serpapi"], {"key": "chave123", "amazon": True, "shopping": True, "ml": True})
        self.assertNotIn("chave123", json.dumps(d), "a chave nunca volta para a página")
        self.asks("PUT", "/api/integracoes", {"serpapi": {"amazon": False}})
        self.assertEqual(S.secret_keys()["serpapi"], {"key": "chave123", "amazon": False, "shopping": True, "ml": True}, "sem a chave no pedido, vale a guardada")
        S.write_json(S.SERPAPI_CACHE, {"leite": {}})
        self.asks("PUT", "/api/integracoes", {"serpapi": None})
        self.assertNotIn("serpapi", S.secret_keys())
        self.assertIsNone(S.read_json(S.SERPAPI_CACHE), "sem a chave, os preços guardados dele saem")

    def test_reclame_aqui(self):
        """A nota da loja da internet que o Comparar preço pede; o resto, no test_reclame_aqui.py."""
        S, route = self.S, "/api/reclame-aqui"
        self.assertEqual(self.asks("POST", route, raw=b""), (400, {"erro": "O pedido veio vazio."}))
        self.assertEqual(self.asks("POST", route, {"loja": " "}), (400, {"erro": "Mande a loja."}))
        self.assertEqual(self.asks("POST", route, {"loja": "Loja Lume"}),
                         (200, {"ok": False, "msg": "Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço."}))
        with mock.patch.object(S, "reclame_aqui", lambda name, link: {"empresa": {"nome": name, "link": link}, "em": "2026-12-21T10:00:00-03:00"}):
            self.assertEqual(self.asks("POST", route, {"loja": "Loja Lume", "link": "https://lojalume.com.br/x"}),
                             (200, {"empresa": {"nome": "Loja Lume", "link": "https://lojalume.com.br/x"}, "em": "2026-12-21T10:00:00-03:00", "ok": True}))

    def test_google_brave_e_instagram(self):
        S = self.S
        S.write_json(S.MAP_STORES, {"lojas": {}})
        st, d = self.asks("PUT", "/api/integracoes", {"google": {"key": " AIza 123 "}, "brave": {"key": "BSA1"}, "instagram": {"token": "EAAG 1"}})
        self.assertEqual(d["google"], {"tem_chave": True, "lojas_gratis": 1000, "limites": S.google_quota.for_screen()})
        self.assertEqual(S.secret_keys()["google"], {"key": "AIza123"})
        self.assertEqual(S.secret_keys()["instagram"], {"token": "EAAG1"})
        self.assertIsNone(S.read_json(S.MAP_STORES), "trocar a chave do Google lê o mapa de novo")
        _st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual((d["google"], d["brave"], d["instagram"]), ({"tem_chave": True, "lojas_gratis": 1000, "limites": self.S.google_quota.for_screen()}, {"tem_chave": True}, {"tem_chave": True, "usuario": None}))
        self.assertNotIn("AIza123", json.dumps(d))
        self.asks("PUT", "/api/integracoes", {"google": None, "brave": None, "instagram": None})
        self.assertEqual(S.secret_keys(), {})

    def test_mercado_livre(self):
        S = self.S
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "abc", "url_retorno": "https://x.com"}})[0], 400)
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "12", "url_retorno": "ftp://x"}})[0], 400)
        st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "123456", "secret": "segredo-ml", "url_retorno": "https://www.google.com"}})
        self.assertEqual((d["ml"]["app_id"], d["ml"]["tem_senha"], d["ml"]["conectado"]), ("123456", True, False))
        sec = S.secret_keys()
        sec["ml"].update(access_token="tok", refresh_token="r", expira=9e9)
        S.write_secrets(sec)
        _st, d = self.asks("PUT", "/api/integracoes", {"ml": {"app_id": "123456", "secret": "", "url_retorno": "https://www.google.com"}})
        self.assertTrue(d["ml"]["conectado"], "sem mudar nada, continua autorizado")
        self.assertNotIn("tok", json.dumps(self.asks("GET", "/api/integracoes")[1]["ml"]))
        self.asks("PUT", "/api/integracoes", {"ml": None})
        self.assertNotIn("ml", S.secret_keys())

    def test_conectar_mercado_livre(self):
        S = self.S
        st, d = self.asks("POST", "/api/integracoes/ml/conectar", {"codigo": "sem código"})
        self.assertEqual(st, 400)
        self.assertFalse(d["ok"])
        S.ml_connect = lambda t: (_ for _ in ()).throw(KeyError("x"))
        st, d = self.asks("POST", "/api/integracoes/ml/conectar", {"codigo": "code=TG-1"})
        self.assertEqual((st, d["msg"]), (400, "Não consegui conectar. Tente de novo."))
        S.ml_connect = lambda t: None
        S.testar_ml = lambda: {"ok": True, "msg": "Conectado."}
        self.assertEqual(self.asks("POST", "/api/integracoes/ml/conectar", {"codigo": "code=TG-1"}), (200, {"ok": True, "msg": "Conectado."}))
        self.assertEqual(self.asks("POST", "/api/integracoes/ml/conectar", raw=b""), (400, {"erro": "O pedido veio vazio."}))

    def test_testar_cada_servico(self):
        S = self.S
        for s, f in (("google", "testar_google"), ("instagram", "testar_instagram"), ("brave", "testar_brave"), ("ml", "testar_ml"), ("shopee", "testar_shopee"),
                     ("aliexpress", "testar_aliexpress")):
            setattr(S, f, (lambda n: lambda: {"ok": True, "msg": n})(s))
            self.assertEqual(self.asks("POST", "/api/integracoes/testar", {"servico": s})[1], {"ok": True, "msg": s})
        self.assertEqual(self.asks("POST", "/api/integracoes/testar", raw=b"{quebrado")[1]["msg"], "shopee", "sem serviço: a Shopee")
        self.assertEqual(self.asks("POST", "/api/integracoes/testar")[1]["msg"], "shopee")


class HomeAssistant(RouteList):
    def test_listas_e_ias(self):
        self.ha.item_list("todo.compras", "Compras")
        self.ha.task_ai("ai_task.claude", "Claude")
        self.assertEqual(self.asks("GET", "/api/todos")[1], {"listas": [{"id": "todo.compras", "nome": "Compras"}]})
        self.assertEqual(self.asks("GET", "/api/ias")[1]["tarefas"], [{"id": "ai_task.claude", "nome": "Claude", "anexos": True}])

    def test_ha_fora(self):
        self.S.HA_API = "http://127.0.0.1:9/api"
        self.assertEqual(self.asks("GET", "/api/todos"), (502, {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo."}))
        self.assertEqual(self.asks("GET", "/api/ias"), (502, {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo.", "tarefas": [], "agentes": []}))

    def test_sincronizar(self):
        self.ha.item_list("todo.compras", "Compras")
        self.ha.item("todo.compras", "Ovos")
        self.config(lista=[], sync={"ativo": True, "entidade": "todo.compras"})
        st, d = self.asks("POST", "/api/sincronizar-lista")
        self.assertEqual((d["sync"]["chegaram"], d["sync"]["erro"]), (1, None))
        self.S.HA_API = "http://127.0.0.1:9/api"
        st, d = self.asks("POST", "/api/sincronizar-lista")
        self.assertEqual((st, d["sync"]["erro"]), (200, "O Home Assistant não respondeu. Espere um pouco e tente de novo."))
        # a revisão: outro erro (uma resposta estranha do HA) também responde, em vez de fechar a conexão
        self.S.sync_list = lambda: (_ for _ in ()).throw(KeyError("uid"))
        st, d = self.asks("POST", "/api/sincronizar-lista")
        self.assertEqual((st, d["sync"]["erro"]), (200, "Não consegui sincronizar agora. O EconomIA tenta de novo em um minuto."))
        self.assertIn("Não consegui sincronizar agora. O EconomIA tenta de novo em um minuto. ('uid')", self.log)

    def test_testar_ia(self):
        self.ha.ai_answers("Testar a IA", {"busca": True, "fonte": "https://x.com/y"})
        self.assertEqual(self.asks("POST", "/api/testar-ia", {"uso": "busca"})[1], {"ok": True, "msg": "Pronta para buscar ofertas."})
        self.assertEqual(self.asks("POST", "/api/testar-ia", {"uso": "fotos"})[1], {"ok": False, "msg": "Nenhuma tarefa de IA no Home Assistant."})
        self.S.testar_ia = lambda usage: (_ for _ in ()).throw(self.S.SearchError("sem HA"))
        self.assertEqual(self.asks("POST", "/api/testar-ia", {"uso": "busca"})[1], {"ok": False, "msg": "sem HA"})

    def test_voz(self):
        S = self.S
        self.assertFalse(self.asks("GET", "/api/voz/status")[1]["pronta"], "sem fala para texto no HA")
        # Um motor instalado depois só aparece passado o minuto guardado; o Verificar de novo (?novo=1) lê na hora
        from fake_ha import state
        self.ha.states["stt.faster_whisper"] = state("stt.faster_whisper", "unknown", friendly_name="Faster Whisper")
        self.assertFalse(self.asks("GET", "/api/voz/status")[1]["pronta"], "ainda o que estava guardado")
        st = self.asks("GET", "/api/voz/status?novo=1")[1]
        self.assertEqual((st["pronta"], st["nome"], [o["id"] for o in st["opcoes"]]), (True, "Faster Whisper", ["stt.faster_whisper"]))
        self.assertEqual(self.size_only("POST", "/api/voz", 0), (413, {"erro": "Fale até 5 minutos de cada vez."}))
        self.assertEqual(self.size_only("POST", "/api/voz", S.voice_input.MAX_BYTES + 5000)[0], 413)
        self.assertEqual(self.size_only("POST", "/api/voz", "abc"), (400, {"erro": "Tamanho do pedido inválido."}), "a revisão: antes, a conexão fechava")
        S.spoken_text = lambda pcm: {"texto": f"{len(pcm)} bytes", "nome": "x"}
        self.assertEqual(self.asks("POST", "/api/voz", raw=b"\0" * 1000)[1], {"texto": "1000 bytes", "nome": "x"})
        S.spoken_text = lambda pcm: (_ for _ in ()).throw(S.SearchError("Não ouvi nada."))
        self.assertEqual(self.asks("POST", "/api/voz", raw=b"\0" * 10), (400, {"erro": "Não ouvi nada."}))


class Readings(RouteList):
    def test_ler_lista(self):
        self.ha.ai_answers("foto ou mensagem", {"itens": [{"produto": "Ovos"}]})
        self.assertEqual(self.asks("POST", "/api/ler-lista", {"texto": ""}), (400, {"erro": "Escolha uma foto ou cole o texto da mensagem."}))
        st, d = self.asks("POST", "/api/ler-lista", {"texto": "ovos"})
        self.assertEqual(st, 202)
        r = self.wait_reading(d["id"])
        self.assertEqual(self.asks("GET", "/api/ler-lista?id=" + d["id"])[1], r)
        self.assertEqual(r["itens"], [{"produto": "Ovos", "ja_na_lista": False}])
        self.assertEqual(self.asks("GET", "/api/ler-lista")[0], 404)
        self.assertEqual(self.size_only("POST", "/api/ler-lista", 64 * 1024 * 1024 + 1)[0], 413)

    def test_ler_encarte(self):
        self.ha.ai_answers(("Ler os encartes", "Solaris"), {"ofertas": [{"produto": "Café Pilão 500 g", "preco": 15.9}]})
        self.assertEqual(self.asks("POST", "/api/ler-encarte", {"imagens": [PNG]})[0], 400)
        _st, d = self.asks("POST", "/api/ler-encarte", {"imagens": [PNG], "loja": "Solaris", "categoria": "farmacias"})
        r = self.wait_reading(d["id"])
        self.assertEqual((r["status"], r["ofertas"]), ("pronto", 1))
        cat = next(c for c in self.S.read_json(self.S.OFFERS)["categorias"] if c["id"] == "farmacias")
        self.assertEqual(cat["redes"][0]["nome"], "Solaris")

    def test_ia_desligada(self):
        self.config(usar_ia=False)
        for c in ("/api/ler-lista", "/api/ler-encarte"):
            self.assertEqual(self.asks("POST", c, {"texto": "x", "imagens": [PNG], "loja": "X"}), (400, {"erro": self.S.AI_DISABLED}))


class Data(RouteList):
    def test_versoes(self):
        S = self.S
        st, d = self.asks("POST", "/api/versoes/guardar", {"motivo": "limpar"})
        self.assertTrue(d["nome"].endswith("-limpar.json"))
        _st, d = self.asks("POST", "/api/versoes/guardar", {"motivo": "inventado"})
        self.assertTrue(d["nome"].endswith("-auto.json"), "motivo desconhecido vira automática")
        self.assertEqual(len(self.asks("GET", "/api/versoes")[1]["versoes"]), 2)
        S.store_version = lambda *a, **k: (_ for _ in ()).throw(OSError("sem espaço"))
        self.assertEqual(self.asks("POST", "/api/versoes/guardar", {"motivo": "auto"}), (500, {"erro": "Não consegui guardar a cópia. Veja se há espaço livre no Home Assistant e tente de novo."}))

    def test_limpar_a_lista_nao_tira_as_de_antes_de_zerar(self):
        """Limpar a lista é de todos; importar, restaurar e zerar, de quem administra. As cópias de cada um contam à parte."""
        S = self.S
        os.makedirs(S.VERSIONS, exist_ok=True)
        for i, m in enumerate(("zerar", "restaurar", "importar", "limpar", "limpar", "limpar", "limpar", "auto", "auto", "auto", "auto")):
            S.write_json(os.path.join(S.VERSIONS, f"config-20260101-0000{i:02d}-{m}.json"), S.load_config())
        for _ in range(2):
            self.assertTrue(self.asks("POST", "/api/versoes/guardar", {"motivo": "limpar"})[1]["nome"].endswith("-limpar.json"))
        for m in ("zerar", "restaurar", "antiga"):  # os do servidor: a tela não os pede
            self.assertTrue(self.asks("POST", "/api/versoes/guardar", {"motivo": m})[1]["nome"].endswith("-auto.json"), m)
        ha = [f.rsplit("-", 1)[1][:-5] for f in os.listdir(S.VERSIONS)]
        self.assertEqual({m: ha.count(m) for m in ha}, {"zerar": 1, "restaurar": 1, "importar": 1, "limpar": 3, "auto": 3})

    def test_restaurar(self):
        name = self.asks("POST", "/api/versoes/guardar", {"motivo": "importar"})[1]["nome"]
        self.config(lista=[])
        _st, d = self.asks("POST", "/api/versoes/restaurar", {"nome": name})
        self.assertEqual([i["produto"] for i in d["config"]["lista"]], ["Leite integral", "Café Pilão 500 g"])
        self.assertEqual(self.asks("POST", "/api/versoes/restaurar", {"nome": "config-20200101-000000-x.json"}), (400, {"erro": "Versão não encontrada."}))

    def test_restaurar_sem_os_sensores_tira_os_de_agora_do_home_assistant(self):
        S, sensor = self.S, "sensor.economia_melhor_loja"
        os.makedirs(S.SHARE, exist_ok=True)
        zip_ = self.asks("POST", "/api/backup")[1]["backups"][0]["nome"]
        version = self.asks("POST", "/api/versoes/guardar", {"motivo": "importar"})[1]["nome"]
        for route, name in (("/api/backup/restaurar", zip_), ("/api/versoes/restaurar", version)):
            self.config(lista=[{"produto": "Leite integral"}], sensores=True)
            S.publishes_usage_sensor()
            self.assertIn(sensor, self.ha.states)
            self.assertEqual(self.asks("POST", route, {"nome": name})[0], 200)
            for _ in range(100):
                if sensor not in self.ha.states:
                    break
                S.time.sleep(0.05)
            self.assertNotIn(sensor, self.ha.states, "ficava parado no Home Assistant, com o valor daquela hora")

    def test_exportar(self):
        self.offers({"gerado_em": "2026-11-01T10:00:00", "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0)])],
                      "lista": [{"produto": "Leite integral", "precos": {"merc-mercado-sol": 4.89}}]})
        st, j = self.asks("GET", "/api/exportar/lista.json")
        self.assertEqual(j["lista"][0]["mais_barato"], {"loja": "Mercado Sol", "tipo": "Mercado", "preco": 4.89})
        # Com as listas desligadas (ou sem elas), o arquivo não leva lista nenhuma; o resto vai se existe
        self.assertFalse({"listas", "historico", "reposicao", "cupons_meus"} & set(j))
        self.assertIn('filename="economia-minha-lista-', self.hdr["Content-Disposition"])
        st, x = self.asks("GET", "/api/exportar/lista.xlsx")
        self.assertIn("Leite integral", zipfile.ZipFile(io.BytesIO(x)).read("xl/worksheets/sheet1.xml").decode())
        _st, o = self.asks("GET", "/api/exportar/ofertas.json")
        self.assertEqual(o["gerado_em"], "2026-11-01T10:00:00")


class CorruptData(RouteList):
    """O config.json cortado (a luz que caiu, o cartão com defeito) era lido como uma casa vazia, e a gravação seguinte punha o vazio por cima."""
    NO = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."

    def cuts(self, full_path=None):
        return spoils(self.S, full_path or self.S.CONFIG)

    def le(self, full_path):
        """O que está guardado: as linhas do banco ou os bytes do arquivo."""
        if self.S._doc(full_path):
            return kept(self.S, full_path)
        with open(full_path, "rb") as f:
            return f.read()

    def bad(self):
        return bad(self.S)

    def in_copy(self, full_path=None):
        """O documento em cada cópia do banco que estragou."""
        S, out = self.S, []
        for f in self.bad():
            with mock.patch.object(S.DATABASE, "file", os.path.join(S.DATA, f)):
                out.append(kept(S, full_path or S.CONFIG))
        return out

    def products(self, cfg):
        return [i["produto"] for i in cfg["lista"]]

    def test_volta_a_versao_mais_nova_que_abre(self):
        S = self.S
        good = S.store_version("importar", force=True)
        self.config(lista=[{"produto": "Arroz"}])
        with open(os.path.join(S.VERSIONS, "config-29991231-235959-auto.json"), "w", encoding="utf-8") as f:
            f.write('{"lista": [')  # a mais nova também não abre: passa para a seguinte
        rev = S.load_config()["rev"]
        clipped = self.cuts()
        _st, e = self.asks("GET", "/api/estado")
        self.assertEqual(self.products(e["config"]), ["Leite integral", "Café Pilão 500 g"])
        when = S.datetime.strptime(good[7:22], "%Y%m%d-%H%M%S").isoformat()
        self.assertEqual(e["dados"], {"voltou": when})
        self.assertGreater(e["config"]["rev"], rev, "a página aberta com a revisão de antes junta, não grava por cima")
        self.assertEqual(self.products(S.DATABASE.read("config")), ["Leite integral", "Café Pilão 500 g"], "gravado como os dados de agora")
        self.assertEqual(self.in_copy(), [clipped], "a cópia do estragado fica ao lado")
        self.assertRegex(self.bad()[0], r"^economia\.db\.ruim-\d{8}-\d{6}$")
        self.assertEqual([v["nome"] for v in self.asks("GET", "/api/versoes")[1]["versoes"]], [good], "a versão que não abre não aparece")
        # o aviso fica até alguém tocar em Entendi, também com o app de novo no ar (o voltou.json) e com a casa em uso
        self.assertEqual(self.asks("PUT", "/api/config", dict(e["config"], raio_km=3))[0], 200)
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {"voltou": when})
        self.assertEqual(self.asks("POST", "/api/dados/entendi"), (200, {"ok": True, "dados": {}}))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {})
        self.assertEqual(len(self.bad()), 1)

    def test_the_open_screen_learns_that_the_data_did_not_open(self):
        S = self.S
        good, before = S.store_version("importar", force=True), self.asks("GET", "/api/rev")[1]
        self.assertEqual(before["dados"], {})
        self.cuts()
        when = S.datetime.strptime(good[7:22], "%Y%m%d-%H%M%S").isoformat()
        after = [self.asks("GET", "/api/rev")[1] for _ in range(2)]
        self.assertEqual([a["dados"] for a in after], [{"voltou": when}] * 2)
        self.assertGreater(after[0]["rev"], before["rev"], "a tela pede a casa de novo")
        self.cuts()
        for v in os.listdir(S.VERSIONS):
            os.remove(os.path.join(S.VERSIONS, v))
        S.safe_files.delete(S.DATABASE.backup)
        for _ in range(2):
            r = self.asks("GET", "/api/rev")[1]
            self.assertEqual((r["rev"], r["dados"]), (0, {"nao_abriu": True}))

    def test_a_pagina_aberta_nao_grava_por_cima(self):
        S = self.S
        S.store_version("importar", force=True)
        opened = self.asks("GET", "/api/estado")[1]["config"]
        self.cuts()
        st, d = self.asks("PUT", "/api/config", opened)
        self.assertEqual((st, self.products(d["config"])), (409, ["Leite integral", "Café Pilão 500 g"]))
        self.assertEqual(self.asks("PUT", "/api/config", dict(opened, rev=d["config"]["rev"]))[0], 200)

    def test_sem_versao_boa_nada_e_gravado_por_cima(self):
        S = self.S
        self.config(lista=[{"produto": "Leite integral"}], correria=True, repor={"inventario": True})
        keys = {}
        S.publish_to_correria()  # uma vez só, antes de ler: o arquivo leva a hora em que foi gravado
        S.publish_integration()
        for file, tool_def in ((S.CORRERIA_FILE, "/api/integracao/ferramentas"), (S.INTEGRATION_FILE, "/api/integracao/compras?nome=leite")):
            keys[file] = self.le(file)
            hdr = {"Authorization": "Bearer " + json.loads(keys[file])["chave"]}
            self.assertEqual(self.asks("GET", tool_def, hdr=hdr)[0], 200)
        clipped = self.cuts()
        st, e = self.asks("GET", "/api/estado")
        self.assertEqual((e["config"], e["dados"]), (None, {"nao_abriu": True}))
        no = (503, {"erro": self.NO})
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": 0, "cep": CEP, "lista": [{"produto": "Café"}]}), no)
        self.assertEqual(self.asks("POST", "/api/cor", {"cor": "azul"}), no)
        self.assertEqual(self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": []}), no)
        self.assertEqual(self.asks("GET", "/api/exportar/lista.json"), no)
        self.assertEqual(self.asks("GET", "/api/exportar/lista.xlsx"), no)
        self.assertEqual(self.asks("GET", "/api/graficos?larg=300"), no, "nem os zeros de uma casa vazia nos Gráficos e no Relatório")
        self.assertEqual(self.asks("GET", "/api/relatorio.pdf?itens=1"), no)
        os.makedirs(S.SHARE, exist_ok=True)
        before = sorted(os.listdir(S.SHARE))
        self.assertEqual(self.asks("POST", "/api/backup"), (400, {"erro": self.NO}))
        self.assertEqual(sorted(os.listdir(S.SHARE)), before, "um backup vazio não toma o lugar dos bons")
        self.assertEqual(self.asks("POST", "/api/versoes/guardar", {"motivo": "importar"}), (200, {"nome": None}))
        self.assertEqual(S.list_versions(), [])
        # os outros apps recebem o erro, não uma casa vazia, e os arquivos da ligação ficam como estavam
        for file, tool_def in ((S.CORRERIA_FILE, "/api/integracao/ferramentas"), (S.INTEGRATION_FILE, "/api/integracao/compras?nome=leite")):
            S.publish_to_correria()
            S.publish_integration()
            self.assertEqual(self.le(file), keys[file])
            self.assertEqual(self.asks("GET", tool_def, hdr={"Authorization": "Bearer " + json.loads(keys[file])["chave"]}), no)
            self.assertEqual(self.asks("GET", tool_def, hdr={"Authorization": "Bearer outra"})[0], 401)
        self.assertEqual(self.le(S.CONFIG), clipped, "o arquivo continua como estava")
        self.assertEqual(self.in_copy(), [clipped], "uma cópia só, com muitas leituras")
        # o Importar é uma das três saídas
        st, d = self.asks("PUT", "/api/config", {"rev": 0, "importar": True, "cep": CEP, "lista": [{"produto": "Café"}]})
        self.assertEqual((st, self.products(d["config"])), (200, ["Café"]))
        self.assertNotIn("importar", S.DATABASE.read("config"))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {})

    def test_restaurar_um_backup_e_comecar_do_zero(self):
        S = self.S
        os.makedirs(S.SHARE, exist_ok=True)
        zip_ = self.asks("POST", "/api/backup")[1]["backups"][0]["nome"]
        S.write_json(S.EXPENSES, {"2026-12": [1]})
        self.cuts()
        st, d = self.asks("POST", "/api/backup/restaurar", {"nome": zip_})
        self.assertEqual((st, self.products(d["config"])), (200, ["Leite integral", "Café Pilão 500 g"]))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {})
        self.assertEqual(len(self.bad()), 1, "sem uma versão de antes, o que ia ser trocado ficou ao lado")
        self.cuts()
        st, d = self.asks("POST", "/api/zerar")
        self.assertEqual((st, d["config"]["lista"] if "lista" in d["config"] else []), (200, []))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {})
        self.assertEqual(len(self.bad()), 2, "cada banco ruim com a sua cópia")

    def test_o_cartao_que_nao_leu_nao_e_um_arquivo_estragado(self):
        S = self.S
        S.store_version("importar", force=True)
        before, opens = self.le(S.CONFIG), S._open_config

        def deny():
            raise PermissionError(13, "em uso")
        S._open_config = deny
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {"nao_abriu": True})
        self.assertEqual(self.asks("PUT", "/api/config", {"rev": 0, "lista": []})[0], 503)
        S._open_config = opens
        self.assertEqual((self.asks("GET", "/api/estado")[1]["dados"], self.le(S.CONFIG), self.bad()), ({}, before, []), "abriu depois: nada voltou")

    def test_outra_coisa_no_lugar_dos_dados(self):
        """Um JSON inteiro que não é a casa (uma lista) não serve como versão."""
        S = self.S
        good = S.store_version("importar", force=True)
        self.cuts()
        with mock.patch.object(S, "list_versions", lambda: [{"nome": "config-29991231-235959-auto.json", "quando": "x", "motivo": "automática"}, {"nome": good, "quando": "2026-12-22T22:10:00", "motivo": "automática"}]):
            with open(os.path.join(S.VERSIONS, "config-29991231-235959-auto.json"), "w", encoding="utf-8") as f:
                f.write('["outra coisa"]')
            self.assertEqual(self.products(S.raw_config()), ["Leite integral", "Café Pilão 500 g"])
        self.assertEqual(self.asks("GET", "/api/estado")[1]["dados"], {"voltou": "2026-12-22T22:10:00"})

    def test_o_disco_cheio_na_hora_de_voltar(self):
        """Sem lugar para a cópia do estragado, nada muda; sem lugar para gravar a versão, ela espera a próxima vez."""
        S = self.S
        S.store_version("importar", force=True)
        clipped = self.cuts()

        def full(*a, **k):
            raise OSError(28, "sem espaço")
        with mock.patch.object(S.shutil, "copy2", full):
            self.assertEqual((S.raw_config(), S.data_did_not_open(), self.bad()), ({}, True, []))
        S.DID_NOT_OPEN.clear()
        with mock.patch.object(S, "write_json", full):
            self.assertEqual((S.raw_config(), S.data_did_not_open()), ({}, True))
        self.assertEqual((self.le(S.CONFIG), len(self.bad())), (clipped, 1), "o estragado continua no lugar dele, com a cópia ao lado")
        S.DID_NOT_OPEN.clear()
        self.assertEqual(self.products(S.raw_config()), ["Leite integral", "Café Pilão 500 g"])

    def test_dois_pedidos_ao_mesmo_tempo(self):
        """O primeiro já voltou a versão (ou apagou o arquivo) quando o segundo consegue a trava."""
        S, opens = self.S, self.S._open_config
        for after, waits in ((opens, ["Leite integral", "Café Pilão 500 g"]), (mock.Mock(side_effect=FileNotFoundError()), None)):
            times = []

            def read_config():
                times.append(1)
                if len(times) == 1:
                    raise ValueError("cortado")
                return after()
            with mock.patch.object(S, "_open_config", read_config):
                v = S.raw_config()
            self.assertEqual((self.products(v) if v else None, bool(S.DID_NOT_OPEN), self.bad()), (waits, False, []))

    def test_o_arquivo_em_uso_por_um_instante(self):
        """O antivírus do Windows com o arquivo na mão: lê de novo, sem dizer que os dados não abriram."""
        S, times = self.S, []

        read = S.DATABASE.read

        def open_after(doc):
            times.append(doc)
            if len(times) < 3:
                raise PermissionError(13, "em uso")
            return read(doc)
        with mock.patch.object(S.DATABASE, "read", open_after):
            self.assertEqual(self.products(S.raw_config()), ["Leite integral", "Café Pilão 500 g"])
        self.assertEqual((len(times), S.data_did_not_open()), (3, False))

    def test_os_outros_arquivos_deixam_a_copia(self):
        S = self.S
        S.write_json(S.EXPENSES, {"2026-12": {"mercados": 120.5}})
        clipped = self.cuts(S.EXPENSES)
        self.assertEqual([S.read_json(S.EXPENSES, {}) for _ in range(3)], [{}, {}, {}])
        S.write_json(S.EXPENSES, {"2027-01": {}})
        self.assertEqual(self.in_copy(S.EXPENSES), [clipped])


class CityMap(RouteList):
    def test_atualizar_ocupado(self):
        S = self.S
        S.SEARCH["rodando"] = True
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/atualizar", {})[1], {"ok": False, "msg": "Espere a busca terminar."})
        S.SEARCH["rodando"], S.PROBE["rodando"] = False, True
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/atualizar", {})[1]["msg"], "Estou testando as lojas. Espere terminar.")

    def test_atualizar_com_corpo_ruim(self):
        S = self.S
        S.refresh_map_stores = lambda d: {"ok": True, "recebi": d}
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/atualizar", raw=b"{x")[1]["recebi"], {})
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/atualizar", raw=b"[1]")[1]["recebi"], {})
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/atualizar", {"raio_km": 1})[1]["recebi"], {"raio_km": 1})

    def test_testar_uma_loja(self):
        S = self.S
        done = threading.Event()
        S.probe_store = lambda cfg, c, r: (done.set(), S.PROBE.update(rodando=False))
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "x", "rede": "y"}), (400, {"ok": False, "msg": "Loja inválida."}))
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "mercados", "rede": ""})[0], 400)
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/testar-loja", raw=b"{x")[0], 400)
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "online", "rede": "mkt:shopee"}), (200, {"ok": True}))
        self.assertTrue(done.wait(5))
        S.PROBE["rodando"] = True
        self.assertEqual(self.asks("POST", "/api/lojas-mapa/testar-loja", {"categoria": "mercados", "rede": "merc-x"})[0], 409)

    def test_consultas(self):
        S = self.S
        S.write_json(S.MAP_STORES, {"fontes": ["OpenStreetMap"], "em": "2026-11-01", "lojas": {"mercados": [{"nome": "X"}]}, "sites": {"segredo": 1}})
        self.assertEqual(self.asks("GET", "/api/lojas-mapa")[1], {"fontes": ["OpenStreetMap"], "em": "2026-11-01", "lojas": {"mercados": [{"nome": "X"}]}})
        self.assertEqual(self.asks("GET", "/api/lojas-mapa/teste")[1], S.PROBE)
        self.assertEqual(self.asks("GET", "/api/folhetos")[1], {"lojas": []})
        self.assertEqual([x["id"] for x in self.asks("GET", "/api/lojas-diretas")[1]["lojas"]], ["giassi", "angeloni"])


class ReadBody(RouteList):
    """As rotas que respondem cedo (a busca ou o teste rodando, a IA desligada) e as que trocam o corpo grande por {} leem o pedido inteiro antes da
    resposta. Antes, o corpo ficava na conexão e, no Windows, ela caía (WinError 10053) antes de o cliente ler a resposta."""

    def counting_server(self):
        S, read_set = self.S, []

        class Account:  # o rfile que conta o que o servidor leu (o cabeçalho e o corpo)
            def __init__(self, f):
                self.f, self.n = f, 0

            def read(self, *a):
                d = self.f.read(*a)
                self.n += len(d)
                return d

            def readline(self, *a):
                d = self.f.readline(*a)
                self.n += len(d)
                return d

            def __getattr__(self, k):
                return getattr(self.f, k)

        class Panel(S.Panel):
            def setup(self):
                super().setup()
                self.rfile = Account(self.rfile)

            def finish(self):
                read_set.append(self.rfile.n)
                super().finish()

        srv = S.ThreadingHTTPServer(("127.0.0.1", 0), Panel)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_address[1], read_set

    def send(self, port, full_path, body, dimension=None):
        request = (f"POST {full_path} HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
                  f"Content-Length: {len(body) if dimension is None else dimension}\r\n\r\n").encode() + body
        with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
            s.sendall(request)
            resp = b""
            while block := s.recv(65536):
                resp += block
        hdr, _, d = resp.partition(b"\r\n\r\n")
        return len(request), int(hdr.split()[1]), json.loads(d)

    def test_o_corpo_e_lido_antes_da_resposta(self):
        S = self.S
        port, read_set = self.counting_server()
        body = json.dumps({"mercados_entrega": False, "raio_km": 3, "categoria": "mercados", "rede": "merc-x", "nome": "Mercado Sol"}).encode()
        cases = [("BUSCA", "/api/regiao/atualizar", body, 200, {"ok": False, "msg": "Espere a busca terminar."}),
                 ("BUSCA", "/api/lojas-mapa/atualizar", body, 200, {"ok": False, "msg": "Espere a busca terminar."}),
                 ("SONDA", "/api/lojas-mapa/testar-loja", body, 409, {"ok": False, "msg": "Já tem um teste rodando. Espere ele terminar."}),
                 ("IA", "/api/clube/beneficios", body, 409, None),
                 ("", "/api/regiao/atualizar", b'{"x": "' + b"a" * 3000 + b'"}', 200, {"ok": True, "msg": ""})]
        for busy, full_path, datum, st, awaited in cases:
            with self.subTest(caminho=full_path, ocupado=busy):
                S.SEARCH["rodando"], S.PROBE["rodando"] = busy == "BUSCA", busy == "SONDA"
                self.config(usar_ia=busy != "IA")
                before = len(read_set)
                sent, status, d = self.send(port, full_path, datum)
                self.assertEqual(status, st)
                if awaited is not None:
                    self.assertEqual(d, awaited)
                self.waits(lambda: len(read_set) > before, msg="o pedido não terminou")
                self.assertEqual(read_set[before], sent, "o servidor deixou o corpo na conexão")
        S.SEARCH["rodando"] = S.PROBE["rodando"] = False

    def test_o_403_le_o_corpo(self):
        """Fora do ingress, o corpo é lido antes do 403 (o test_so_pelo_ingress caía no Windows, WinError 10053)."""
        S = self.S
        port, read_set = self.counting_server()
        S.ALLOW_ALL, S.INGRESS_IPS = False, {"172.30.32.2"}
        sent, status, d = self.send(port, "/api/clube/beneficios", json.dumps({"cep": "1" * 500}).encode())
        self.assertEqual((status, d), (403, {"erro": "Acesso só pelo Home Assistant."}))
        self.waits(lambda: read_set, msg="o pedido não terminou")
        self.assertEqual(read_set[0], sent, "o servidor deixou o corpo na conexão")
        self.assertEqual(self.send(port, "/api/clube/beneficios", b"", dimension="x")[1], 403, "o tamanho estragado")

    def test_o_tamanho_que_nao_e_numero(self):
        """O Content-Length estragado não diz onde o corpo acaba: vale {} e a conexão fecha depois da resposta."""
        port, _ = self.counting_server()
        self.S.SEARCH["rodando"] = True
        try:
            self.assertEqual(self.send(port, "/api/regiao/atualizar", b"", dimension="x")[1:],
                             (200, {"ok": False, "msg": "Espere a busca terminar."}))
        finally:
            self.S.SEARCH["rodando"] = False
        S = self.S
        fake = type("F", (), {"headers": {"Content-Length": "5"}, "rfile": io.BytesIO(b"[1,2]"), "close_connection": False})()
        self.assertEqual(S.Panel._small_body(fake, 100), {}, "uma lista vira {}")
        fake.headers, fake.rfile = {"Content-Length": "3"}, io.BytesIO(b"{x}")
        self.assertEqual(S.Panel._small_body(fake, 100), {}, "o JSON estragado vira {}")
        self.assertEqual(fake.rfile.tell(), 3)


class Fetch(RouteList):
    def test_buscar(self):
        S = self.S
        started = threading.Event()
        S.fetch = lambda: (started.set(), S.SEARCH.update(rodando=False))
        self.assertEqual(self.asks("POST", "/api/buscar"), (202, {"ok": True, "fila": False}))
        self.assertTrue(started.wait(5))
        S.SEARCH["rodando"] = True
        # Com outra rodando, entra na fila (nunca recusa); de novo, não repete
        self.assertEqual(self.asks("POST", "/api/buscar"), (202, {"ok": True, "fila": True}))
        self.assertEqual(self.asks("POST", "/api/buscar"), (202, {"ok": True, "fila": True}))
        self.assertEqual(len(S.QUEUE), 1)
        S.SEARCH["rodando"] = False
        S.QUEUE.clear()
        self.config(cep="")
        self.assertEqual(self.asks("POST", "/api/buscar"), (400, {"erro": "Salve o CEP em Configurações › Casa antes de buscar."}))

    def test_buscar_itens(self):
        S = self.S
        requests = []
        S.search_items = lambda items: (requests.append(items), S.SEARCH.update(rodando=False))
        self.assertEqual(self.asks("POST", "/api/buscar-itens", {"itens": ["nada"]}), (400, {"erro": "Esse item não está na lista."}))
        self.assertEqual(self.asks("POST", "/api/buscar-itens", raw=b""), (400, {"erro": "O pedido veio vazio."}))
        self.config(lista=[{"produto": f"Item {i}"} for i in range(12)])
        self.assertEqual(self.asks("POST", "/api/buscar-itens", {"itens": [f"item {i}" for i in range(12)] + ["Item 0"]})[0], 202)
        self.waits(lambda: requests)
        self.assertEqual(requests[0], [f"Item {i}" for i in range(8)], "o nome da lista, sem repetir, até 8")
        self.assertEqual(self.asks("POST", "/api/buscar-itens", {"itens": "Item 0"}), (400, {"erro": "Esse item não está na lista."}))

    def test_comparar(self):
        S = self.S
        requests = []
        S.compare_offer = lambda oid: (requests.append(oid), S.SEARCH.update(rodando=False))
        disappeared = (400, {"erro": "Essa oferta não está mais nas ofertas. Toque em Buscar para atualizar."})
        self.assertEqual(self.asks("POST", "/api/comparar", {"id": "o-1"}), disappeared)
        self.assertEqual(self.asks("POST", "/api/comparar", {"id": 3}), disappeared)
        self.assertEqual(self.asks("POST", "/api/comparar", raw=b"[1]")[0], 400)
        self.assertEqual(self.asks("POST", "/api/comparar", raw=b""), (400, {"erro": "O pedido veio vazio."}))
        S.write_json(S.OFFERS, {"categorias": [{"id": "mercados", "redes": [{"id": "merc-a", "nome": "A"}], "ofertas": [
            {"id": "o-1", "rede": "merc-a", "produto": "Café 500 g", "preco_oferta": 20}, {"id": "o-2", "rede": "merc-a", "produto": "Sem preço"}]}]})
        self.assertEqual(self.asks("POST", "/api/comparar", {"id": "o-2"}), disappeared, "oferta sem preço não se compara")
        self.assertEqual(self.asks("POST", "/api/comparar", {"id": "o-1"}), (202, {"ok": True, "fila": False}))
        self.waits(lambda: requests)
        self.assertEqual(requests, ["o-1"])
        S.SEARCH["rodando"] = True
        self.assertEqual(self.asks("POST", "/api/comparar", {"id": "o-1"}), (202, {"ok": True, "fila": True}), "1.109.0: uma de cada vez, na fila")
        S.SEARCH["rodando"] = False
        S.QUEUE.clear()
        S.store_comparison("o-1", {"em": "2026-11-08T10:00:00-03:00", "produto": "Café", "preco": 20, "precos": []})
        self.assertEqual(self.asks("GET", "/api/estado")[1]["comparacoes"], {"o-1": {"em": "2026-11-08T10:00:00-03:00", "produto": "Café", "preco": 20, "precos": []}})
