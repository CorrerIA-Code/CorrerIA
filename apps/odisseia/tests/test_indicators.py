"""A fila × concluídos, o que está parado, a idade da lista Quero e o aviso dos jogos sem plataforma (relatorio.py), cada um com a frase do bom ou do
ruim; os gêneros, as plataformas e as categorias só no Relatório; o log do andamento (o andamento, no banco) e a ferramenta indicadores do
CorrerIA. Títulos e pessoas inventados."""
import json
import os
import stat
import unittest
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for
from tests.test_report import TODAY, PEOPLE_LIST, home, pdf_text

R, REL = S.R, S.report


def g_of(r):
    return {x["k"]: x for x in r["graficos"]}


class TestSignals(unittest.TestCase):
    def test_fila(self):
        g = g_of(REL.data(home(), "tudo", "", PEOPLE_LIST, TODAY))
        f = g["fila"]
        self.assertEqual((f["titulo"], f["sinal"], f["rel"]), ("Entraram e concluídos", "neutro", False))
        self.assertEqual(f["frase"], "2 entraram e 2 foram concluídos: a fila ficou do mesmo tamanho.")
        self.assertEqual([(c["mes"], c["entrou"], c["n"]) for c in f["colunas"] if c["entrou"] or c["n"]],
                         [("2026-03", 1, 0), ("2026-04", 0, 1), ("2026-11", 1, 1)], "o Cidade Sol entrou em 2025: fora dos 12 meses")
        self.assertEqual(len(f["colunas"]), 12)
        self.assertNotIn("meses", g, "o Concluídos por mês virou a fila")
        d = home()
        new_item = lambda i, status, seen=None: dict(d["titulos"][4], id=f"t{i:08x}", nome=f"Filme {i}", situacao=status, criado="2026-11-10T10:00:00", visto_em=seen)  # noqa: E731
        d["titulos"] += [new_item(20, "quero"), new_item(21, "quero"), new_item(22, "visto", "2026-11-10")]
        f = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["fila"]
        self.assertEqual((f["frase"], f["sinal"]), ("4 entraram e 2 foram concluídos: a fila cresceu 2.", "ruim"), "o que entrou já visto não conta")
        d["titulos"][1]["visto_em"] = "2026-11-21"
        d["titulos"][0].update(situacao="visto", visto_em="2026-11-22")
        d["titulos"] += [dict(new_item(23 + k, "visto", "2026-11-23"), criado="2025-06-01T10:00:00") for k in range(3)]
        f = g_of(REL.data(d, "mes", "", PEOPLE_LIST, TODAY))["fila"]
        self.assertEqual((f["frase"], f["sinal"], [c["mes"] for c in f["colunas"]]), ("3 entraram e 5 foram concluídos: a fila diminuiu 2.", "bom", ["2026-11"]),
                         "entraram o Rio Lua e os dois em Quero; concluídos o Rio Lua, o Cidade Sol e os três de 2025")
        d["ajustes"]["historico"] = False
        self.assertNotIn("fila", g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY)), "sem guardar o que foi concluído, sem a fila")
        f = REL.queue([], ["2026-11"])  # Sem nada no período, a frase de quando aparece (não some)
        self.assertEqual((f["k"], f["vazio"], f["sinal"]), ("fila", REL.STILL_QUEUE, "neutro"))

    def test_parado(self):
        d = home()
        river = d["titulos"][0]
        river["atualizado"] = "2026-09-01T10:00:00"
        p = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["parado"]
        self.assertEqual((p["titulo"], p["icone"], p["sinal"], p["n"], p["total"]), ("O que está parado", "clock", "ruim", 1, 1))
        self.assertEqual(p["frase"], "O que está em andamento não anda há mais de um mês: continue ou largue.")
        self.assertEqual([(x["nome"], x["onde"], x["dias"], x["ha"]) for x in p["parados"]], [("Rio Lua", "T1 E2", 84, "2 meses")])
        # o log diz que andou: não está parado (o log vale mais que a última mudança)
        prog = {"dias": {"2026-11-20": {"ep": {river["id"]: 1}}, "x": 3}}
        p = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog))["parado"]
        self.assertEqual((p["frase"], p["sinal"], p["parados"]), ("O que está em andamento andou no último mês.", "bom", []))
        # um livro em Lendo parado e outra série andando
        book = d["titulos"][3]
        book.update(pagina=40, atualizado="2026-10-01T09:00:00")
        d["titulos"].append(dict(river, id="t00000030", nome="Outra Série", atualizado="2026-11-23T10:00:00"))
        p = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog))["parado"]
        self.assertEqual(p["frase"], "1 de 3 em andamento não anda há mais de um mês: continue ou largue.")
        self.assertEqual([(x["nome"], x["onde"], x["ha"], x["icone"]) for x in p["parados"]], [("Mar de Papel", "p. 40", "54 dias", "book-open")])
        river["atualizado"] = book["atualizado"] = d["titulos"][-1]["atualizado"] = "2025-01-01T10:00:00"
        p = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["parado"]
        self.assertEqual((p["frase"], p["parados"][0]["ha"]), ("Os 3 em andamento não andam há mais de um mês: continue ou largue.", "1 ano"))
        d["titulos"] += [dict(river, id=f"t{40 + k:08x}", nome=f"Série {k}") for k in range(10)]
        p = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["parado"]
        self.assertEqual((p["n"], len(p["parados"])), (13, REL.MAX_STALLED))
        self.assertIn("e mais 5", pdf_text(REL.generate_pdf(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))))
        self.assertNotIn("parado", g_of(REL.data(home(), "tudo", "filme", PEOPLE_LIST, TODAY)), "nada em andamento: sem o cartão")

    def test_idade(self):
        d = home()
        i = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["idade"]
        self.assertEqual((i["titulo"], i["icone"], i["total"], i["velhos"], i["sinal"]), ("Há quanto tempo esperam", "hourglass", 1, 1, "ruim"))
        self.assertEqual(i["frase"], "1 de 1 espera há mais de 6 meses: veja se ainda interessam.")
        self.assertEqual([(x["nome"], x["n"], x.get("cor")) for x in i["linhas"]],
                         [("Até 1 mês", 0, None), ("1 a 3 meses", 0, None), ("3 a 6 meses", 0, None), ("6 meses a 1 ano", 0, "laranja"), ("Mais de 1 ano", 1, "laranja")])
        new_item = lambda k, created, **x: dict(d["titulos"][4], id=f"t{60 + k:08x}", nome=f"Filme {k}", situacao="quero", visto_em=None, criado=created, **x)  # noqa: E731
        d["titulos"] += [new_item(k, "2026-11-01T10:00:00") for k in range(3)] + [new_item(9, "2026-11-01T10:00:00", data="2027-05-01")]
        i = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["idade"]
        self.assertEqual((i["total"], i["frase"], i["sinal"]), (4, "Só 1 de 4 espera há mais de 6 meses.", "bom"), "o que ainda não saiu não conta")
        d["titulos"] += [new_item(20 + k, "2026-01-01T10:00:00") for k in range(2)]
        i = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["idade"]
        self.assertEqual((i["frase"], i["sinal"]), ("3 de 6 esperam há mais de 6 meses: veja se ainda interessam.", "ruim"))
        d["titulos"] += [new_item(30 + k, "2026-11-20T10:00:00") for k in range(2)]
        self.assertEqual(g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["idade"]["sinal"], "neutro")
        d["titulos"] = [t for t in d["titulos"] if t["criado"] >= "2026-11"]
        self.assertEqual(g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["idade"]["frase"], "Nenhum espera há mais de 6 meses.")
        self.assertEqual(g_of(REL.data(home(), "tudo", "livro", PEOPLE_LIST, TODAY))["idade"]["titulo"], "Há quanto tempo esperam", "0.74.0: o mesmo nome em todos os tipos")

    def test_so_no_relatorio_e_o_aviso(self):
        d = home()
        d["titulos"].append(dict(d["titulos"][2], id="t00000070", nome="Torre Inventada", situacao="quero", visto_em=None, plataforma="",
                                 plataformas=["PC", "Switch"]))
        d["titulos"].append(dict(d["titulos"][2], id="t00000071", nome="Ilha Inventada", situacao="quero", visto_em=None, plataforma="", plataformas=["PC"]))
        r = REL.data(d, "tudo", "", PEOPLE_LIST, TODAY)
        self.assertEqual({g["k"]: g["rel"] for g in r["graficos"]}, {
            "fila": False, "parado": False, "idade": False, "episodios": False, "tipos": False, "generos_serie": False, "generos_filme": False, "generos_jogo": False,
            "plataformas_serie": True, "plataformas_filme": True, "plataformas_jogo": True, "categorias": True, "quem_serie": False,
            "quem_filme": False, "quem_jogo": False})
        self.assertEqual(r["alertas"], [{"k": "sem_plataforma", "icone": "gamepad", "titulo": "Jogos sem plataforma", "n": 1,
                                         "texto": "1 jogo sem plataforma: diga na ficha onde a casa joga.", "titulos": [{"id": "t00000070", "nome": "Torre Inventada"}]}],
                         "o de uma plataforma só já tem onde jogar")
        txt = REL.text(r)
        self.assertIn("Atenção: 1 jogo sem plataforma: diga na ficha onde a casa joga. (Torre Inventada)", txt)
        self.assertIn("Entraram e concluídos (entraram/concluídos): dez/25 0/0,", txt)
        self.assertIn("mar/26 3/0, abr/26 0/1,", txt)
        self.assertIn("— 4 entraram e 2 foram concluídos: a fila cresceu 2.", txt)
        self.assertIn("O que está parado: nada — O que está em andamento andou no último mês.", txt)
        t = pdf_text(REL.generate_pdf(r))
        for s in ("Entraram e conclu\xeddos", "Entraram 4", "Conclu\xeddos 2", "O que est\xe1 parado", "H\xe1 quanto tempo esperam", "1 jogo sem plataforma",
                  "Torre Inventada", "a fila cresceu 2", "G\xeaneros dos filmes"):
            self.assertIn(s, t)
        self.assertEqual(REL.data(home(), "tudo", "jogo", PEOPLE_LIST, TODAY)["alertas"], [])
        self.assertEqual((REL.time_txt(1), REL.time_txt(59), REL.time_txt(400), REL.time_txt(800)), ("1 dia", "59 dias", "1 ano", "2 anos"))
        self.assertEqual(REL._days("torto", TODAY), 0)


