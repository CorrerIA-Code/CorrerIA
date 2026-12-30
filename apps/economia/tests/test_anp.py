"""Preço dos combustíveis pela ANP: o anp.py (ler o arquivo, só a cidade, o resumo por produto), a busca em segundo plano do servidor, a rota e a
ferramenta combustivel. A ANP é um servidor de mentira; postos, endereços e preços inventados."""
import http.server
import json
import os
import threading
import unittest
import unittest.mock
from datetime import datetime, timedelta, timezone

from support import limpa, servidor

CAB = "Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;Unidade de Medida;Bandeira"


def linha(cidade, uf, posto, rua, bairro, produto, data, preco):
    return f"S;{uf};{cidade};{posto}; 00.000.000/0001-00;{rua};10;;{bairro};01000-000;{produto};{data};{preco};;R$ / litro;BRANCA"


GAS = "﻿" + "\n".join([CAB,
    linha("EXEMPLÓPOLIS", "ES", "POSTO DA ANA LTDA", "RUA DAS FLORES", "CENTRO", "GASOLINA", "16/11/2026", "6,29"),
    linha("EXEMPLÓPOLIS", "ES", "POSTO DA ANA LTDA", "RUA DAS FLORES", "CENTRO", "GASOLINA", "23/11/2026", "5,99"),
    linha("EXEMPLÓPOLIS", "ES", "POSTO DO BETO LTDA", "RUA DO SOL", "ESTAÇÃO", "GASOLINA", "24/11/2026", "6,19"),
    linha("EXEMPLÓPOLIS", "ES", "POSTO VELHO", "RUA ANTIGA", "CENTRO", "GASOLINA", "02/11/2026", "4,00"),
    linha("EXEMPLÓPOLIS", "ES", "POSTO DA ANA LTDA", "RUA DAS FLORES", "CENTRO", "ETANOL", "23/11/2026", "4,19"),
    linha("EXEMPLÓPOLIS", "ES", "POSTO RUIM", "RUA X", "CENTRO", "ETANOL", "99/99/2026", "4,19"),
    linha("EXEMPLÓPOLIS", "ES", "POSTO RUIM", "RUA X", "CENTRO", "ETANOL", "23/11/2026", "abc"),
    linha("EXEMPLÓPOLIS", "PR", "POSTO DE OUTRO ESTADO", "RUA Y", "CENTRO", "GASOLINA", "23/11/2026", "1,00"),
    linha("CANOAS", "RS", "POSTO DE LONGE", "RUA Z", "CENTRO", "GASOLINA", "23/11/2026", "5,50"), "linha quebrada"])
DIESEL = "\n".join([CAB, linha("EXEMPLÓPOLIS", "ES", "POSTO DO BETO LTDA", "RUA DO SOL", "ESTAÇÃO", "DIESEL S10", "23/11/2026", "6,05")])

PAGE = """<h3>Dezembro</h3><p><a href="/11-gasolina-etanol.csv">Novembro de 2026</a></p><h3>Quatro &uacute;ltimas semanas <small>(atualizado em 29/12/2026)</small></h3><ul>
<li><a class="internal-link" href="{base}/ultimas-4-semanas-diesel-gnv.csv" title="">&Oacute;leo Diesel (S-500 e S-10) + GNV</a></li><li><a href="ultimas-4-semanas-gasolina-etanol.csv">Etanol Hidratado + <b>Gasolina C</b></a></li>
<li><a href="{base}/ultimas-4-semanas-glp.csv">GLP P13</a></li></ul>"""


class AnpFalsa:
    def __init__(self):
        self.arquivos = {"/ultimas-4-semanas-gasolina-etanol.csv": GAS.encode("utf-8"), "/ultimas-4-semanas-diesel-gnv.csv": DIESEL.encode("latin-1")}
        self.robots, self.pedidos = None, []
        dono = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                dono.pedidos.append(self.path)
                corpo = dono.robots if self.path == "/robots.txt" else dono.arquivos.get(self.path)
                self.send_response(200 if corpo is not None else 404)
                self.end_headers()
                self.wfile.write(corpo or b"")
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.arquivos["/dados"] = PAGE.format(base=self.url).encode()
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def fechar(self):
        self.srv.shutdown()
        self.srv.server_close()


