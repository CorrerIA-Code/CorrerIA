"""O teste grátis que acaba: o fixo com o `gratis`, o aviso no celular e nos outros apps e as ferramentas do CorrerIA. Nomes, valores e endereços
inventados."""
import copy
import os
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import importar_servidor
S = importar_servidor()
from services import calc  # noqa: E402
from ai import chat  # noqa: E402
from ai import ferramentas_gerencia as F  # noqa: E402
from services import gratis as G  # noqa: E402
from integrations import integracao as I  # noqa: E402
from services import vencimentos as V  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

HOJE = date(2026, 11, 2)


def teste(nome="Lume Vídeo", dia="2026-11-05", valor=29.9, link="https://lume.exemplo/cancelar", **k):
    return {"id": "r-" + nome.lower().replace(" ", "-"), "tipo": "despesa", "descricao": nome, "valor": valor, "categoria": "", "conta": "", "cartao": False, "obs": "",
            "dia": int(dia[8:]), "inicio": dia[:7], "fim": None, "gratis": {"link": link}, **k}


def casa(*fixos, **aj):
    d = S.normalizar({"recorrencias": copy.deepcopy(list(fixos))})
    d["ajustes"].update({"conta_aviso": True, "conta_aviso_para": ["person.ana"]}, **aj)
    return d


class Gratis(unittest.TestCase):
    def test_o_link(self):
        self.assertEqual([G.link(x) for x in ("lume.exemplo/sair", "https://lume.exemplo", "nada", None, "javascript://x", "https://" + "a" * 500)],
                         ["https://lume.exemplo/sair", "https://lume.exemplo", "", "", "", ""])

    def test_de_tres_dias_antes_ate_uma_semana_depois(self):
        dias = lambda dia: [x["faltam"] for x in G.abertos(casa(teste(dia=dia)), HOJE)]  # noqa: E731
        self.assertEqual([dias(x) for x in ("2026-11-06", "2026-11-05", "2026-11-02", "2026-10-26", "2026-10-25")], [[], [3], [0], [-7], []])
        x = G.abertos(casa(teste(freq="anual")), HOJE)[0]
        self.assertEqual((x["nome"], x["valor"], x["cada"], x["dia"], x["link"]), ("Lume Vídeo", 29.9, "todo ano", date(2026, 11, 5), "https://lume.exemplo/cancelar"))
        fora = [teste("A", fim="2026-10"), teste("B", tipo="receita"), teste("C", inicio="x"), {k: v for k, v in teste("D").items() if k != "gratis"}, teste("E", gratis=True)]
        self.assertEqual(G.abertos({"recorrencias": fora}, HOJE), [])
        self.assertEqual([G.quando(n) for n in (-1, 0, 1, 3)], ["acabou", "acaba hoje", "acaba amanhã", "acaba em 3 dias"])

    def test_nos_outros_apps(self):
        av = I.avisos(casa(teste(), teste("Aurora Som", "2026-11-01", 10)), hoje=HOJE)
        self.assertEqual([(a["id"], a["tipo"], a["titulo"], a["texto"], a["valor"], a["caminho"]) for a in av],
                         [("teste:r-aurora-som", "venceu", "O teste grátis acabou", "Aurora Som. Cancele ou diga que vai ficar", 10, "/agora"),
                          ("teste:r-lume-vídeo", "vence", "O teste grátis acaba em 3 dias", "Lume Vídeo. Cancele ou diga que vai ficar", 29.9, "/agora")])

    def test_o_aviso_no_celular(self):
        d, mandados = casa(teste()), []
        if os.path.exists(S.VENCE_ARQ):
            os.remove(S.VENCE_ARQ)
        self.addCleanup(lambda: os.path.exists(S.VENCE_ARQ) and os.remove(S.VENCE_ARQ))
        with mock.patch.object(S, "_celulares_de", return_value=["mobile_app_ana"]), \
                mock.patch.object(S.AVISOS, "enviar", side_effect=lambda alvos, texto, tag, **k: mandados.append((tag, k["caminho"], texto["title"], texto["message"])) or 1):
            for dia in range(1, 8):
                for hora in (8, 9, 15):
                    S.vence_vez(d, datetime(2026, 11, dia, hora))
        t = [x for x in mandados if x[0] == "gerencia-testes"]
        self.assertEqual([x[3] for x in mandados if x[0] != "gerencia-testes"], ["Atrasada desde 05/11: Lume Vídeo, " + calc.fmt_brl(29.9)],
                         "nas contas, só depois de vencer sem pagar")
        msg = "{}: Lume Vídeo. Depois, " + calc.fmt_brl(29.9) + " todo mês"
        self.assertEqual(t, [("gerencia-testes", "/agora", "⏳ Teste grátis que acaba", msg.format("Qui, 05/11")), ("gerencia-testes", "/agora", "⏳ Teste grátis que acaba", msg.format("Amanhã"))],
                         "três dias antes e na véspera")
        self.assertIsNone(V.o_que_avisar("testes", casa(), HOJE))
        self.assertTrue(V.o_que_avisar("testes", casa(teste(dia="2026-11-02")), HOJE)[0]["message"].startswith("Hoje: "), "sem o da véspera, no dia")
        d["ajustes"]["conta_aviso"] = False
        with mock.patch.object(S.AVISOS, "enviar") as e:
            S.vence_vez(d, datetime(2026, 11, 4, 10))
        e.assert_not_called()

    def test_pelo_correria(self):
        d, faz = casa(), lambda nome, **a: F.chamar(nome, a, d, HOJE)  # noqa: E731
        t = faz("novo_fixo", tipo="despesa", descricao="Lume Vídeo", valor=29.9, data="2026-11-05", teste_gratis=True, link_para_cancelar="lume.exemplo/sair")[0]
        self.assertIn("Teste grátis cadastrado: Lume Vídeo, até 05/11", t)
        r = d["recorrencias"][0]
        self.assertEqual(r["gratis"], {"link": "https://lume.exemplo/sair"})
        self.assertIn('"teste_gratis_ate":"2026-11-05"', faz("cadastros")[0])
        self.assertIn("em teste grátis até 05/11/2026", chat.resumo(d, HOJE))
        for a, frase in (({"teste_gratis": True, "link_para_cancelar": "nada"}, "endereço da página"),):
            with self.assertRaisesRegex(definitions.ErroFerramenta, frase):
                faz("editar_fixo", id=r["id"], **a)
        self.assertIn("teste grátis", faz("editar_fixo", id=r["id"], teste_gratis=True)[0])
        self.assertEqual(r["gratis"], {"link": "https://lume.exemplo/sair"}, "sem o link, fica o de antes")
        self.assertIn("não é mais teste grátis", faz("editar_fixo", id=r["id"], teste_gratis=False)[0])
        self.assertNotIn("gratis", r)
        for a, frase in (({"tipo": "receita", "data": "2026-11-05"}, "só num gasto"), ({"tipo": "despesa", "data": "2026-11-01"}, "de hoje em diante")):
            with self.assertRaisesRegex(definitions.ErroFerramenta, frase):
                faz("novo_fixo", descricao="X", valor=1, teste_gratis=True, **a)
        faz("novo_fixo", tipo="despesa", descricao="Aurora Som", valor=10, data="2026-12-05", teste_gratis=True)
        faz("encerrar_fixo", id="Aurora Som")
        self.assertEqual([x["descricao"] for x in d["recorrencias"]], ["Lume Vídeo"], "cancelei")


if __name__ == "__main__":
    unittest.main()