class TestLog(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        S.store_key(support.KEY)

    def series(self, temp, ep, status="quero"):
        d = S.read()
        t = d["titulos"][0]
        R.do_change(t, {"temp": temp, "ep": ep} if temp is not None else {"situacao": status}, None, S.now_iso())
        S.save_titles(d)
        return S.progress_read()["dias"].get("2026-11-24", {})

    def test_log_do_andamento(self):
        self.assertEqual(R.eps_between([{"n": 1, "episodios": 8}, {"n": 2, "episodios": 10}], (1, 6), (2, 3)), 5)
        self.assertEqual(R.eps_between([], (0, 0), (1, 3)), 3)
        self.assertEqual(R.eps_between([], (1, 6), (2, 2)), 2, "sem o tamanho das temporadas: os da temporada nova")
        self.assertEqual(R.eps_between([], (2, 2), (1, 9)), 0)
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "")
        self.assertFalse(S.DATABASE.exists("andamento"), "o título novo não anda")
        self.assertEqual(self.series(1, 2), {"ep": {S.read()["titulos"][0]["id"]: 2}})
        tid = S.read()["titulos"][0]["id"]
        self.assertEqual(self.series(1, 3)["ep"][tid], 3, "soma no dia")
        self.assertEqual(self.series(1, 1)["ep"][tid], 3, "voltar não conta")
        self.assertEqual(self.series(None, None, "visto")["ep"][tid], 3, "o Já vi de uma série pela metade não conta")
        if os.name != "nt":  # a permissão 600 não vale no Windows
            self.assertEqual(stat.S_IMODE(os.stat(S.DATABASE.file).st_mode), 0o600)
        # o último episódio de uma série que acabou: conta um
        S.add({"tipo": "serie", "tmdb": 204, "situacao": "quero"}, "")
        d = S.read()
        home_ = next(t for t in d["titulos"] if t["nome"] == "Casa no Morro")
        R.do_change(home_, {"temp": 1, "ep": 1}, None, S.now_iso())
        S.save_titles(d)
        st, r = ask_for(support.Server.do_upload(), "POST", "/api/titulo", {"acao": "proximo", "id": home_["id"]})
        self.assertEqual(st, 200, r)
        self.assertEqual(S.progress_read()["dias"]["2026-11-24"]["ep"][home_["id"]], 2)
        # com o prazo de 400 dias, o mais velho sai ao gravar; de início, fica tudo
        choices = mock.patch.object(S, "_choices", return_value={"historico_dias": 400})
        choices.start()
        self.addCleanup(choices.stop)
        p = S.progress_read()
        p["dias"]["2025-10-20"] = p["dias"]["2025-10-21"] = {"ep": {"tvelho": 1}}
        S.DATABASE.write("andamento", p)
        d = S.read()
        t = next(t for t in d["titulos"] if t["id"] == tid)
        R.do_change(t, {"situacao": "quero", "temp": 1, "ep": 1}, None, S.now_iso())
        S.save_titles(d)
        self.assertIn("2025-10-20", S.progress_read()["dias"], "voltar não grava")
        R.do_change(t, {"temp": 1, "ep": 2}, None, S.now_iso())
        S.save_titles(d)
        self.assertEqual(sorted(S.progress_read()["dias"]), ["2025-10-21", "2026-11-24"], "fica com 400 dias, hoje contado")

    def test_livro_e_o_que_nunca_segura(self):
        d = S.read()
        d["ajustes"]["tipos"]["livro"] = True
        S.save_titles(d)
        S.add({"tipo": "livro", "isbn": "9786500000078"}, "")
        d = S.read()
        t = d["titulos"][0]
        R.do_change(t, {"pagina": 30}, None, S.now_iso())
        S.save_titles(d)
        self.assertEqual(S.progress_read()["dias"]["2026-11-24"], {"pg": {t["id"]: 30}})
        R.do_change(t, {"situacao": "visto"}, None, S.now_iso())
        S.save_titles(d)
        self.assertEqual(S.progress_read()["dias"]["2026-11-24"]["pg"][t["id"]], 30, "o Lido não conta")
        # o log estragado começa de novo; a lista de antes estragada não segura a gravação
        with S.DATABASE._open() as c:
            c.execute("UPDATE andamento SET dados = '[1, 2'")
        self.assertEqual(S.progress_read(), {"versao": 1, "dias": {}})
        S.DATABASE.write("andamento", {"dias": [1]})
        self.assertEqual(S.progress_read()["dias"], {})
        S.DATABASE.write("dados", {"titulos": [{"tipo": "serie", "temp": [1]}]})
        with mock.patch.object(S, "log") as lg:
            S.save_titles(d)
        self.assertEqual(lg.call_args[0][0], "Andamento:")
        self.assertEqual(S.read()["titulos"][0]["id"], t["id"], "a lista gravou")