class Base(unittest.TestCase):
    def setUp(self):
        self.anp = AnpFalsa()
        self.S, self.pasta, self.log = servidor({"OFERTAS_ANP": self.anp.url + "/dados"})
        fresh = unittest.mock.patch.object(self.S.fuel, "STALE_DAYS", 10 ** 5)  # as coletas de mentira têm dia fixo
        fresh.start()
        self.addCleanup(fresh.stop)
        self.addCleanup(limpa, self.pasta)
        self.addCleanup(self.anp.fechar)
        self.S.gravar_json(self.S.FOLHETOS, {"_cep": {"cep": "01000000", "cidade": "Exemplópolis", "uf": "ES"}})
        self.S.gravar_config({"cep": "01000-000", "raio_km": 2, "categorias": ["mercados"], "lista": [], "correria": True})


class Modulo(Base):
    def test_ler_so_a_cidade_e_o_resumo(self):
        A = self.S.anp
        ls = A.ler(GAS.split("\n"), "Exemplópolis", "es")
        self.assertEqual(len(ls), 5, "só Exemplópolis/ES, com data e preço que valem")
        self.assertEqual(ls[1], {"posto": "Posto Da Ana Ltda", "bairro": "Centro", "rua": "Rua Das Flores 10", "bandeira": "Branca", "produto": "gasolina", "data": "2026-11-23", "preco": 5.99})
        r = A.resumo(ls)
        g = r["gasolina"]
        self.assertEqual((g["data"], g["n"], g["media"], [x["preco"] for x in g["postos"]]), ("2026-11-24", 2, 6.09, [5.99, 6.19]),
                         "de cada posto a coleta mais nova; o de três semanas atrás fica de fora")
        self.assertEqual(r["etanol"]["media"], 4.19)
        self.assertEqual(A.resumo([]), {})
        with self.assertRaises(ValueError):
            A.ler(["a;b;c", "1;2;3"], "Exemplópolis", "ES")
        self.assertEqual([A.produto(x) for x in ("Álcool", "gasolina comum", "Aditivada", "S10", "GNV", "querosene", None)],
                         ["etanol", "gasolina", "gasolina aditivada", "diesel s10", "gnv", "", ""])
        self.assertEqual((A.nome_produto("diesel s10"), A.nome_produto("glp")), ("Diesel S10", "Glp"))
        self.assertEqual((A._preco("6.190,00"), A._preco("5.99"), A._preco("0,01")), (0.0, 5.99, 0.0))
        muitas = [CAB] + [linha("EXEMPLÓPOLIS", "ES", f"POSTO {i}", "RUA", "CENTRO", "GASOLINA", "23/11/2026", "6,00") for i in range(A.MAX_LINHAS + 5)]
        self.assertEqual(len(A.ler(muitas, "Exemplópolis", "ES")), A.MAX_LINHAS)

    def test_the_files_the_page_points_to(self):
        A, page = self.S.anp, "https://www.gov.br/anp/precos"
        text = PAGE.format(base="https://www.gov.br/anp/arquivos")
        self.assertEqual(A.files_in_page(text, page), ["https://www.gov.br/anp/ultimas-4-semanas-gasolina-etanol.csv", "https://www.gov.br/anp/arquivos/ultimas-4-semanas-diesel-gnv.csv"], "nunca o do mês nem o do gás de cozinha")
        new = text.replace("ultimas-4-semanas-gasolina-etanol.csv", "novo/semanas_A.csv").replace("ultimas-4-semanas-diesel-gnv.csv", "novo/semanas_B.csv")
        self.assertEqual(A.files_in_page(new, page), ["https://www.gov.br/anp/novo/semanas_A.csv", "https://www.gov.br/anp/arquivos/novo/semanas_B.csv"], "o nome novo, pelo que o link diz")
        for wrong in ("", "<html></html>", text.replace("ltimas semanas", "x"), text.replace("ultimas-4-semanas-gasolina-etanol.csv", "pagina.html"),
                      text.replace("https://www.gov.br/anp/arquivos/ultimas-4-semanas-diesel", "https://outro.exemplo.org/diesel")):
            with self.subTest(wrong[:40]), self.assertRaises(ValueError):
                A.files_in_page(wrong, page)

    def test_baixar_linha_a_linha_e_o_limite(self):
        A = self.S.anp
        self.assertEqual(len(A.baixar(self.anp.url + "/ultimas-4-semanas-gasolina-etanol.csv", "Exemplópolis", "ES")), 5)
        self.assertEqual(A.baixar(self.anp.url + "/ultimas-4-semanas-diesel-gnv.csv", "Exemplópolis", "ES")[0]["bairro"], "Estação", "em latin-1 também")
        with unittest.mock.patch.object(A, "LIMITE", 100), self.assertRaises(ValueError):
            A.baixar(self.anp.url + "/ultimas-4-semanas-gasolina-etanol.csv", "Exemplópolis", "ES")


