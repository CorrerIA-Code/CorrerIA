"""O servidor de verdade (HTTP): estado com revisão, índices, exportar, backup, versões, importar, imagens,
leitura por IA simulada (com as páginas da câmera), conexão com o CronologIA, bens e páginas."""
import base64
import io
import json
import os
import re
import shutil
import time
import unittest
import zipfile
from pathlib import Path
from datetime import date, timedelta

from tests.base import ROOT, Server, bank_of, read_pdf

NOT_A_BACKUP = "Este arquivo não é um backup do GerencIA. Escolha o arquivo de um Exportar ou de um backup."  # O da família

JPG = b"\xff\xd8\xff\xe0" + b"\0" * 400 + b"\xff\xd9"
B64 = "data:image/jpeg;base64," + base64.b64encode(JPG).decode()


class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Server()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def state(self, **do_change):
        _, _, d = self.s.get("/api/state")
        if not do_change:
            return d
        d.update(do_change)
        st, _, new_item = self.s.put("/api/state", d)
        self.assertEqual(st, 200, new_item)
        return new_item

    # ---- a Memória da IA: uma lista só, da casa, na pasta share, fora do app
    def test_o_pedido_que_nao_e_um_objeto_e_recusado(self):
        """Uma lista, um número ou null no corpo do pedido era um erro 500 em toda rota que lê o corpo."""
        for full_path in ("/api/memoria-ia", "/api/senhas", "/api/fotos", "/api/ia/ler", "/api/extrato"):
            for body in ([], 5, "texto", None):
                st, _, r = self.s.ask_for("POST", full_path, body=json.dumps(body).encode())
                self.assertEqual((st, r), (400, {"erro": "O pedido precisa ser um objeto JSON."}), (full_path, body))
        self.assertEqual(self.s.ask_for("PUT", "/api/state", body=b"[]")[0], 400)

    def test_memoria_da_ia(self):
        file = os.path.join(os.path.dirname(self.s.dirs["share"]), "familia", "memoria_ia.json")
        self.assertEqual(self.s.get("/api/memoria-ia")[2], {"lista": [], "max": 1000})
        st, _, r = self.s.post("/api/memoria-ia", {"acao": "nova", "texto": "Padaria é sempre Alimentação"})
        self.assertEqual((st, [(x["texto"], x["app"]) for x in r["lista"]]), (200, [("Padaria é sempre Alimentação", "GerencIA")]))
        self.assertTrue(os.path.exists(file), "na pasta share, ao lado da pasta do app")
        st, _, error = self.s.post("/api/memoria-ia", {"acao": "nova", "texto": " a "})
        self.assertEqual((st, error), (400, {"erro": "Escreva o que é para lembrar."}))
        st, _, r = self.s.post("/api/memoria-ia", {"acao": "apagar", "id": r["lista"][0]["id"]})
        self.assertEqual((st, r["lista"]), (200, []))

    def test_previsao_do_mes(self):
        """A conta do cartão do Agora (calc.previsao_mes)."""
        st, _, r = self.s.get("/api/previsao")
        self.assertEqual(st, 200)
        self.assertEqual(sorted(r), ["ate_hoje", "dia", "dia_a_dia", "dias_mes", "fim", "inicio", "marcado", "media", "mes", "meses_base", "por_dia", "previsto"])

    # ---- páginas
    def test_paginas_e_arquivos(self):
        st, hdr, body = self.s.get("/")
        self.assertEqual(st, 200)
        self.assertIn(b"<html", body.lower())
        self.assertEqual(self.s.get("/app.js")[0], 200)
        self.assertIn("javascript", self.s.get("/app.js")[1]["Content-Type"])
        self.assertEqual(self.s.get("/nao-existe.css")[0], 404)
        self.assertEqual(self.s.get("/..%2fserver.py")[0], 404, "nada fora da pasta www")
        self.assertEqual(self.s.get("/../server.py")[0], 404)
        self.assertEqual(hdr.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(hdr.get("Referrer-Policy"), "same-origin")
        self.assertEqual(hdr.get("Cross-Origin-Resource-Policy"), "same-origin")
        self.assertIn("frame-ancestors 'self'", hdr.get("Content-Security-Policy", ""))
        self.assertIn("default-src 'self'; script-src 'self'", hdr.get("Content-Security-Policy", ""))  # security.py
        self.assertIn("geolocation=()", hdr.get("Permissions-Policy", ""))
        self.assertEqual(hdr.get("Cache-Control"), "no-cache")
        etag = hdr.get("ETag")
        self.assertTrue(etag)
        st304, hdr304, _ = self.s.get("/", header_map={"If-None-Match": etag})
        # o 304 leva a mesma CSP: o navegador troca a guardada pela do 304, e sem os hashes os scripts da página não rodavam
        self.assertEqual((st304, hdr304.get("Content-Security-Policy")), (304, hdr.get("Content-Security-Policy")))
        import gzip as _gzip
        stgz, hdrgz, raw = self.s.get("/", header_map={"Accept-Encoding": "gzip"})
        self.assertEqual((stgz, hdrgz.get("Content-Encoding"), hdrgz.get("Vary")), (200, "gzip", "Accept-Encoding"))
        self.assertIn(b"<html", _gzip.decompress(raw).lower())
        self.assertEqual(self.s.ask_for("HEAD", "/")[0], 200)

    # ---- estado
    def test_estado_com_revisao(self):
        d = self.state()
        self.assertEqual((d["schema"], d["usuario"]), (1, None))
        _, _, withname = self.s.get("/api/state", header_map={"X-Remote-User-Display-Name": "Ana"})
        self.assertEqual(withname["usuario"], "Ana", "o ingress diz quem está usando")
        _, _, accented = self.s.get("/api/state", header_map={"X-Remote-User-Display-Name": "José".encode().decode("latin-1")})
        self.assertEqual(accented["usuario"], "José", "o ingress manda em UTF-8: aparecia «Olá, JosÃ©»")
        stale = dict(d, rev=d["rev"] - 1, bancos=[{"id": "x"}])
        st, _, current = self.s.put("/api/state", stale)
        self.assertEqual((st, current["rev"]), (409, d["rev"]), "revisão velha: devolve a atual")
        new_item = self.state(bancos=[{"id": "b1", "nome": "Banco Azul"}, "lixo"], usuario="ignorado", schema=99)
        self.assertEqual((new_item["rev"], len(new_item["bancos"]), new_item["schema"]), (d["rev"] + 1, 1, 1), "só os campos do usuário; lixo sai")
        self.assertEqual(self.s.get("/api/rev")[2]["rev"], new_item["rev"])

    def test_o_numero_de_cada_gravacao(self):
        """A resposta que se perde na rede. A tela pergunta, pelo número (pedido), se a mudança dela ficou guardada; o mesmo pedido de novo (o
        navegador repete o que não teve resposta) não grava outra vez nem dá conflito."""
        d = self.state(pedido="g1", bancos=[{"id": "b1", "nome": "Banco Azul"}])
        self.assertEqual((d["pedidos"], self.state()["pedidos"]), (["g1"], ["g1"]))
        stale = dict(d, rev=d["rev"] - 1, bancos=[])
        st, _, r = self.s.put("/api/state", dict(stale, pedido="g1"))
        self.assertEqual((st, r["rev"], len(r["bancos"])), (200, d["rev"], 1), "já está guardado: volta o que há agora")
        st, _, r = self.s.put("/api/state", dict(stale, pedido="g2"))
        self.assertEqual((st, r["pedidos"]), (409, ["g1"]), "o conflito conta quais entraram, e o recusado não entra")
        for n in range(30):
            d = self.state(pedido=f"n{n}")
        self.assertEqual(d["pedidos"], [f"n{n}" for n in range(10, 30)], "os últimos 20")
        for garbage in (7, "", "x" * 41, ["g1"], None, True):
            self.assertEqual(self.state(pedido=garbage)["pedidos"], d["pedidos"], garbage)
        self.assertEqual(self.state(pedidos=["de fora"])["pedidos"], d["pedidos"], "a lista é do servidor")

    def test_cor_do_dia_ligada_por_padrao_e_desligada_quando_escolhida(self):
        d = self.state()
        self.assertIs(d["ajustes"]["cor_dia"], True, "ligada sem ninguém escolher")
        a = {k: v for k, v in d["ajustes"].items() if k != "cor_dia"}
        self.assertIs(self.state(ajustes=dict(a, cor="#8BD45F"))["ajustes"]["cor_dia"], True, "quem só tinha a cor salva fica com a do dia")
        new_item = self.state(ajustes=dict(a, cor="#8BD45F", cor_dia=False))
        self.assertEqual((new_item["ajustes"]["cor"], new_item["ajustes"]["cor_dia"]), ("#8BD45F", False), "escolher uma cor desliga e guarda")
        self.assertIs(self.state()["ajustes"]["cor_dia"], False, "e continua desligada")
        self.assertIs(self.state(ajustes=dict(a, cor_dia=True))["ajustes"]["cor_dia"], True)

    def test_indices_a_mao(self):
        st, _, r = self.s.put("/api/indices", {"cdi": 500})
        self.assertEqual((st, r["erro"]), (400, "Valor fora do esperado."))
        st, _, d = self.s.put("/api/indices", {"cdi": 12.5})
        self.assertEqual((st, d["indices"]["cdi"], d["indices"]["fonte"], d["indices"]["auto"]), (200, 12.5, "manual", False))
        _, _, d = self.s.put("/api/indices", {"auto": True})
        self.assertTrue(d["indices"]["auto"])
        self.assertEqual(self.s.put("/api/indices", {"cdi": "abc"})[0], 400)
        self.assertEqual(self.s.put("/api/outra", {})[0], 404)

    # ---- exportar, backup, versões e importar
    def test_exportar(self):
        self.state(investimentos=[{"id": "i1", "nome": "CDB Exemplo", "valor": 1000, "indexador": "parado", "tipo": "cdb"}],
                    lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Mercado", "valor": 50, "data": "2026-11-03", "pago": True}])
        st, hdr, body = self.s.get("/api/export/json")
        self.assertEqual(st, 200)
        self.assertRegex(hdr["Content-Disposition"], r'attachment; filename="gerencia-\d{4}-\d{2}-\d{2}-\d{4}\.json"')
        self.assertEqual(body["investimentos"][0]["nome"], "CDB Exemplo")
        self.assertIn("CDB Exemplo", self.s.get("/api/export/csv", uncooked=True)[2].decode("utf-8-sig"))
        st, hdr, body = self.s.get("/api/export/lancamentos", uncooked=True)
        self.assertIn("Mercado", body.decode("utf-8-sig"))
        self.assertRegex(hdr["Content-Disposition"], r"lancamentos-")
        z = zipfile.ZipFile(io.BytesIO(self.s.get("/api/export/zip")[2]))
        self.assertIn("gerencia.json", z.namelist())
        st, _, html = self.s.get("/relatorio")
        self.assertIn(b"CDB Exemplo", html)
        self.assertIn("attachment", self.s.get("/relatorio?baixar=1")[1]["Content-Disposition"])
        self.assertIn(b'data-theme="dark"', self.s.get("/relatorio?tema=escuro")[2], "o relatório no tema do app")
        # O endereço de antes, com o quem=, abre a casa toda
        st, _, html = self.s.get("/relatorio?quem=terceiros")
        self.assertEqual((st, b"CDB Exemplo" in html, b"De quem" in html), (200, True, False))

    def test_relatorio_em_pdf_para_baixar(self):
        """Baixar PDF: um arquivo de verdade (o app do Home Assistant no Android não imprime a página)."""
        before = self.state()  # o teste põe o investimento dele (os outros da classe rodam em qualquer ordem)
        self.state(investimentos=[{"id": "ip", "nome": "CDB Exemplo", "tipo": "cdb", "valor": 1000, "indexador": "parado"}])
        self.addCleanup(lambda: self.s.put("/api/state", dict(before, rev=self.state()["rev"])))
        st, hdr, body = self.s.get("/relatorio.pdf?quem=terceiros")  # o quem= de antes não filtra mais
        self.assertEqual(st, 200)
        self.assertEqual(hdr["Content-Type"], "application/pdf")
        self.assertRegex(hdr["Content-Disposition"], r'^attachment; filename="patrimonio-\d{4}-\d{2}-\d{2}\.pdf"$')
        self.assertTrue(body.startswith(b"%PDF-1.4") and body.endswith(b"%%EOF\n"))
        t = [t for p in read_pdf(body) for t in p]
        self.assertIn("Seu dinheiro", t)
        self.assertRegex(t[6], r"^\d+ investimentos? ", "sem dizer de quem")
        self.assertRegex(self.s.get("/relatorio.pdf")[1]["Content-Disposition"], r'filename="patrimonio-\d{4}-\d{2}-\d{2}\.pdf"$')

    def test_relatorio_sabe_quem_abriu(self):
        """A conta de um investimento de antes num banco com várias pessoas é a de quem abriu (o nome vem do ingress)."""
        _, _, d = self.s.get("/api/state")
        before = json.loads(json.dumps(d))
        d["bancos"] = [{"id": "bq", "nome": "Banco Quartzo", "contas": [{"id": "qa", "pessoa": "Ana"}, {"id": "qb", "pessoa": "Beto"}]}]
        d["investimentos"] = [{"id": "iq", "nome": "CDB Quartzo", "banco": "bq", "tipo": "cdb", "valor": 1000, "indexador": "parado"}]
        _, _, d = self.s.put("/api/state", d)
        self.addCleanup(lambda: self.s.put("/api/state", dict(before, rev=self.s.get("/api/state")[2]["rev"])))
        self.assertIn("Banco Quartzo · Beto".encode(), self.s.get("/relatorio", header_map={"X-Remote-User-Name": "Beto"})[2])
        self.assertIn("Banco Quartzo · Ana".encode(), self.s.get("/relatorio")[2], "fora do ingress: a primeira conta")
        pdf = self.s.get("/relatorio.pdf", header_map={"X-Remote-User-Display-Name": "Beto Souza"})[2]
        t = [x for p in read_pdf(pdf) for x in p]
        self.assertTrue({"Banco Quartzo", "Beto"} <= set(t), "no PDF, o banco e a pessoa embaixo dele")

    def test_relatorio_detalhado(self):
        self.assertEqual(self.s.get("/relatorio?detalhar=1")[0], 200)
        st, _, body = self.s.get("/relatorio.pdf?detalhar=1")
        self.assertEqual(st, 200)
        self.assertTrue(body.startswith(b"%PDF"))

    def test_relatorio_em_pdf_nao_poe_o_pedido_no_cabecalho(self):
        st, hdr, _ = self.s.get("/relatorio.pdf?quem=x%22%0D%0AX-Falso:%201")
        self.assertEqual(st, 200)
        self.assertNotIn("X-Falso", hdr)
        self.assertRegex(hdr["Content-Disposition"], r'filename="patrimonio-\d{4}-\d{2}-\d{2}\.pdf"$')

    def test_relatorio_de_oportunidades(self):
        """A página, a parte da tela e o PDF, pelas rotas."""
        st, hdr, h = self.s.get("/relatorio-oportunidades?mostrar=beneficios&tema=escuro")
        self.assertEqual((st, hdr["Content-Type"]), (200, "text/html; charset=utf-8"))
        self.assertIn(b'data-theme="dark"', h)
        self.assertIn("<h1>Relatório</h1>".encode(), h)  # Só Relatório
        self.assertIn(b"class=on aria-current=page>Benef", h)
        self.assertTrue(self.s.get("/relatorio-oportunidades?parte=1")[2].startswith(b"<style>:host"))
        self.assertEqual(self.s.get("/relatorio-oportunidades.html")[0], 200)
        st, hdr, body = self.s.get("/relatorio-oportunidades.pdf?mostrar=oportunidades")
        self.assertEqual((st, hdr["Content-Type"]), (200, "application/pdf"))
        self.assertRegex(hdr["Content-Disposition"], r'^attachment; filename="oportunidades-\d{4}-\d{2}-\d{2}-oportunidades\.pdf"$')
        self.assertTrue(body.startswith(b"%PDF-1.4"))
        st, hdr, _ = self.s.get("/relatorio-oportunidades.pdf?mostrar=x%22%0D%0AX-Falso:%201")
        self.assertNotIn("X-Falso", hdr)
        self.assertRegex(hdr["Content-Disposition"], r'filename="oportunidades-\d{4}-\d{2}-\d{2}\.pdf"$')

    def test_as_novidades_da_versao(self):
        """O que o CHANGELOG.md diz da que está rodando e das cinco de antes."""
        st, _, r = self.s.get("/api/novidades")
        self.assertEqual((st, list(r)), (200, ["versoes"]))
        vs = r["versoes"]
        self.assertEqual(len(vs), 6)
        with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
            self.assertEqual(vs[0]["versao"], re.search(r'^version: "?([\d.]+)', f.read(), re.M)[1], "a de cima é a que está rodando")
        self.assertTrue(all(v["itens"] and all(isinstance(i, str) and i for i in v["itens"]) for v in vs), "cada uma com os itens dela")

    def test_backup_na_pasta_share_e_restaurar(self):
        self.state(investimentos=[{"id": "i1", "nome": "Antes do backup", "valor": 1, "indexador": "parado"}])
        st, _, r = self.s.post("/api/backup")
        self.assertEqual((st, r["pasta"]), (200, "share/gerencia"))
        self.assertTrue(os.path.isfile(os.path.join(self.s.dirs["share"], r["arquivo"])))
        bk = self.s.get("/api/backups")[2]
        self.assertIs(bk["disponivel"], True)
        self.assertIn(r["arquivo"], [b["nome"] for b in bk["backups"]])
        self.state(investimentos=[])
        st, _, d = self.s.post("/api/backups/restaurar", {"nome": r["arquivo"]})
        self.assertEqual((st, d["investimentos"][0]["nome"]), (200, "Antes do backup"))
        self.assertEqual(self.s.post("/api/backups/restaurar", {"nome": "../../etc/passwd"})[0], 400)
        self.assertEqual(self.s.post("/api/backups/restaurar", {"nome": "gerencia-nao-existe.zip"})[2]["erro"], "Esse backup não existe mais.")

    def test_versoes(self):
        self.state(categorias=[{"id": "c1", "nome": "Versão 1", "tipo": "despesa"}])
        vs = self.s.get("/api/versoes")[2]
        self.assertTrue(vs, "a primeira gravação guarda uma versão")
        # Cada versão diz quantos lançamentos tem (os que valem: o fixo pulado num mês não conta)
        self.state(lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Mercado", "valor": 45.9, "data": "2026-11-04"},
                                 {"id": "l2", "tipo": "despesa", "descricao": "Aluguel", "valor": 900, "data": "2026-11-05", "pulado": True}])
        self.state(lancamentos=[], zerar=True)
        self.assertEqual([v["lancamentos"] for v in self.s.get("/api/versoes")[2] if v["motivo"] == "antes-de-apagar"], [1])
        st, _, d = self.s.post("/api/versoes/restaurar", {"nome": vs[0]["nome"]})
        self.assertEqual(st, 200)
        self.assertGreater(d["rev"], 0)
        self.assertEqual(self.s.post("/api/versoes/restaurar", {"nome": "x.json"})[2]["erro"], "Versão inválida.")
        self.assertEqual(self.s.post("/api/versoes/restaurar", {"nome": "gerencia-20000101-000000-x.json"})[2]["erro"], "Essa versão não existe mais.")

    def test_comecar_do_zero_guarda_a_copia_na_hora(self):
        """O Apagar tudo (zerar) guarda a versão de antes mesmo com outra de menos de 10 minutos."""
        self.state(categorias=[{"id": "c1", "nome": "Antes", "tipo": "despesa"}])
        self.state(lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Mercado", "valor": 45.9, "data": "2026-11-04", "categoria": "c1"}])
        n = len(self.s.get("/api/versoes")[2])
        self.state(lancamentos=[{"id": "l2", "tipo": "despesa", "descricao": "Padaria", "valor": 9.5, "data": "2026-11-04", "categoria": "c1"}])
        self.assertEqual(len(self.s.get("/api/versoes")[2]), n, "uma gravação comum logo depois de outra não guarda versão")
        d = self.state(lancamentos=[], zerar=True)
        self.assertEqual(d["lancamentos"], [])
        vs = [v for v in self.s.get("/api/versoes")[2] if v["motivo"] == "antes-de-apagar"]
        self.assertEqual(len(vs), 1, "a cópia de antes de apagar")
        st, _, back = self.s.post("/api/versoes/restaurar", {"nome": vs[0]["nome"]})
        self.assertEqual((st, [x["descricao"] for x in back["lancamentos"]]), (200, ["Padaria"]), "a cópia tem o que existia na hora de apagar")
        self.assertNotIn("zerar", back)

    def test_comecar_do_zero_grava_por_cima_do_arquivo_que_nao_abre(self):
        """A revisão completa de 9/12: com os dados que não abrem, as gravações comuns continuam recusadas, mas o
        Começar do zero grava a casa vazia (o ruim fica na cópia ao lado, gerencia.db.ruim-<quando>)."""
        self.state(categorias=[{"id": "c1", "nome": "Antes", "tipo": "despesa"}])
        folder = self.s.dirs["data"]
        file = os.path.join(folder, "gerencia.db")
        shutil.rmtree(os.path.join(folder, "versoes"))  # Com uma versão que abre, o app voltaria a ela sozinho
        with open(file, "w", encoding="utf-8") as f:
            f.write('{"lancamentos": [')
        d = self.s.get("/api/state")[2]
        st, _, _r = self.s.put("/api/state", {**d, "categorias": []})
        self.assertEqual(st, 400, "uma gravação comum continua recusada")
        st, _, d2 = self.s.put("/api/state", {**d, "lancamentos": [], "zerar": True})
        self.assertEqual(st, 200, d2)
        self.assertIsInstance(bank_of(folder).read("dados"), dict, "o banco abre de novo")
        bad = [n for n in os.listdir(folder) if n.startswith("gerencia.db.ruim-")]
        self.assertTrue(bad, "a cópia do que não abria fica ao lado")
        with open(os.path.join(folder, bad[-1]), encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"lancamentos": [')
        self.assertEqual(self.state(categorias=[{"id": "c2", "nome": "Depois", "tipo": "despesa"}])["categorias"][0]["nome"], "Depois")

    def test_importar(self):
        data = {"investimentos": [{"id": "imp", "nome": "Importado", "valor": 10, "indexador": "parado"}]}
        st, _, d = self.s.ask_for("POST", "/api/importar", json.dumps(data).encode(), {"X-Nome-Arquivo": "dados.json"})
        self.assertEqual((st, d["investimentos"][0]["nome"]), (200, "Importado"))
        raw = json.dumps(data).encode()
        up = self.s.ask_for("POST", "/api/importar/comecar", json.dumps({"tamanho": len(raw)}).encode())[2]
        for src in range(0, len(raw), 100):  # o arquivo grande, em partes
            st, _, r = self.s.ask_for("POST", f"/api/importar/parte?id={up['id']}&de={src}", raw[src:src + 100])
        self.assertEqual((st, r), (200, {"recebido": len(raw)}))
        st, _, r = self.s.ask_for("POST", "/api/importar/fim", json.dumps({"id": up["id"], "tamanho": len(raw), "nome": "dados.json"}).encode())
        self.assertEqual((st, len(r["investimentos"])), (200, len(d["investimentos"])), "o mesmo que de uma vez só")
        self.assertEqual(self.s.ask_for("POST", "/api/importar/parte?id=xx&de=0", b"x")[0], 400)
        st, _, r = self.s.ask_for("POST", "/api/importar", b'{"outra": 1}', {"X-Nome-Arquivo": "x.json"})
        self.assertEqual((st, r["erro"]), (400, NOT_A_BACKUP))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("leia.txt", "nada")
        st, _, r = self.s.ask_for("POST", "/api/importar", buf.getvalue(), {"X-Nome-Arquivo": "x.zip"})
        self.assertEqual((st, r["erro"]), (400, NOT_A_BACKUP))
        self.assertEqual(self.s.ask_for("POST", "/api/importar", b"PK\x03\x04lixo", {"X-Nome-Arquivo": "x.zip"})[:3:2],
                         (400, {"erro": "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."}))

    def test_importar_os_erros_da_familia(self):
        """Cada erro do Importar diz o que houve e o que fazer, com o
        mesmo texto dos outros apps."""
        damaged = "O arquivo está danificado. Exporte de novo e tente outra vez."
        imp = lambda body, name="x.zip": self.s.ask_for("POST", "/api/importar", body, {"X-Nome-Arquivo": name})[:3:2]
        self.assertEqual(imp(b"nada de JSON", "x.json"), (400, {"erro": NOT_A_BACKUP}))
        self.assertEqual(imp(b"\xff\xfe\x00", "x.json"), (400, {"erro": NOT_A_BACKUP}))
        # o JSON de dentro estragado: danificado
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("gerencia.json", "{nothingVal")
        self.assertEqual(imp(buf.getvalue()), (400, {"erro": damaged}))
        # o CRC que não bate (um byte trocado no meio do arquivo guardado sem compressão): danificado
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            z.writestr("gerencia.json", json.dumps({"investimentos": []}))
        b = bytearray(buf.getvalue())
        i = b.index(b"investimentos")
        b[i] = ord("X")
        self.assertEqual(imp(bytes(b)), (400, {"erro": damaged}))
        # o maior que o máximo, a senha e a compressão que o app não lê: no test_sturdy_http (o servidor no mesmo processo)

    # ---- imagens
    def test_imagens(self):
        st, _, r = self.s.post("/api/fotos", {"jpg": B64})
        self.assertEqual(st, 200)
        self.assertRegex(r["arquivo"], r"^\d{8}-\d{6}-[0-9a-f]{6}\.jpg$")
        st, hdr, body = self.s.get("/fotos/" + r["arquivo"])
        self.assertEqual((st, hdr["Content-Type"], body), (200, "image/jpeg", JPG))
        self.assertEqual(self.s.get("/fotos/../gerencia.json")[0], 404)
        self.assertEqual(self.s.get("/fotos/20260101-000000-abcdef.jpg")[0], 404)
        self.assertEqual(self.s.post("/api/fotos", {"jpg": "não é base64!"})[2]["erro"], "Imagem inválida.")
        self.assertEqual(self.s.post("/api/fotos", {"jpg": base64.b64encode(b"PNG" * 100).decode()})[2]["erro"], "Envie a imagem em JPG.")

    # ---- leitura por IA (simulada)
    def test_ler_com_ia(self):
        st, _, r = self.s.post("/api/ia/ler", {"modo": "auto", "dica": "caixa", "texto": "gastei 64,90 no ifood"})
        self.assertEqual(st, 200)
        self.assertTrue(r["lancamentos"])
        self.assertEqual(r["entidade"], "ai_task.simulada")
        st, _, r = self.s.post("/api/ia/ler", {"modo": "auto", "dica": "invest", "texto": "cdb a 110% do cdi", "so_invest": True})
        self.assertEqual(r["lancamentos"], [], "do Novo investimento: só investimentos")
        self.assertEqual(self.s.post("/api/ia/ler", {"modo": "auto"})[2]["erro"], "Envie uma imagem, um PDF ou cole um texto.")
        self.assertEqual(self.s.post("/api/ia/ler", {"modo": "auto", "anexo": {"b64": "!!!"}})[2]["erro"], "Arquivo inválido.")
        self.assertEqual(self.s.post("/api/ia/ler", {"modo": "auto", "anexo": {"b64": base64.b64encode(b"GIF89a").decode()}})[2]["erro"], "Envie uma imagem (JPG, PNG ou WebP) ou um PDF.")

    def test_trazer_o_extrato(self):
        """O arquivo do banco, sem IA e com ela desligada. O banco vem do arquivo, do código dele ou do nome do arquivo."""
        def send(text, name="extrato.csv", before=""):
            return self.s.post("/api/extrato", {"b64": before + base64.b64encode(text.encode()).decode(), "nome": name})
        d = self.state()
        self.state(bancos=[{"id": "b1", "nome": "Banco Azul", "cor": "#1e6bb8", "contas": [{"id": "k1", "pessoa": "Ana"}]}, {"id": "b2", "nome": "Banco Lua", "cor": "#0a7f5a", "contas": []}],
                    ajustes=dict(d["ajustes"], ia=False))
        try:
            csv = "Data;Descrição;Valor\n02/11/2026;PADARIA MODELO;-12,50\n03/11/2026;PIX RECEBIDO BETO;80,00\n"
            st, _, r = send(csv, "banco_azul_novembro.csv", "data:text/csv;base64,")
            self.assertEqual((st, r["investimentos"]), (200, []))
            self.assertEqual([(x["data"], x["descricao"], x["valor"], x["tipo"], x["banco"], x["cartao"]) for x in r["lancamentos"]],
                             [("2026-11-02", "PADARIA MODELO", 12.5, "despesa", "Banco Azul", False), ("2026-11-03", "PIX RECEBIDO BETO", 80, "receita", "Banco Azul", False)])
            self.assertEqual([x["banco"] for x in send(csv)[2]["lancamentos"]], ["", ""], "nem o arquivo nem o nome dizem o banco")
            ofx = "OFXHEADER:100\n\n<OFX><SIGNONMSGSRSV1><SONRS><FI><ORG>BANCO LUA</FI></SONRS></SIGNONMSGSRSV1><BANKMSGSRSV1><STMTRS><BANKTRANLIST><STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261102<TRNAMT>-9.90<FITID>A1<MEMO>CAFE</STMTTRN></BANKTRANLIST></STMTRS></BANKMSGSRSV1></OFX>"
            self.assertEqual([(x["banco"].lower(), x["id_banco"]) for x in send(ofx, "e.ofx")[2]["lancamentos"]], [("banco lua", "A1")])
            self.assertEqual(send("%PDF-1.4")[0::2], (400, {"erro": "Esse arquivo é um PDF. No site do banco, escolha OFX ou CSV."}))
            for b64 in ("!!!", 5, ["a"]):
                self.assertEqual(self.s.post("/api/extrato", {"b64": b64})[0::2], (400, {"erro": "Arquivo inválido."}), b64)
            st, _, r = self.s.post("/api/extrato", {"b64": None})
            self.assertEqual((st, list(r)), (400, ["erro"]), "sem arquivo")
        finally:
            self.state(bancos=d["bancos"], ajustes=d["ajustes"])

    def test_digitalizar_varias_paginas(self):
        before = self.s.get("/api/ia/uso")[2]["today"]["images"]
        st, _, r = self.s.post("/api/ia/ler", {"modo": "auto", "dica": "caixa", "texto": "", "anexos": [{"b64": B64}, {"b64": B64}, {"b64": B64}]})
        self.assertEqual(st, 200, r)
        self.assertEqual(self.s.get("/api/ia/uso")[2]["today"]["images"], before + 3, "o uso conta as 3 imagens")
        pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 exemplo").decode()
        self.assertEqual(self.s.post("/api/ia/ler", {"modo": "auto", "anexos": [{"b64": B64}, {"b64": pdf}]})[2]["erro"], "Envie um PDF por vez.")
        st, _, r = self.s.post("/api/ia/ler", {"modo": "auto", "anexos": [{"b64": B64}] * 9})
        self.assertEqual(st, 200, "mais de 6: lê as 6 primeiras")

    def test_status_da_ia_e_da_fala(self):
        st, _, r = self.s.get("/api/ia/status")
        self.assertEqual(st, 200)
        self.assertIn("pronta", r)
        st, _, v = self.s.get("/api/voz/status")
        self.assertEqual((st, v["pronta"]), (200, True))
        self.assertTrue(self.s.get("/api/voz/status?novo=1")[2]["pronta"], "o Verificar de novo")
        st, _, t = self.s.ask_for("POST", "/api/voz", b"\0\1" * 8000, {"Content-Type": "application/octet-stream"})
        self.assertEqual(st, 200, t)
        self.assertIn("mercado", t["texto"])
        st, _, t = self.s.ask_for("POST", "/api/voz", b"\0" * 10, {"Content-Type": "application/octet-stream"})
        self.assertEqual(st, 400)
        self.assertIn("Não ouvi nada", t["erro"])

    def test_ia_desligada(self):
        d = self.state()
        self.state(ajustes=dict(d["ajustes"], ia=False))
        try:
            v = self.s.get("/api/voz/status")[2]
            self.assertEqual((v["pronta"], v["motivo"]), (False, "A IA está desligada em Mais › Configurações › Integrações."))
        finally:
            d = self.state()
            self.state(ajustes=dict(d["ajustes"], ia=True))

    # ---- bens e dicas
    def test_bens_sem_inventaria(self):
        st, _, b = self.s.get("/api/bens")
        self.assertEqual((st, b["ok"]), (200, False))
        self.assertIn("InventarIA não foi encontrado", b["motivo"])
        d = self.state()
        self.state(ajustes=dict(d["ajustes"], bens=False))
        self.assertEqual(self.s.get("/api/bens")[2], {"ok": False, "desligado": True})
        d = self.state()
        self.state(ajustes=dict(d["ajustes"], bens=True))

    def test_dicas(self):
        st, _, r = self.s.get("/api/dicas")
        self.assertEqual(st, 200)
        self.assertIsInstance(r, dict)
        st, _, r = self.s.post("/api/dicas/conferir")
        self.assertEqual(st, 200)
        self.assertIn("assinaturas", r)

    def test_atualizar_indices_e_bens(self):
        st, _, d = self.s.post("/api/indices/atualizar")
        self.assertEqual((st, d["indices"]["erro"]), (200, "Sem resposta do Banco Central"), "o Banco Central do teste não responde")
        st, _, b = self.s.post("/api/bens/atualizar")
        self.assertEqual((st, b["ok"]), (200, False))

    def test_falar(self):
        st, _, r = self.s.post("/api/voz", b"\0\1" * 8000, header_map={"Content-Type": "audio/wav"})
        self.assertEqual(st, 200)
        self.assertTrue(r["texto"])
        st, _, r = self.s.post("/api/voz", b"\0" * 10, header_map={"Content-Type": "audio/wav"})
        self.assertEqual(st, 400)
        self.assertTrue(r["erro"])

    def test_backup_com_imagens_ida_e_volta(self):
        _, _, f = self.s.post("/api/fotos", {"jpg": B64})
        self.state(investimentos=[{"id": "ft", "nome": "Com imagem", "valor": 5, "indexador": "parado", "fotos": [f["arquivo"]]}])
        _, _, z = self.s.get("/api/export/zip")
        os.remove(os.path.join(self.s.dirs["data"], "fotos", f["arquivo"]))
        self.assertEqual(self.s.get("/fotos/" + f["arquivo"])[0], 404)
        st, _, d = self.s.ask_for("POST", "/api/importar", z, {"X-Nome-Arquivo": "backup.zip"})
        self.assertEqual((st, d["investimentos"][0]["fotos"]), (200, [f["arquivo"]]))
        self.assertEqual(self.s.get("/fotos/" + f["arquivo"], uncooked=True)[2], JPG, "a imagem volta do backup")

    # ---- rotas que não existem
    def test_nao_encontrado(self):
        self.assertEqual(self.s.post("/api/nada")[0], 404)


class TestCronologiaConnection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Server()
        with open(os.path.join(cls.s.dirs["share"], "integracao.json"), encoding="utf-8") as f:
            cls.file = json.load(f)
        cls.key = cls.file["chave"]
        cls.auth = {"Authorization": f"Bearer {cls.key}", "X-App": "CronologIA"}

    def test_o_arquivo_comeca_como_o_dos_outros_apps(self):
        self.assertEqual({k: self.file[k] for k in ("app", "nome")}, {"app": "gerencia", "nome": "GerencIA"})
        self.assertRegex(self.file["versao"], r"^\d+\.\d+\.\d+$")

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def test_o_caminho_do_atalho_no_celular(self):
        # fora do Home Assistant (o nome desta máquina), o /api/state não tem caminho
        self.assertIsNone(self.s.get("/api/state")[2].get("atalho"))

    def test_publica_o_endereco_e_a_chave(self):
        with open(os.path.join(self.s.dirs["share"], "integracao.json"), encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual((p["app"], p["url"]), ("gerencia", self.s.url))
        self.assertGreaterEqual(len(p["chave"]), 32)

    def test_a_depreciacao_dos_bens_para_o_inventaria(self):
        # A perda por ano de cada categoria (a padrão e a mudada em Mais › Invest) vai no arquivo; sem Bens, sai
        read = lambda: json.loads(Path(os.path.join(self.s.dirs["share"], "integracao.json")).read_text(encoding="utf-8"))
        self.assertEqual((read()["depreciacao"]["eletronicos"], read()["depreciacao"]["imoveis"]), (20, 0))
        _, _, d = self.s.get("/api/state")
        d["ajustes"]["bens_taxas"] = {"eletronicos": 30, "imoveis": -3}
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        try:
            self.assertEqual((read()["depreciacao"]["eletronicos"], read()["depreciacao"]["imoveis"], read()["chave"]), (30, -3, self.key), "a taxa mudada, a mesma chave")
            _, _, d = self.s.get("/api/state")
            d["ajustes"]["bens"] = False
            self.s.put("/api/state", d)
            self.assertNotIn("depreciacao", read(), "sem Bens da casa, nada")
            self.assertEqual(read()["recebimentos"], "/api/integracao/nova", "1.102.0: onde o InventarIA lança o que recebeu numa venda")
        finally:
            _, _, d = self.s.get("/api/state")
            d["ajustes"].update(bens=True, bens_taxas={})
            self.s.put("/api/state", d)
        self.assertEqual(read()["depreciacao"]["eletronicos"], 20)

    def test_sem_chave_nao_entra(self):
        for hdr in ({}, {"Authorization": "Bearer errada"}):
            st, _, r = self.s.get("/api/integracao/contas", header_map=hdr)
            self.assertEqual(st, 401)
            self.assertIn("Chave inválida", r["erro"])

    def test_assinaturas_so_os_nomes(self):
        """O OdisseIA pergunta quais assinaturas a casa paga: só os nomes, nunca valor, data, cartão ou quem paga."""
        with open(os.path.join(self.s.dirs["share"], "integracao.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["assinaturas"], "/api/integracao/assinaturas", "o arquivo diz que a rota existe")
        for hdr in ({}, {"Authorization": "Bearer errada"}):
            self.assertEqual(self.s.get("/api/integracao/assinaturas", header_map=hdr)[0], 401)
        _, _, before = self.s.get("/api/state")
        d = json.loads(json.dumps(before))
        d["recorrencias"] += [
            {"id": "as1", "tipo": "despesa", "descricao": "Netflix Premium", "valor": 59.9, "dia": 12, "inicio": "2026-01", "conta": "cartao-azul", "pessoa": "Beto"},
            {"id": "as2", "tipo": "despesa", "descricao": "Clube do Livro", "valor": 71.35, "dia": 21, "inicio": "2026-01", "categoria": "c-assinaturas"},
            {"id": "as3", "tipo": "despesa", "descricao": "Disney+", "valor": 33.4, "dia": 9, "inicio": "2024-01", "fim": "2024-12"}]
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        try:
            st, _, r = self.s.get("/api/integracao/assinaturas", header_map=self.auth)
            self.assertEqual((st, sorted(r)), (200, ["assinaturas", "versao"]))
            self.assertIn("Netflix Premium", r["assinaturas"])
            self.assertIn("Clube do Livro", r["assinaturas"])
            self.assertNotIn("Disney+", r["assinaturas"], "a cancelada sai")
            self.assertTrue(all(isinstance(x, str) for x in r["assinaturas"]), "uma lista de nomes, e mais nada")
            for never in ("59", "71", "35", "cartao", "Beto", "2026", "valor", "dia"):
                self.assertNotIn(never, json.dumps(r["assinaturas"], ensure_ascii=False), never)
        finally:
            _, _, d = self.s.get("/api/state")
            d["recorrencias"] = before["recorrencias"]
            self.assertEqual(self.s.put("/api/state", d)[0], 200)

    def test_limites_do_mes(self):
        """O EconomIA pergunta quanto sobra do Limite por mês: só as categorias com limite, sem lançamento."""
        with open(os.path.join(self.s.dirs["share"], "integracao.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["limites"], "/api/integracao/limites", "o arquivo diz que a rota existe")
        for hdr in ({}, {"Authorization": "Bearer errada"}):
            self.assertEqual(self.s.get("/api/integracao/limites", header_map=hdr)[0], 401)
        _, _, before = self.s.get("/api/state")
        d = json.loads(json.dumps(before))
        d["categorias"].append({"id": "c-feira", "nome": "Feira", "tipo": "despesa", "limite": 800})
        d["lancamentos"].append({"id": "lim1", "tipo": "despesa", "descricao": "Compra da Ana", "valor": 420.5, "categoria": "c-feira",
                                 "data": date.today().isoformat(), "pago": True})
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        try:
            st, _, r = self.s.get("/api/integracao/limites", header_map=self.auth)
            self.assertEqual((st, sorted(r)), (200, ["ate", "limites", "versao"]))
            self.assertIn({"nome": "Feira", "gasto": 420.5, "limite": 800}, r["limites"])
            self.assertNotIn("Ana", json.dumps(r, ensure_ascii=False))
            nxt = date.today().replace(day=28) + timedelta(days=4)
            self.assertEqual(r["ate"], (nxt.replace(day=1) - timedelta(days=1)).isoformat(), "o mês do caixa vai até o último dia")
        finally:
            _, _, d = self.s.get("/api/state")
            d["categorias"], d["lancamentos"] = before["categorias"], before["lancamentos"]
            self.assertEqual(self.s.put("/api/state", d)[0], 200)

    def test_contas_pagar_desfazer_e_nova(self):
        st, _, r = self.s.post("/api/integracao/nova", {"descricao": "Conta de luz", "valor": 180.5, "vencimento": "2026-11-20"}, header_map=self.auth)
        self.assertEqual(st, 200, r)
        cid = r["id"]
        st, _, item_list = self.s.get("/api/integracao/contas?de=2026-11-01&ate=2026-11-30", header_map=self.auth)
        self.assertEqual(st, 200)
        self.assertIn(cid, [c["id"] for c in item_list["contas"]])
        self.assertTrue(item_list["versao"])
        st, _, r = self.s.post("/api/integracao/pagar", {"id": cid, "valor": "190"}, header_map=self.auth)
        self.assertEqual(st, 200)
        _, _, d = self.s.get("/api/state")
        light_power = next(l for l in d["lancamentos"] if l["id"] == cid)
        self.assertEqual((light_power["pago"], light_power["valor"]), (True, 190.0))
        self.s.post("/api/integracao/desfazer", {"id": cid}, header_map=self.auth)
        _, _, d = self.s.get("/api/state")
        self.assertFalse(next(l for l in d["lancamentos"] if l["id"] == cid)["pago"])
        self.assertEqual(self.s.get("/api/rev")[2]["integracao_ultimo"]["app"], "CronologIA", "o app mostra quem usou por último")

    def test_pagar_em_outro_dia(self):
        """A data do pagar, opcional: o dia em que a conta foi paga, de hoje para trás; o integracao.json diz que sabe."""
        with open(os.path.join(self.s.dirs["share"], "integracao.json"), encoding="utf-8") as f:
            said = json.load(f)
        self.assertEqual((said["paga_com_data"], said["paga_sem_prazo"]), (True, True))
        today = date.today()
        day = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
        cid = self.s.post("/api/integracao/nova", {"descricao": "Internet", "valor": 99.9, "vencimento": day(5)}, header_map=self.auth)[2]["id"]
        account = lambda: next(l for l in self.s.get("/api/state")[2]["lancamentos"] if l["id"] == cid)  # noqa: E731
        for bad in (day(1), "25/12/2026", "2026-13-01", 7):
            with self.subTest(data=bad):
                st, _, r = self.s.post("/api/integracao/pagar", {"id": cid, "data": bad}, header_map=self.auth)
                self.assertEqual((st, r["erro"]), (400, "O dia do pagamento vai até hoje."))
        self.assertFalse(account()["pago"], "nada mudou")
        self.assertEqual(self.s.post("/api/integracao/pagar", {"id": cid, "data": day(-3)}, header_map=self.auth)[0], 200)
        self.assertEqual((account()["pago"], account()["pago_em"], account()["data"]), (True, day(-3), day(5)))
        self.assertEqual(self.s.post("/api/integracao/desfazer", {"id": cid, "data": "qualquer"}, header_map=self.auth)[0], 200, "o desfazer não olha a data")
        self.assertEqual((account()["pago"], "pago_em" in account()), (False, False))
        self.s.post("/api/integracao/pagar", {"id": cid}, header_map=self.auth)
        self.assertEqual(account()["pago_em"], day(0), "sem a data, hoje, como sempre foi")

    def test_o_aporte_pago_soma_no_investimento(self):
        """Pelo CronologIA, como no Pagar do app: soma uma vez só, e o Desfazer tira."""
        _, _, d = self.s.get("/api/state")
        d["investimentos"] = [{"id": "i-sol", "nome": "CDB Sol", "valor": 10000, "indexador": "parado", "tipo": "cdb"}]
        d["lancamentos"].append({"id": "ap-1", "tipo": "despesa", "descricao": "Reserva", "valor": 500, "data": date.today().isoformat(), "pago": False, "aporte": True})
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        value = lambda: next(i for i in self.s.get("/api/state")[2]["investimentos"] if i["id"] == "i-sol")["valor"]  # noqa: E731
        for _ in range(2):
            self.assertEqual(self.s.post("/api/integracao/pagar", {"id": "ap-1"}, header_map=self.auth)[0], 200)
            self.assertEqual(value(), 10500)
        l = next(x for x in self.s.get("/api/state")[2]["lancamentos"] if x["id"] == "ap-1")
        self.assertEqual((l["investimento"], l["aplicado"]), ("i-sol", 500), "fica guardado no lançamento")
        for _ in range(2):
            self.assertEqual(self.s.post("/api/integracao/desfazer", {"id": "ap-1"}, header_map=self.auth)[0], 200)
            self.assertEqual(value(), 10000)

    def test_erros(self):
        self.assertEqual(self.s.post("/api/integracao/pagar", {"id": "nada"}, header_map=self.auth)[0], 404)
        st, _, r = self.s.post("/api/integracao/nova", {"descricao": ""}, header_map=self.auth)
        self.assertEqual((st, r["erro"]), (400, "Coloque o nome da conta."))
        st, _, r = self.s.get("/api/integracao/contas?de=2026-01-01&ate=2028-01-01", header_map=self.auth)
        self.assertEqual((st, r["erro"]), (400, "Período inválido."))
        self.assertEqual(self.s.get("/api/integracao/contas?de=ontem", header_map=self.auth)[0], 400, "data ruim")

    def test_numero_que_nao_e_finito_e_recusado(self):
        """«inf», «nan» e 1e999 passavam (nan <= 0 é falso): o arquivo ficava com Infinity ou NaN, o JSON.parse da tela recusava e o
        app não abria mais. Uma rev ou um valor que não é número davam 500. Agora, 400, e nada muda."""
        _, _, before = self.s.get("/api/state")
        new_one = {"descricao": "Conta de luz", "vencimento": "2026-11-20"}
        for v in ("inf", "nan", "-inf", "1e999", [], {}):
            with self.subTest(v=v):
                st, _, r = self.s.post("/api/integracao/nova", dict(new_one, valor=v), header_map=self.auth)
                self.assertEqual((st, r["erro"]), (400, "Coloque o valor."))
        for v in ("inf", "nan", "1e999", [], {}, True):
            with self.subTest(pagar=v):
                st, _, r = self.s.post("/api/integracao/pagar", {"id": "v:r-x:2026-11", "valor": v}, header_map=self.auth)
                self.assertEqual((st, r["erro"]), (400, "Valor inválido."))
        for body in (b'{"descricao": "Luz", "valor": NaN, "vencimento": "2026-11-20"}', b'{"descricao": "Luz", "valor": Infinity, "vencimento": "2026-11-20"}',
                      b'{"descricao": "Luz", "valor": 1e999, "vencimento": "2026-11-20"}'):
            with self.subTest(corpo=body):
                self.assertEqual(self.s.post("/api/integracao/nova", body, header_map=self.auth)[0], 400)
        for rev in (None, [], {}, "abc", "1e999"):
            with self.subTest(rev=rev):
                st, _, r = self.s.put("/api/state", dict(before, rev=rev))
                self.assertEqual((st, r["erro"]), (400, "rev inválida."))
        self.assertEqual(self.s.put("/api/state", b'{"rev": NaN}')[0], 400)
        for v in ([], "nan", "inf"):
            st, _, r = self.s.put("/api/indices", {"cdi": v})
            self.assertEqual((st, r["erro"]), (400, "Cdi inválido."))
        _, _, after = self.s.get("/api/state")
        self.assertEqual(after["rev"], before["rev"], "nada mudou")
        self.assertEqual(self.s.get("/api/state")[0], 200, "e o estado abre")

    def test_os_avisos_do_inicio_vao_junto(self):
        # Os avisos do Início (aqui, uma foto pelo WhatsApp para conferir) e o endereço do app, para o Agora do CronologIA
        in_db = bank_of(self.s.dirs["data"])
        in_db.write("faturas", {"itens": [{"id": "0123456789ab", "estado": "conferir", "origem": "whatsapp", "de": "Ana",
                              "resultado": {"lancamentos": [{"tipo": "despesa", "valor": 42, "descricao": "Padaria"}]}},
                             {"id": "0123456789ac", "estado": "feito", "origem": "whatsapp", "de": "Ana"}]})
        try:
            _, _, r = self.s.get("/api/integracao/contas", header_map=self.auth)
            self.assertEqual((r["avisos"], r["painel"]), ([], None), "sem a opção CorrerIA (nem e-mail), nada; fora do Home Assistant, sem endereço")
            _, _, d = self.s.get("/api/state")
            d["ajustes"]["correria"] = True
            self.s.put("/api/state", d)
            _, _, r = self.s.get("/api/integracao/contas", header_map=self.auth)
            self.assertEqual([(a["titulo"], a["texto"], a["valor"]) for a in r["avisos"]], [("Enviado por Ana", "Pelo WhatsApp · 1 lançamento", 42.0)])
        finally:
            in_db.delete("faturas")
            _, _, d = self.s.get("/api/state")
            d["ajustes"]["correria"] = False
            self.s.put("/api/state", d)

    def test_desligar_apaga_o_arquivo_e_fecha_a_porta(self):
        _, _, d = self.s.get("/api/state")
        d["ajustes"]["integracao"] = False
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        try:
            self.assertFalse(os.path.exists(os.path.join(self.s.dirs["share"], "integracao.json")))
            self.assertEqual(self.s.get("/api/integracao/contas", header_map=self.auth)[0], 401)
        finally:
            _, _, d = self.s.get("/api/state")
            d["ajustes"]["integracao"] = True
            self.s.put("/api/state", d)
        self.assertTrue(os.path.exists(os.path.join(self.s.dirs["share"], "integracao.json")), "religou: volta o arquivo")


class TestCorruptData1192(unittest.TestCase):
    """O gerencia.json que existe e não abre. O app volta sozinho à versão anterior mais nova que abre e conta; sem nenhuma, nada é gravado por cima,
    e os outros apps recebem o erro em vez de uma casa vazia."""

    def setUp(self):
        self.s = Server()
        self.addCleanup(self.s.stop)
        self.folder = self.s.dirs["data"]
        self.file = os.path.join(self.folder, "gerencia.db")

    def write(self, **do_change):
        d = dict(self.s.get("/api/state")[2], **do_change)
        st, _, new_item = self.s.put("/api/state", d)
        self.assertEqual(st, 200, new_item)
        return new_item

    def version(self, name, content):
        os.makedirs(os.path.join(self.folder, "versoes"), exist_ok=True)
        with open(os.path.join(self.folder, "versoes", name), "w", encoding="utf-8") as f:
            f.write(content if isinstance(content, str) else json.dumps(content))

    def spoil(self, content='{"rev": 7, "lancamentos": ['):
        with open(self.file + ".teste", "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(self.file + ".teste", self.file)  # inteiro de uma vez: o servidor ligado não lê o arquivo ainda vazio

    def bad(self):
        return sorted(f for f in os.listdir(self.folder) if f.startswith("gerencia.db.ruim-"))

    def home(self, name):
        return {"rev": 3, "investimentos": [], "lancamentos": [{"id": "l1", "tipo": "despesa", "descricao": name, "valor": 45.9,
                                                                "data": "2026-12-20", "categoria": "c-mercado", "pago": True}]}

    def test_volta_sozinho_a_versao_mais_nova_que_abre(self):
        self.write(categorias=[{"id": "c1", "nome": "Uma", "tipo": "despesa"}])
        shutil.rmtree(os.path.join(self.folder, "versoes"), ignore_errors=True)
        self.version("gerencia-20261220-080000-auto.json", self.home("De domingo"))
        self.version("gerencia-20261222-221000-auto.json", self.home("De ontem"))
        self.version("gerencia-20261223-090000-antes-de-importar.json", '{"rev": 9, "lanc')  # a mais nova também não abre
        self.version("gerencia-20261223-091000-auto.json", '{"rev": 9}')  # abre, mas não é a casa
        for content in ('{"rev": 7, "lancamentos": [', "", "\x00" * 40, "[1, 2]"):
            with self.subTest(conteudo=content[:20]):
                before = len(self.bad())
                self.spoil(content)
                d = self.s.get("/api/state")[2]
                self.assertEqual([l["descricao"] for l in d["lancamentos"]], ["De ontem"])
                self.assertEqual(d["dados"], {"voltou": "2026-12-22T22:10:00"})
                self.assertGreater(d["rev"], time.time() - 60, "maior que a de qualquer página aberta")
                self.assertEqual(bank_of(self.folder).read("dados")["lancamentos"][0]["descricao"], "De ontem", "já gravada como os dados de agora")
                self.assertEqual(len(self.bad()), before + 1)
                with open(os.path.join(self.folder, self.bad()[-1]), encoding="utf-8") as f:
                    self.assertIn(f.read(), ('{"rev": 7, "lancamentos": [', "", "\x00" * 40, "[1, 2]"), "o que não abria fica ao lado")
                time.sleep(1.05)  # a cópia leva o segundo no nome
        self.assertEqual(self.s.get("/api/rev")[2]["dados"], {"voltou": "2026-12-22T22:10:00"})
        # gravar de novo funciona, e o aviso fica até alguém tocar em Entendi
        self.assertEqual(self.write(categorias=[{"id": "c2", "nome": "Outra", "tipo": "despesa"}])["dados"], {"voltou": "2026-12-22T22:10:00"})
        self.assertEqual(self.s.post("/api/dados/entendi", {})[2], {"ok": True, "dados": {}})
        self.assertEqual((self.s.get("/api/state")[2]["dados"], self.s.get("/api/rev")[2]["dados"]), ({}, {}))
        self.assertEqual(len(self.bad()), 4, "nada apaga as cópias")

    def test_o_aviso_vale_depois_de_reiniciar_e_sai_quando_os_dados_sao_trocados(self):
        shutil.rmtree(os.path.join(self.folder, "versoes"), ignore_errors=True)
        self.version("gerencia-20261222-221000-auto.json", self.home("De ontem"))
        self.spoil()
        self.s.get("/api/state")
        self.assertTrue(os.path.exists(os.path.join(self.folder, "voltou.json")), "num arquivo à parte")
        st, _, d = self.s.post("/api/versoes/restaurar", {"nome": "gerencia-20261222-221000-auto.json"})
        self.assertEqual((st, d["dados"]), (200, {}), "quem restaurou já escolheu")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "voltou.json")))

    def test_sem_versao_boa_nada_e_gravado_por_cima(self):
        d = self.write(ajustes=dict(self.s.get("/api/state")[2]["ajustes"], correria=True, integracao=True),
                        lancamentos=self.home("Mercado")["lancamentos"])
        share = self.s.dirs["share"]
        with open(os.path.join(share, "correria.json"), encoding="utf-8") as f:
            correria_key = json.load(f)["chave"]
        with open(os.path.join(share, "integracao.json"), encoding="utf-8") as f:
            key = json.load(f)["chave"]
        shutil.rmtree(os.path.join(self.folder, "versoes"), ignore_errors=True)
        self.version("gerencia-20261222-221000-auto.json", "{")
        self.spoil()
        empty = self.s.get("/api/state")[2]
        self.assertEqual((empty["lancamentos"], empty["dados"]), ([], {"nao_abriu": True}))
        self.assertEqual(self.s.get("/api/rev")[2]["dados"], {"nao_abriu": True})
        no = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup ou importe um arquivo em Mais › Configurações › Dados."
        st, _, r = self.s.put("/api/state", dict(empty, categorias=[]))
        self.assertEqual((st, r), (400, {"erro": no, "codigo": "nao_abriu"}))
        for route in ("json", "csv", "lancamentos", "zip"):
            self.assertEqual(self.s.get("/api/export/" + route)[::2], (400, {"erro": no, "codigo": "nao_abriu"}), route)
        self.assertEqual(self.s.post("/api/backup", {})[::2], (400, {"erro": no, "codigo": "nao_abriu"}), "o backup guardaria a casa vazia")
        for route in ("relatorio", "relatorio?parte=1", "relatorio.pdf", "relatorio-oportunidades", "relatorio-oportunidades.pdf", "relatorio-graficos",
                     "relatorio-graficos.pdf"):
            self.assertEqual(self.s.get("/" + route)[::2], (400, {"erro": no, "codigo": "nao_abriu"}), route + ": seria o relatório de uma casa vazia")
        self.assertEqual(self.s.post("/api/chat", {"texto": "Quanto gastei?"})[0], 400)
        # os outros apps: o erro, e não «nenhuma conta»; os arquivos deles ficam
        outside = "Os dados do GerencIA não abriram. No GerencIA, restaure um backup em Mais › Configurações › Dados."
        hdr = {"Authorization": "Bearer " + key, "X-App": "CronologIA"}
        self.assertEqual(self.s.get("/api/integracao/contas", header_map=hdr)[::2], (503, {"erro": outside}))
        for action in ("pagar", "desfazer", "nova"):
            self.assertEqual(self.s.post("/api/integracao/" + action, {"id": "l1"}, header_map=hdr)[::2], (503, {"erro": outside}), action)
        st, _, r = self.s.post("/api/integracao/ferramentas", {"nome": "resumo", "argumentos": {}}, header_map={"Authorization": "Bearer " + correria_key})
        self.assertEqual((st, r["erro"]), (400, outside), "a IA de fora lê o porquê")
        self.assertEqual(sorted(f for f in os.listdir(share) if f.endswith(".json")), ["acesso.json", "correria.json", "integracao.json"])
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(f.read(), '{"rev": 7, "lancamentos": [', "o arquivo fica como estava")
        self.assertEqual(len(self.bad()), 1, "uma cópia só, por mais que se leia")
        # importar traz a casa de volta, e tudo funciona de novo
        st, _, new_item = self.s.ask_for("POST", "/api/importar", json.dumps(d).encode(), {"X-Nome-Arquivo": "dados.json"})
        self.assertEqual((st, new_item["dados"], [l["descricao"] for l in new_item["lancamentos"]]), (200, {}, ["Mercado"]))
        self.assertEqual(self.s.get("/api/integracao/contas", header_map=hdr)[0], 200)
        self.assertEqual(self.write(categorias=[{"id": "c9", "nome": "Depois", "tipo": "despesa"}])["dados"], {})

    def test_o_estragado_nao_vira_versao(self):
        """O Importar e o Restaurar guardam a versão de antes: a do arquivo que não abre tiraria uma boa das três que ficam."""
        shutil.rmtree(os.path.join(self.folder, "versoes"), ignore_errors=True)
        self.spoil()
        self.s.get("/api/state")
        self.s.ask_for("POST", "/api/importar", json.dumps(self.home("Importada")).encode(), {"X-Nome-Arquivo": "dados.json"})
        self.assertEqual(self.s.get("/api/versoes")[2], [])
        self.assertEqual(os.listdir(os.path.join(self.folder, "versoes")) if os.path.isdir(os.path.join(self.folder, "versoes")) else [], [])


if __name__ == "__main__":
    unittest.main()
