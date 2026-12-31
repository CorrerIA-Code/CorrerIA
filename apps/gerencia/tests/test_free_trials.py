"""O teste grátis que acaba: o fixo com o `gratis`, o aviso no celular e nos outros apps e as ferramentas do CorrerIA. Nomes, valores e endereços
inventados."""
import copy
import os
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import import_server
S = import_server()
from services import calc  # noqa: E402
from ai import chat  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from services import free_trials as G  # noqa: E402
from integrations import shared_data as I  # noqa: E402
from services import due_notices as V  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 2)


def teste(name="Lume Vídeo", day="2026-11-05", value=29.9, link="https://lume.exemplo/cancelar", **k):
    return {"id": "r-" + name.lower().replace(" ", "-"), "tipo": "despesa", "descricao": name, "valor": value, "categoria": "", "conta": "", "cartao": False, "obs": "",
            "dia": int(day[8:]), "inicio": day[:7], "fim": None, "gratis": {"link": link}, **k}


def home(*recurrings, **aj):
    d = S.normalize({"recorrencias": copy.deepcopy(list(recurrings))})
    d["ajustes"].update({"conta_aviso": True, "conta_aviso_para": ["person.ana"]}, **aj)
    return d


class Free(unittest.TestCase):
    def test_o_link(self):
        self.assertEqual([G.link(x) for x in ("lume.exemplo/sair", "https://lume.exemplo", "nada", None, "javascript://x", "https://" + "a" * 500)],
                         ["https://lume.exemplo/sair", "https://lume.exemplo", "", "", "", ""])

    def test_quantos_dias_antes_quem_escolhe_e_a_casa(self):
        d = home(teste(day="2026-11-09"), teste_dias=7)
        self.assertEqual([x["faltam"] for x in G.open_items(d, TODAY)], [7], "quem viaja quer saber antes")
        self.assertEqual(G.open_items(home(teste(day="2026-11-09"), teste_dias=99), TODAY), [], "um número fora da faixa vale o de início")
        self.assertIn("O teste grátis", str(I.notices(d, today=TODAY)))

    def test_de_tres_dias_antes_ate_uma_semana_depois(self):
        days = lambda day: [x["faltam"] for x in G.open_items(home(teste(day=day)), TODAY)]  # noqa: E731
        self.assertEqual([days(x) for x in ("2026-11-06", "2026-11-05", "2026-11-02", "2026-10-26", "2026-10-25")], [[], [3], [0], [-7], []])
        x = G.open_items(home(teste(freq="anual")), TODAY)[0]
        self.assertEqual((x["nome"], x["valor"], x["cada"], x["dia"], x["link"]), ("Lume Vídeo", 29.9, "todo ano", date(2026, 11, 5), "https://lume.exemplo/cancelar"))
        outside = [teste("A", fim="2026-10"), teste("B", tipo="receita"), teste("C", inicio="x"), {k: v for k, v in teste("D").items() if k != "gratis"}, teste("E", gratis=True)]
        self.assertEqual(G.open_items({"recorrencias": outside}, TODAY), [])
        self.assertEqual([G.when(n) for n in (-1, 0, 1, 3)], ["acabou", "acaba hoje", "acaba amanhã", "acaba em 3 dias"])

    def test_nos_outros_apps(self):
        av = I.notices(home(teste(), teste("Aurora Som", "2026-11-01", 10)), today=TODAY)
        self.assertEqual([(a["id"], a["tipo"], a["titulo"], a["texto"], a["valor"], a["caminho"]) for a in av],
                         [("teste:r-aurora-som", "venceu", "O teste grátis acabou", "Aurora Som. Cancele ou diga que vai ficar", 10, "/agora"),
                          ("teste:r-lume-vídeo", "vence", "O teste grátis acaba em 3 dias", "Lume Vídeo. Cancele ou diga que vai ficar", 29.9, "/agora")])

    def test_o_aviso_no_celular(self):
        d, sent_items = home(teste()), []
        if os.path.exists(S.DUE_PATH):
            os.remove(S.DUE_PATH)
        self.addCleanup(lambda: os.path.exists(S.DUE_PATH) and os.remove(S.DUE_PATH))
        with mock.patch.object(S, "_phones_of", return_value=["mobile_app_ana"]), \
                mock.patch.object(S.TIP_NOTICES, "submit", side_effect=lambda targets, text, tag, **k: sent_items.append((tag, k["full_path"], text["title"], text["message"])) or 1):
            for day in range(1, 8):
                for time in (8, 9, 15):
                    S.due_time(d, datetime(2026, 11, day, time))
        t = [x for x in sent_items if x[0] == "gerencia-testes"]
        self.assertEqual([x[3] for x in sent_items if x[0] != "gerencia-testes"], ["Atrasada desde 05/11: Lume Vídeo, " + calc.fmt_brl(29.9)],
                         "nas contas, só depois de vencer sem pagar")
        msg = "{}: Lume Vídeo. Depois, " + calc.fmt_brl(29.9) + " todo mês"
        self.assertEqual(t, [("gerencia-testes", "/agora", "⏳ Teste grátis que acaba", msg.format("Qui, 05/11")), ("gerencia-testes", "/agora", "⏳ Teste grátis que acaba", msg.format("Amanhã"))],
                         "três dias antes e na véspera")
        self.assertIsNone(V.what_to_notify("testes", home(), TODAY))
        self.assertTrue(V.what_to_notify("testes", home(teste(day="2026-11-02")), TODAY)[0]["message"].startswith("Hoje: "), "sem o da véspera, no dia")
        d["ajustes"]["conta_aviso"] = False
        with mock.patch.object(S.TIP_NOTICES, "submit") as e:
            S.due_time(d, datetime(2026, 11, 4, 10))
        e.assert_not_called()

    def test_pelo_correria(self):
        d, does = home(), lambda name, **a: F.call_fn(name, a, d, TODAY)  # noqa: E731
        t = does("novo_fixo", tipo="despesa", descricao="Lume Vídeo", valor=29.9, data="2026-11-05", teste_gratis=True, link_para_cancelar="lume.exemplo/sair")[0]
        self.assertIn("Teste grátis cadastrado: Lume Vídeo, até 05/11", t)
        r = d["recorrencias"][0]
        self.assertEqual(r["gratis"], {"link": "https://lume.exemplo/sair"})
        self.assertIn('"teste_gratis_ate":"2026-11-05"', does("cadastros")[0])
        self.assertIn("em teste grátis até 05/11/2026", chat.summary(d, TODAY))
        for a, sentence in (({"teste_gratis": True, "link_para_cancelar": "nada"}, "endereço da página"),):
            with self.assertRaisesRegex(definitions.ToolError, sentence):
                does("editar_fixo", id=r["id"], **a)
        self.assertIn("teste grátis", does("editar_fixo", id=r["id"], teste_gratis=True)[0])
        self.assertEqual(r["gratis"], {"link": "https://lume.exemplo/sair"}, "sem o link, fica o de antes")
        self.assertIn("não é mais teste grátis", does("editar_fixo", id=r["id"], teste_gratis=False)[0])
        self.assertNotIn("gratis", r)
        for a, sentence in (({"tipo": "receita", "data": "2026-11-05"}, "só num gasto"), ({"tipo": "despesa", "data": "2026-11-01"}, "de hoje em diante")):
            with self.assertRaisesRegex(definitions.ToolError, sentence):
                does("novo_fixo", descricao="X", valor=1, teste_gratis=True, **a)
        does("novo_fixo", tipo="despesa", descricao="Aurora Som", valor=10, data="2026-12-05", teste_gratis=True)
        does("encerrar_fixo", id="Aurora Som")
        self.assertEqual([x["descricao"] for x in d["recorrencias"]], ["Lume Vídeo"], "cancelei")


if __name__ == "__main__":
    unittest.main()