class Servidor(Base):
    def test_busca_guarda_a_cidade_e_nao_repete(self):
        S = self.S
        self.assertEqual(S.combustivel_estado()["produtos"], [], "sem pedir, nada é buscado")
        self.assertEqual(self.anp.pedidos, [])
        e = S.combustivel_estado(buscar=True, esperar=True)
        self.assertEqual([(p["nome"], p["media"], p["n"]) for p in e["produtos"]], [("Gasolina", 6.09, 2), ("Etanol", 4.19, 1), ("Diesel S10", 6.05, 1)])
        self.assertEqual((e["cidade"], e["uf"], e["buscando"], e["erro"]), ("Exemplópolis", "ES", False, ""))
        guardado = S.ler_json(S.COMBUSTIVEL)
        self.assertEqual(len(guardado["linhas"]), 6)
        self.assertNotIn("Canoas", json.dumps(guardado), "só a cidade da casa fica guardada")
        n = len(self.anp.pedidos)
        S.combustivel_estado(buscar=True, esperar=True)
        self.assertEqual(len(self.anp.pedidos), n, "dentro do prazo, não baixa de novo")
        guardado["buscado_em"] = (datetime.now(timezone.utc) - timedelta(days=S.COMB_DIAS + 1)).isoformat(timespec="seconds")
        S.gravar_json(S.COMBUSTIVEL, guardado)
        S.combustivel_estado(buscar=True, esperar=True)
        self.assertGreater(len(self.anp.pedidos), n, "velho, baixa de novo")
        # outra cidade: o guardado não vale
        S.gravar_json(S.FOLHETOS, {"_cep": {"cep": "02000000", "cidade": "Vila Exemplo", "uf": "ES"}})
        S.gravar_config(dict(S.ler_config(), cep="02000-000"))
        e = S.combustivel_estado(buscar=True, esperar=True)
        self.assertEqual((e["produtos"], e["erro"]), ([], "A ANP não tem postos pesquisados em Vila Exemplo nas últimas semanas."))

    def test_the_name_changed_and_the_page_that_does_not_open(self):
        S = self.S
        old = "/ultimas-4-semanas-gasolina-etanol.csv"
        self.anp.arquivos["/semanas-novas.csv"] = self.anp.arquivos.pop(old)
        self.anp.arquivos["/dados"] = PAGE.format(base=self.anp.url).replace(old[1:], "semanas-novas.csv").encode()
        S.combustivel_buscar("Exemplópolis", "ES")
        self.assertEqual((S.COMB["erro"], len(S.ler_json(S.COMBUSTIVEL)["linhas"])), ("", 6), "o arquivo com o nome novo")
        del self.anp.arquivos["/dados"]
        S.combustivel_buscar("Exemplópolis", "ES")
        self.assertEqual((S.COMB["erro"], S.ler_json(S.COMBUSTIVEL)["arquivos"][0]), ("", self.anp.url + "/semanas-novas.csv"), "sem a página, os da última vez")
        del self.anp.arquivos["/semanas-novas.csv"]
        S.combustivel_buscar("Exemplópolis", "ES")
        e = S.combustivel_estado()
        self.assertEqual((e["erro"], e["produtos"][0]["media"]), ("Não consegui abrir os preços da ANP agora.", 6.09), "o último preço lido continua")
        with unittest.mock.patch.object(S.fuel, "STALE_DAYS", 15):
            e = S.combustivel_estado()
            self.assertEqual((e["velho"], e["aviso"]), ("Os preços são de 24/11/2026: não consegui outros mais novos na ANP.",) * 2)
            self.assertTrue(S.usar_ferramenta("combustivel", {}, "Claude").endswith(e["velho"]))

    def test_mudou_de_cep_os_postos_mudam_na_hora(self):
        """A cidade guardada na última leitura dos encartes valia mesmo depois de a casa mudar de CEP, e os postos seguiam os da cidade antiga até a
        leitura seguinte."""
        S, pedidos = self.S, []
        S.FOLHETOS_TESTE = None
        S.http_json = lambda u, timeout=15: pedidos.append(u) or {"localidade": "Vila Exemplo", "uf": "ES", "logradouro": "Rua do Exemplo", "bairro": "Centro"}
        self.assertEqual(S.combustivel_cidade(), ("Exemplópolis", "ES"))
        self.assertEqual(pedidos, [], "a do CEP salvo: sem perguntar de novo")
        S.gravar_config(dict(S.ler_config(), cep="02000-000"))
        self.assertEqual(S.combustivel_cidade(), ("Vila Exemplo", "ES"), "o CEP mudou, os encartes ainda não foram lidos de novo")
        self.assertEqual(S.cidade_da_casa(S.ler_config()), "Vila Exemplo", "os sites das lojas e o mapa também")
        self.assertEqual(S.combustivel_cidade(), ("Vila Exemplo", "ES"))
        self.assertEqual(pedidos, ["https://viacep.com.br/ws/02000000/json/"], "uma pergunta só: a resposta fica guardada com o endereço")
        self.assertEqual(S.cep_endereco("02000-000", rede=False), {"cep": "02000-000", "rua": "Rua do Exemplo", "bairro": "Centro", "cidade": "Vila Exemplo", "uf": "ES"})
        # o endereço que a tela já achou (o CEP escrito em Configurações › Casa) serve, sem o ViaCEP
        S._guarda_cep("01001000", {"cep": "01001-000", "rua": "", "bairro": "", "cidade": "Exemplópolis", "uf": "EX"})
        S.gravar_config(dict(S.ler_config(), cep="01001-000"))
        self.assertEqual((S.combustivel_cidade(), len(pedidos)), (("Exemplópolis", "EX"), 1))

    def test_com_o_cep_salvo_nao_pede_o_cep(self):
        """A cidade não veio (o ViaCEP fora do ar): a tela e o CorrerIA dizem isso, em vez de pedir o CEP que já está lá."""
        S = self.S
        S.FOLHETOS_TESTE = None
        S.http_json = lambda u, timeout=15: (_ for _ in ()).throw(OSError("sem rede"))
        S.gravar_config(dict(S.ler_config(), cep="02000-000"))
        e = S.combustivel_estado(buscar=True)
        self.assertEqual((e["cidade"], e["buscando"], e["erro"]), ("", False, "Não consegui achar a cidade do seu CEP. Tente de novo."))
        with self.assertRaisesRegex(S.ErroFerramenta, "Não consegui achar a cidade do seu CEP"):
            S.usar_ferramenta("combustivel", {}, "Claude")
        S.http_json = lambda u, timeout=15: {"erro": "true"}
        self.assertEqual(S.combustivel_estado()["erro"], "Não consegui achar a cidade do seu CEP. Tente de novo.")
        self.assertIsNone(S.cep_endereco("02000-000", rede=False), "sem cidade, nada fica guardado")
        S.gravar_config(dict(S.ler_config(), cep=""))
        self.assertEqual(S.combustivel_estado()["erro"], "Falta o CEP da casa, em Configurações › Casa.")

    def test_erros_sem_cep_robots_e_arquivo(self):
        S = self.S
        os.remove(S.FOLHETOS)
        S.gravar_config({"cep": "", "raio_km": 2, "categorias": ["mercados"], "lista": []})
        self.assertEqual(S.combustivel_estado(buscar=True)["erro"], "Falta o CEP da casa, em Configurações › Casa.")
        with self.assertRaises(S.ErroFerramenta):
            S._ferr_combustivel({}, {}, {})
        S.gravar_json(S.FOLHETOS, {"_cep": {"cep": "01000000", "cidade": "Exemplópolis", "uf": "ES"}})
        S.gravar_config({"cep": "01000-000", "raio_km": 2, "categorias": ["mercados"], "lista": []})
        self.anp.robots = b"User-agent: *\nDisallow: /\n"
        self.assertEqual(S.combustivel_estado(buscar=True, esperar=True)["erro"], "A ANP não liberou o arquivo dos preços agora. Tente de novo mais tarde.")
        S._robots_agreg.clear()
        self.anp.robots = None
        self.anp.arquivos["/ultimas-4-semanas-gasolina-etanol.csv"] = b"a;b\n1;2\n"
        self.assertEqual(S.combustivel_estado(buscar=True, esperar=True)["erro"], "Não consegui abrir os preços da ANP agora.")
        self.assertFalse(S.COMB["rodando"])

    def test_ferramenta_e_rota(self):
        S = self.S
        t = S.usar_ferramenta("combustivel", {}, "Claude")
        self.assertIn("Estou buscando os preços dos postos na ANP", t)
        fim = datetime.now() + timedelta(seconds=10)
        while S.COMB["rodando"] and datetime.now() < fim:
            pass
        t = S.usar_ferramenta("combustivel", {}, "Claude").split("\n")
        self.assertEqual(t[0], "Preços dos postos em Exemplópolis pela pesquisa semanal da ANP (nem todo posto entra toda semana):")
        self.assertEqual(t[1:4], ["Gasolina: média R$ 6,09 em 2 postos (coleta de 24/11). Os mais baratos:", "- R$ 5,99: Posto Da Ana Ltda (Rua Das Flores 10, Centro), 23/11",
                                  "- R$ 6,19: Posto Do Beto Ltda (Rua Do Sol 10, Estação)"])
        t = S.usar_ferramenta("combustivel", {"produto": "álcool"}, "Claude").split("\n")
        self.assertEqual(t[1:], ["Etanol: média R$ 4,19 em 1 posto (coleta de 23/11). Os mais baratos:", "- R$ 4,19: Posto Da Ana Ltda (Rua Das Flores 10, Centro)",
                                 "Na média, o etanol custa 69% da gasolina. No carro desta casa, compensa até 70%: abasteça com etanol."])
        S.gravar_config(dict(S.ler_config(), etanol_ate=65))
        self.assertTrue(S.usar_ferramenta("combustivel", {}, "Claude").endswith("No carro desta casa, compensa até 65%: abasteça com gasolina."))
        self.assertNotIn("compensa", S.usar_ferramenta("combustivel", {"produto": "diesel s10"}, "Claude"), "só para quem pergunta de gasolina ou etanol")
        self.assertIn("não tem gnv pesquisado em Exemplópolis", S.usar_ferramenta("combustivel", {"produto": "gnv"}, "Claude"))
        with self.assertRaises(S.ErroFerramenta) as cm:
            S.usar_ferramenta("combustivel", {"produto": "querosene"}, "Claude")
        self.assertIn("produto: gasolina", str(cm.exception))
        self.assertEqual(S._reais3(5.999), "R$ 6,00")


if __name__ == "__main__":
    unittest.main()
