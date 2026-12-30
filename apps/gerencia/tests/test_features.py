"""Cada chave liga e desliga tudo o que é dela. O recursos do correria.json, a lista das ferramentas que segue as chaves, as Oportunidades com chave
própria (sem busca nenhuma quando desligadas) e o sensor do uso da IA que some com a IA desligada. Dados inventados."""
import json
import os
import unittest
import unittest.mock as mock

from tests.base import FakeServer, import_server

S = import_server()
from assistant import definitions_gerencia as definitions  # noqa: E402


class Replacing:
    """Troca variáveis do server.py durante um teste e devolve as de antes no fim."""

    def __init__(self, case_item, **do_change):
        self.before = {k: getattr(S, k) for k in do_change}
        for k, v in do_change.items():
            setattr(S, k, v)
        case_item.addCleanup(lambda: [setattr(S, k, v) for k, v in self.before.items()])


class _Everything200(dict):
    def get(self, k, default_value=None):
        return (200, {})


def home(**aj):
    d = S.empty()
    d["ajustes"].update(aj)
    return d


def write(case_item, d):
    S.save(d, version=False)
    case_item.addCleanup(lambda: S.save(S.empty(), version=False))


class TestFeatures(unittest.TestCase):
    def test_cada_recurso_segue_a_sua_chave(self):
        r = S.features(home())
        self.assertEqual(sorted(r), ["beneficios", "compras", "contas_do_ano", "dicas", "dividir", "email", "financiamentos", "fundos", "horas", "ia", "integracao", "openfinance", "oportunidades", "promocoes", "reembolsos"])
        self.assertEqual({k for k, v in r.items() if not v}, {"horas", "email", "compras", "financiamentos", "reembolsos", "dividir", "openfinance", "fundos", "contas_do_ano"}, "o e-mail, as compras do cartão, os bancos, a cota dos fundos, o Dividir gastos e o Salário por hora começam desligados")
        self.assertEqual({k for k, v in S.features(home(oportunidades=False)).items() if not v},
                         {"horas", "email", "compras", "financiamentos", "reembolsos", "dividir", "openfinance", "fundos", "contas_do_ano", "oportunidades", "promocoes"}, "as promoções vão junto com as oportunidades")
        self.assertEqual({k for k, v in S.features(home(ia=False)).items() if not v}, {"horas", "email", "compras", "financiamentos", "reembolsos", "dividir", "openfinance", "fundos", "contas_do_ano", "ia", "promocoes", "dicas"},
                         "as promoções e os planos anuais das dicas precisam da IA para ler as páginas")
        r = S.features(home(hora_on=True, email=True, dicas=False, integracao=False))
        self.assertEqual((r["horas"], r["email"], r["dicas"], r["integracao"], r["beneficios"]), (True, True, False, False, True))

    def test_a_casa_nova_comeca_sem_as_oportunidades(self):
        self.assertFalse(S.new_home()["ajustes"]["oportunidades"], "De início, o básico")
        self.assertTrue(S.normalize({"ajustes": {}})["ajustes"]["oportunidades"], "a casa que já usava fica como estava")

    def test_o_correria_json_diz_o_que_esta_ligado(self):
        write(self, home(correria=True, oportunidades=False))
        self.addCleanup(S.publish_to_correria)
        S.publish_to_correria(S.load())
        with open(os.path.join(S.SHARE_DIR, "correria.json"), encoding="utf-8") as f:
            rec = json.load(f)["recursos"]
        self.assertEqual((rec["oportunidades"], rec["promocoes"], rec["beneficios"]), (False, False, True))
        before = S.was_published(S.load())
        d = S.load()
        d["ajustes"]["oportunidades"] = True
        S.save(d, version=False)
        S.publish_if_changed(before, S.load())
        with open(os.path.join(S.SHARE_DIR, "correria.json"), encoding="utf-8") as f:
            self.assertTrue(json.load(f)["recursos"]["oportunidades"], "ligar de novo regrava o correria.json")