class LogInTheCopies(unittest.TestCase):
    """O andamento de cada dia vai no Exportar, no backup e na versão de antes de uma mudança, e volta com eles."""
    ANA, BETO = "t00000001", "t00000002"

    def setUp(self):
        support.clear()
        support.pin_today(self)
        S.save_titles({**S.read(), "titulos": home()["titulos"]})

    def log(self, **days):
        S.DATABASE.write("andamento", {"versao": 1, "dias": {k.replace("_", "-")[1:]: {"ep": {self.ANA: n}} for k, n in days.items()}})

    def days(self):
        return {day: v["ep"][self.ANA] for day, v in S.progress_read()["dias"].items()}

    def test_o_backup_traz_os_dias_de_volta(self):
        self.log(d2026_10_03=4, d2026_11_20=2)
        name = S.make_backup()
        S.reset()
        self.assertEqual(S.progress_read()["dias"], {}, "o Começar do zero leva os dias")
        S.restore("backup", name)
        self.assertEqual(self.days(), {"2026-10-03": 4, "2026-11-20": 2})
        self.assertNotIn("andamento", S.read(), "não se mistura com a lista")

    def test_ate_o_dia_da_copia_vale_o_dela_e_dali_em_diante_o_da_casa(self):
        self.log(d2026_10_03=4, d2026_11_20=2)
        copy = S.build_zip()  # de 24/11
        self.log(d2025_12_31=9, d2026_10_03=99, d2026_11_24=1, d2026_11_25=7, d2027_01_01=3)
        with mock.patch.object(S, "now_iso", lambda: "2027-01-01T10:00:00"):
            S.replace_all(*S.read_package(copy), "antes de importar")
            self.assertEqual(self.days(), {"2026-10-03": 4, "2026-11-20": 2, "2026-11-25": 7, "2027-01-01": 3})
            before = next(v["nome"] for v in S.versions() if v["motivo"] == "antes de importar")
            S.restore("versao", before)
        self.assertEqual(self.days(), {"2025-12-31": 9, "2026-10-03": 99, "2026-11-24": 1, "2026-11-25": 7, "2027-01-01": 3}, "a versão de antes desfaz a troca inteira")

    def test_uma_copia_de_antes_sem_os_dias_nao_muda_nada(self):
        self.log(d2026_10_03=4)
        S.replace_all(*S.read_package(json.dumps(S.read()).encode()), "antes de importar")
        self.assertEqual(self.days(), {"2026-10-03": 4})

    def test_restaurar_nao_conta_como_visto_hoje(self):
        ahead = S.read()
        t = next(t for t in ahead["titulos"] if t["tipo"] == "serie")
        t.update(situacao="quero", temp=1, ep=1)
        S.save_titles(ahead)
        S.DATABASE.delete("andamento")
        R.do_change(t, {"temp": 1, "ep": 5}, None, S.now_iso())
        S.replace_all({**ahead, "titulos": [t]}, S.Covers(), "antes de restaurar")
        self.assertEqual((S.read()["titulos"][0]["ep"], S.progress_read()["dias"]), (5, {}))

    def test_o_arquivo_torto(self):
        raw = {"ate": "2099-01-01", "dias": {"2026-11-20": {"ep": {self.ANA: 2, self.BETO: True, "../x": 1, "t00000003": -1}, "pg": [1], "x": {}}, "2099-01-01": {"ep": {self.ANA: 1}},
                                             "ontem": {"ep": {self.ANA: 1}}, "2026-11-21": {"ep": {}}, "2026-11-22": 3}}
        self.assertEqual(S.progress_of_copy(raw), {"ate": "2026-11-24", "dias": {"2026-11-20": {"ep": {self.ANA: 2}}}})
        self.assertEqual([S.progress_of_copy(x) for x in (None, [], {}, {"dias": [1]})], [None] * 4)

    def test_o_andamento_que_nao_abre_fica_fora_da_copia(self):
        self.log(d2026_10_03=4)
        read = S.DATABASE.read
        with mock.patch.object(S.DATABASE, "read", lambda doc: read(doc) if doc != "andamento" else (_ for _ in ()).throw(ValueError("disco"))):
            copy = S.build_zip()
        S.replace_all(*S.read_package(copy), "antes de importar")
        self.assertEqual(self.days(), {"2026-10-03": 4})