class TestToolList(unittest.TestCase):
    OF_FEATURE = ("horas", "lancar_horas", "apagar_horas", "nao_trabalhei", "dicas", "dispensar_dica", "oportunidades", "regra_remetente", "sensores_do_aviso_do_banco",
                  "faturas_do_email", "lancar_fatura_do_email", "ignorar_fatura_do_email", "ler_arquivo",
                  "identificar_beneficios", "procurar_beneficios", "acerto", "acertar")

    def names(self, **aj):
        return [f["nome"] for f in definitions.item_list(S.features(home(**aj)))]

    def check(self, **aj):
        f = next(x for x in definitions.item_list(S.features(home(**aj))) if x["nome"] == "conferir_agora")
        return f["entrada"]["properties"]["o_que"]["enum"], f["descricao"]

    def test_sem_os_recursos_vem_todas(self):
        self.assertEqual([f["nome"] for f in definitions.item_list()], [f["nome"] for f in definitions.TOOLS])

    def test_o_que_esta_desligado_sai_da_lista(self):
        everything = self.names(hora_on=True, email=True, compras=True, dividir=True)
        self.assertEqual([n for n in self.OF_FEATURE if n not in everything], [])
        without = self.names(dicas=False, oportunidades=False, ia=False)
        self.assertEqual([n for n in self.OF_FEATURE if n in without], [])
        for n in ("beneficios", "salario_por_hora", "beneficios_sozinho", "resumo", "indicadores"):
            self.assertIn(n, without, "o que liga a chave e o que não tem chave ficam")

    def test_o_banco_e_o_cartao_continuam_sem_a_ia(self):
        to_check = ["faturas_do_email", "lancar_fatura_do_email", "ignorar_fatura_do_email"]
        for on in ({"openfinance": True}, {"compras": True}):
            with self.subTest(on):
                names = self.names(ia=False, **on)
                self.assertEqual([n for n in to_check if n in names], to_check)
                self.assertNotIn("ler_arquivo", names, "o que precisa da IA continua fora")
                self.assertIn("gerencia_faturas_do_email", definitions.instructions(S.features(home(ia=False, **on))))
        self.assertEqual([n for n in to_check if n in self.names(ia=False, email=True)], [], "as faturas do e-mail são lidas pela IA")

    def test_o_extrato_chega_ao_correria_sem_a_ia(self):
        write(self, home(ia=False, openfinance=True))
        item = {"id": "b1", "estado": "conferir", "origem": "banco", "de": "Banco Azul", "em": "2026-11-20T10:00", "recebido_em": "2026-11-20",
                "resultado": {"lancamentos": [{"descricao": "Padaria", "valor": 18.5, "tipo": "despesa", "data": "2026-11-19"}]}}
        with mock.patch.object(S, "read_emails", return_value={"itens": [item]}):
            self.assertIn("Padaria", S.use_tool({"nome": "faturas_do_email", "argumentos": {}})["texto"])

    def test_o_acerto_so_para_quem_divide(self):
        self.assertEqual([n for n in ("acerto", "acertar") if n in self.names()], [])
        self.assertEqual([n for n in ("acerto", "acertar") if n in self.names(dividir=True)], ["acerto", "acertar"])

    def test_quem_guarda_para_as_contas_do_ano(self):
        d = home(ano_inv="i-cofre")
        self.assertFalse(S.features(d)["contas_do_ano"], "o investimento escolhido não existe mais")
        d["investimentos"] = [{"id": "i-cofre", "nome": "Cofre", "titular": "eu"}]
        self.assertTrue(S.features(d)["contas_do_ano"])
        self.assertIn("contas_do_ano", [f["nome"] for f in definitions.item_list({"contas_do_ano": False})], "quem ainda não guarda pergunta quanto guardar")

    def test_o_conferir_agora_so_oferece_o_que_esta_ligado(self):
        ops, desc = self.check(email=True)
        self.assertEqual(ops, ["dicas", "oportunidades", "promocoes", "cotacoes", "faturas"])
        self.assertEqual(desc, next(x for x in definitions.TOOLS if x["nome"] == "conferir_agora")["descricao"], "tudo ligado: o texto de antes")
        ops, desc = self.check(oportunidades=False)
        self.assertEqual(ops, ["dicas", "cotacoes"])
        self.assertIn("o_que dicas (os preços das assinaturas) ou cotacoes (os papéis da bolsa).", desc)
        ops, desc = self.check(ia=False)
        self.assertEqual(ops, ["cotacoes"])
        self.assertIn("o_que cotacoes (os papéis da bolsa). O resultado", desc)

    def test_as_instrucoes_sem_a_ia_nao_falam_das_faturas(self):
        self.assertIn("gerencia_faturas_do_email", definitions.instructions(S.features(home())))
        t = definitions.instructions(S.features(home(ia=False)))
        self.assertNotIn("faturas_do_email", t)
        self.assertIn("não se lança de novo. Antes de gravar", t)


class TestOpportunitiesDisabled(unittest.TestCase):
    def setUp(self):
        write(self, home(oportunidades=False, op_aviso=True))

    def test_nada_e_buscado(self):
        with mock.patch.object(S, "_check_opportunities") as oport, mock.patch.object(S, "_check_promos") as promos, \
                mock.patch.object(S, "oport_all") as every_one, mock.patch.object(S.urllib.request, "urlopen") as web:
            self.assertEqual(S.oport_state(S.load()), {"ligado": False})
            self.assertFalse(S.start_opportunities(force=True, manual=True, wait=True))
            self.assertFalse(S.start_promos(force=True, wait=True))
            self.assertEqual(S.promos_state(S.load()), {"ligado": False})
            self.assertFalse(S.promos_turn(S.load()))
            self.assertEqual(S.opportunity_inputs(S.load())["avaliadas"], [], "nem no relatório")
            self.assertNotIn("Oportunidades de investimento", S.chat_extras(S.load()), "nem na Conversa e nas rondas")
        for m in (oport, promos, every_one, web):
            m.assert_not_called()

    def test_o_correria_ouve_o_motivo(self):
        with self.assertRaises(ValueError) as e:
            S.use_tool({"nome": "oportunidades", "argumentos": {}})
        self.assertEqual(str(e.exception), S.OPPORT_DISABLED)
        self.assertIn("Mais › Configurações › Opções › Oportunidades", S.OPPORT_DISABLED)
        with self.assertRaises(ValueError) as e:
            S.check_now("oportunidades")
        self.assertEqual(str(e.exception), S.OPPORT_DISABLED)
        with self.assertRaises(ValueError):
            S.check_now("promocoes")

    def test_ligadas_buscam_como_antes(self):
        d = S.load()
        d["ajustes"]["oportunidades"] = True
        S.save(d, version=False)
        with mock.patch.object(S, "_check_opportunities") as oport:
            self.assertTrue(S.start_opportunities(force=True, manual=True, wait=True))
        S._oport_checking.clear()
        oport.assert_called_once()


class TestSensorForAIUsage(unittest.TestCase):
    def setUp(self):
        self.ha = FakeServer({})
        self.ha.route_list = _Everything200()
        self.addCleanup(self.ha.close)
        Replacing(self, TOKEN="t", HA_API=self.ha.url, IA_MOCK=False)
        p = mock.patch.object(S, "publish_sensors_async")  # só o sensor do uso da IA, sem os outros que o salvar publica
        p.start()
        self.addCleanup(p.stop)
        S._sensor_of_usage["apagado"] = None

    def requests(self, method):
        return [x for x in self.ha.requests if x[0] == method and x[1] == "/states/" + S.SENSOR_OF_USAGE]

    def test_a_ia_desligada_tira_o_sensor(self):
        write(self, home(sensores=True, ia=False))
        S.publish_usage_of_sensor()
        S.publish_usage_of_sensor()
        self.assertEqual(len(self.requests("DELETE")), 1, "apaga uma vez, não a cada 15 minutos")
        self.assertEqual(self.requests("POST"), [])
        d = S.load()
        d["ajustes"]["ia"] = True
        S.save(d, version=False)
        S.publish_usage_of_sensor()
        self.assertEqual(len(self.requests("POST")), 1, "ligada de novo, volta")
        self.assertFalse(S._sensor_of_usage["apagado"])

    def test_sem_os_sensores_nao_mexe(self):
        write(self, home(sensores=False, ia=False))
        S.publish_usage_of_sensor()
        self.assertEqual(self.ha.requests, [])


if __name__ == "__main__":
    unittest.main()