class TestIndicators(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        ask_for(self.base, "POST", "/api/ajustes", {"correria": True})

    def use(self, args=None):
        st, r = ask_for(self.base, "POST", "/api/integracao/ferramentas", {"nome": "indicadores", "argumentos": args or {}},
                      hdr={"Authorization": "Bearer " + S.CORRERIA.key()})
        self.assertEqual(st, 200, r)
        return r["texto"]

    def test_indicadores(self):
        item_list = ask_for(self.base, "GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})[1]["ferramentas"]
        f = next(f for f in item_list if f["nome"] == "indicadores")
        self.assertFalse(f["grava"])
        self.assertIn("análise", f["descricao"])
        d = home()
        d["titulos"][0]["atualizado"] = "2026-09-01T10:00:00"
        d["ajustes"].update(quem=True, correria=True)
        S.save_titles(d)
        S.DATABASE.write("andamento", {"dias": {"2026-10-03": {"ep": {"tsumiu": 4}}, "2026-11-02": {"ep": {"t00000001": 2}, "pg": {"t00000004": 9}}}})
        with mock.patch.object(S, "people_list", return_value=PEOPLE_LIST):
            r = json.loads(self.use())
        self.assertEqual((r["app"], r["em"]), ("odisseia", "2026-11-24"))
        i = {x["id"]: x for x in r["itens"]}
        self.assertEqual(list(i), ["fila", "fila_mes", "em_andamento", "parados", "quero_velhos", "episodios_mes", "sem_plataforma"])
        self.assertEqual((i["fila"]["valor"], i["fila"]["detalhe"]), (1, "1 livro"))
        self.assertEqual((i["fila_mes"]["valor"], i["fila_mes"]["sinal"], i["fila_mes"]["detalhe"]), (0, "neutro", "1 entrou e 1 foi concluído"))
        self.assertEqual((i["parados"]["valor"], i["parados"]["sinal"], i["parados"]["detalhe"]), (0, "bom", "nada parado"), "o log diz que andou dia 2")
        self.assertEqual((i["episodios_mes"]["valor"], i["episodios_mes"]["detalhe"]), (2, "4 no mês passado"), "o de uma série que saiu da lista conta")
        self.assertEqual((i["sem_plataforma"]["valor"], i["sem_plataforma"]["sinal"]), (0, "bom"))
        self.assertEqual(r["mensal"][0]["mes"], "2026-03", "sem os meses antes do app")
        self.assertEqual(r["mensal"][-1], {"mes": "2026-11", "entraram": 1, "concluidos": 1, "episodios": 2, "paginas": 0, "parcial": True})
        self.assertEqual(r["pessoas"], {"Ana": {"fila": 0, "em_andamento": 1, "parados": 0, "feitas_30_dias": 1},
                                        "Beto": {"fila": 0, "em_andamento": 0, "parados": 0, "feitas_30_dias": 1}},
                         "0.58.0: o Cidade Sol, visto dia 20 pelos dois (o Jogo Coral, de abril, não conta)")
        self.assertNotIn("graficos", r)
        r = json.loads(self.use({"graficos": True}))
        self.assertEqual([g["id"] for g in r["graficos"]], ["fila", "parado", "idade", "episodios", "tipos", "generos_filme", "generos_serie", "generos_jogo", "quem_filme",
                                                                "quem_serie", "quem_jogo"],
                         "só os da tela Gráficos (as plataformas e as categorias ficam no Relatório; 0.78.0: os gêneros também aqui)")
        g = {x["id"]: x for x in r["graficos"]}
        self.assertEqual(g["fila"]["serie"][-1], {"mes": "2026-11", "entraram": 1, "concluidos": 1})
        self.assertIn("pergunta", g["idade"])
        self.assertEqual(g["tipos"]["serie"][1], {"nome": "Séries", "n": 1})
        # uma casa grande: pequeno (menos de 6 KB)
        d = S.read()
        d["titulos"] += [dict(d["titulos"][0], id=f"t{200 + k:08x}", nome=f"Série Inventada de Nome Comprido {k}") for k in range(300)]
        S.save_titles(d)
        with mock.patch.object(S, "people_list", return_value=PEOPLE_LIST):
            txt = self.use({"graficos": True})
        self.assertLess(len(txt.encode("utf-8")), 6000, len(txt))
        self.assertTrue(all(len(x["serie"]) <= 24 for x in json.loads(txt)["graficos"]))
        # sem guardar o que foi concluído e sem as séries: sem a fila do mês, sem os concluídos e sem os episódios
        ask_for(self.base, "POST", "/api/ajustes", {"historico": False, "tipos": {"serie": False}})
        r = json.loads(self.use({"graficos": True}))
        self.assertEqual([x["id"] for x in r["itens"]], ["fila", "em_andamento", "parados", "quero_velhos", "sem_plataforma"])
        self.assertNotIn("concluidos", r["mensal"][-1])
        self.assertNotIn("episodios", r["mensal"][-1])
        self.assertNotIn("fila", [g["id"] for g in r["graficos"]])
        with mock.patch.object(S, "people_list", return_value=PEOPLE_LIST):
            r = json.loads(self.use())
        self.assertNotIn("feitas_30_dias", r["pessoas"]["Ana"], "sem guardar o que foi concluído, sem o feito")
        item_list = ask_for(self.base, "GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + S.CORRERIA.key()})[1]["ferramentas"]
        desc = {f["nome"]: f["descricao"] for f in item_list}
        self.assertEqual([n for n in ("graficos", "indicadores") if S.re.search("conclu|visto|Jogado|Lido", desc[n])], [], "sem falar do que foi concluído")


class TestPages(unittest.TestCase):
    def test_paginas_lidas_no_pdf_e_nos_indicadores(self):
        """As páginas lidas por mês (os livros em Lendo): o gráfico de colunas no PDF, a série curta da Conversa e o mensal."""
        d = home()
        d["titulos"][3].update(pagina=60, paginas_mes={"2026-10": 20, "2026-11": 40}, atualizado="2026-11-20T10:00:00")
        r = REL.data(d, "tudo", "", PEOPLE_LIST, TODAY)
        self.assertEqual([(c["mes"], c["n"]) for c in g_of(r)["paginas"]["colunas"] if c["n"]], [("2026-10", 20), ("2026-11", 40)])
        t = pdf_text(REL.generate_pdf(r))
        self.assertIn("P\xe1ginas lidas por m\xeas", t)
        i = REL.indicators(d, PEOPLE_LIST, TODAY, None, True)
        self.assertEqual(next(g for g in i["graficos"] if g["id"] == "paginas")["serie"][-2:], [{"mes": "2026-10", "n": 20}, {"mes": "2026-11", "n": 40}])
        self.assertEqual([(m["mes"], m["paginas"]) for m in i["mensal"][-2:]], [("2026-10", 20), ("2026-11", 40)])
        self.assertEqual(next(x for x in i["itens"] if x["id"] == "em_andamento")["detalhe"], "1 série, 1 livro")


class TestMonthByMonth(unittest.TestCase):
    """O Episódios por mês e as Páginas lidas por mês com o sinal do último mês
    fechado contra o de antes, a frase de quando aparece no lugar do gráfico vazio e os Gráficos dentro do Relatório."""

    def test_episodios_por_mes(self):
        d = home()
        prog = {"dias": {"2026-09-10": {"ep": {"t00000001": 5}}, "2026-10-03": {"ep": {"t00000001": 2, "tsumiu": 1}}, "2026-11-02": {"ep": {"t00000001": 2}}}}
        g = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog))["episodios"]
        self.assertEqual((g["titulo"], g["icone"], g["total"], g["rel"]), ("Episódios por mês", "tv", 10, False))
        self.assertEqual([(c["mes"], c["n"]) for c in g["colunas"] if c["n"]], [("2026-09", 5), ("2026-10", 3), ("2026-11", 2)])
        self.assertEqual((g["frase"], g["sinal"]), ("Em outubro, 3 episódios: 2 a menos que no mês antes.", "ruim"), "novembro ainda não fechou")
        prog["dias"]["2026-10-20"] = {"ep": {"t00000001": 4}}
        g = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog))["episodios"]
        self.assertEqual((g["frase"], g["sinal"]), ("Em outubro, 7 episódios: 2 a mais que no mês antes.", "bom"))
        prog["dias"]["2026-10-20"] = {"ep": {"t00000001": 2}}
        g = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog))["episodios"]
        self.assertEqual((g["frase"], g["sinal"]), ("Em outubro, 5 episódios: o mesmo do mês antes.", "neutro"))
        # este mês só: sem o mês de antes para comparar, sem a frase
        g = g_of(REL.data(d, "mes", "", PEOPLE_LIST, TODAY, prog=prog))["episodios"]
        self.assertEqual(([c["mes"] for c in g["colunas"]], g.get("frase"), g["sinal"]), (["2026-11"], None, "neutro"))
        # nada marcado: a frase de quando aparece; num filme ou sem as séries, nem aparece
        g = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["episodios"]
        self.assertEqual(g["vazio"], "O gráfico aparece quando um episódio for marcado como visto.")
        self.assertNotIn("episodios", g_of(REL.data(d, "tudo", "filme", PEOPLE_LIST, TODAY, prog=prog)))
        d["ajustes"]["tipos"]["serie"] = False
        self.assertNotIn("episodios", g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog)))

    def test_so_os_dias_do_outro(self):
        """Com as datas escolhidas (o Outro), a coluna do mês que elas cortam conta só os dias delas, e só os meses inteiros entram na comparação."""
        d = home()
        d["titulos"][3].update(paginas_mes={"2026-10": 40, "2026-11": 100})
        prog = {"dias": {"2026-09-10": {"ep": {"t00000001": 5}}, "2026-10-03": {"ep": {"t00000001": 3}}, "2026-10-08": {"pg": {"t00000004": 28}},
                         "2026-10-20": {"pg": {"t00000004": 12, "tsumiu": 7}}, "2026-11-02": {"ep": {"t00000001": 2}}, "2026-11-20": {"ep": {"t00000001": 9}}}}
        view = lambda k, src, until: g_of(REL.data(d, "outro", "", PEOPLE_LIST, TODAY, prog=prog, src=src, until=until))[k]  # noqa: E731
        g = view("episodios", "2026-09-01", "2026-11-10")
        self.assertEqual([(c["mes"], c["n"]) for c in g["colunas"]], [("2026-09", 5), ("2026-10", 3), ("2026-11", 2)], "o do dia 20 fica fora")
        self.assertEqual((g["frase"], g["sinal"]), ("Em outubro, 3 episódios: 2 a menos que no mês antes.", "ruim"), "novembro não está inteiro")
        self.assertIsNone(view("episodios", "2026-09-05", "2026-11-10").get("frase"), "nem setembro: um mês inteiro só, sem com quem comparar")
        g = view("episodios", "2026-09-01", "2026-10-31")
        self.assertEqual(g["frase"], "Em outubro, 3 episódios: 2 a menos que no mês antes.", "outubro fechou e entra na comparação")
        self.assertEqual([(c["mes"], c["n"]) for c in view("paginas", "2026-10-10", "2026-11-24")["colunas"]], [("2026-10", 12), ("2026-11", 100)],
                         "outubro só do dia 10 em diante; novembro inteiro, até hoje")
        self.assertEqual(view("paginas", "2026-10-01", "2026-10-31")["total"], 40, "o mês inteiro é o guardado no livro")
        self.assertEqual(g_of(REL.data(d, "90d", "", PEOPLE_LIST, TODAY, prog=prog))["paginas"]["total"], 140, "nos outros períodos, os meses inteiros")

    def test_paginas_com_o_sinal(self):
        d = home()
        d["titulos"][3].update(paginas_mes={"2026-09": 10, "2026-10": 40}, atualizado="2026-11-20T10:00:00")
        g = g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["paginas"]
        self.assertEqual((g["titulo"], g["frase"], g["sinal"]), ("Páginas lidas por mês", "Em outubro, 40 páginas: 30 a mais que no mês antes.", "bom"))

    def test_o_vazio_no_pdf_no_texto_e_nos_indicadores(self):
        d = home()
        r = REL.data(d, "tudo", "", PEOPLE_LIST, TODAY)
        g = g_of(r)
        self.assertIn("vazio", g["episodios"])
        t = pdf_text(REL.generate_pdf(r))
        self.assertIn("Epis\xf3dios por m\xeas", t)
        self.assertIn("O gráfico aparece quando", t)
        self.assertNotIn("Episódios por mês", REL.text(r), "o vazio não vai para a IA")
        i = REL.indicators(d, PEOPLE_LIST, TODAY, None, True)
        self.assertNotIn("episodios", [x["id"] for x in i["graficos"]])
        # a fila sem nada no período: o vazio na tela, e o indicadores lê o mês sem colunas
        d["titulos"] = [t for t in d["titulos"] if t["criado"] < "2025-12" and (t["visto_em"] or "") < "2025-12"]
        i = REL.indicators(d, PEOPLE_LIST, TODAY, None, True)
        f = next(x for x in i["itens"] if x["id"] == "fila_mes")
        self.assertEqual((f["valor"], f["detalhe"]), (0, "0 entraram e 0 foram concluídos"))
        self.assertEqual(g_of(REL.data(d, "tudo", "", PEOPLE_LIST, TODAY))["fila"]["vazio"], REL.STILL_QUEUE)

    def test_os_graficos_estao_todos_no_relatorio(self):
        """Os Gráficos mostram os que não são só do Relatório; o Relatório mostra todos (a tela filtra pelo rel)."""
        d = home()
        d["ajustes"]["quem"] = True
        prog = {"dias": {"2026-10-03": {"ep": {"t00000001": 2}}}}
        r = REL.data(d, "tudo", "", PEOPLE_LIST, TODAY, prog=prog)
        charts = [g["k"] for g in r["graficos"] if not g["rel"]]
        self.assertTrue({"fila", "idade", "episodios", "tipos"} <= set(charts), charts)
        self.assertTrue(set(charts) < {g["k"] for g in r["graficos"]}, "o Relatório tem todos e mais os só dele")

