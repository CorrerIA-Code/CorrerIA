"""A correção urgente do Home Assistant. As duas listas oficiais têm o formato das de verdade, com falhas inventadas; a internet, o relógio e o Home
Assistant são de mentira. Casa inventada (Ana, Beto, Davi)."""
import io
import json
import os
import unittest
from datetime import datetime, timezone
import unittest.mock as mock

from tests.base import pasta_temp, QUADRO
from tests.test_rounds import Base, S

A, Q = S.ha_alerts, QUADRO
MEIO_DIA = datetime(2026, 12, 26, 12, 0)


def alerta(corrigido="2026.12.2", pacotes=("homeassistant",), titulo="Update Home Assistant Core to address example vulnerabilities", **ha):
    return {"id": "exemplo", "title": titulo, "created": "2026-12-11T00:06:59.000Z", "integrations": [{"package": p} for p in pacotes],
            "homeassistant": {"package": "homeassistant", **({"resolved_in_version": corrigido, "max": corrigido} if corrigido else {}), **ha},
            "filename": "exemplo.markdown", "alert_url": "https://alerts.exemplo/alerts/exemplo/"}


def falha(vulneravel="< 2026.6.0", corrigidas="2026.6.0", nome="Home Assistant Core", onde="", gravidade="high", **mais):
    return {"ghsa_id": "GHSA-exem-plo0-0000", "severity": gravidade, "state": "published", "withdrawn_at": None, "summary": "Exemplo",
            "vulnerabilities": [{"package": {"ecosystem": onde, "name": nome}, "vulnerable_version_range": vulneravel, "patched_versions": corrigidas}], **mais}


class Versoes(unittest.TestCase):
    def test_a_ordem(self):
        ordem = ["2025.12.9", "2026.1.0b2", "2026.1.0", "2026.1.3", "2026.2.0.dev20260101", "2026.2.0", "2026.12.2"]
        self.assertEqual(sorted(reversed(ordem), key=A.versao), ordem)
        self.assertEqual(A.versao("2026.01"), A.versao("2026.1.0"))
        for x in (None, "", "17.1", "N/A", "September 5, 2023"):
            self.assertIsNone(A.versao(x))

    def test_as_faixas_escritas_a_mao(self):
        for vulneravel, corrigidas, espera in (
                ("< 2026.6.0", "2026.6.0", ("", "2026.6.0")), ("<2026.3.2", "2026.3.2", ("", "2026.3.2")), ("≤ 2026.5.2", "2026.5.3", ("", "2026.5.3")),
                ("2025.02 to 2026.01", "2026.01", ("2025.2.0", "2026.1.0")), ("2025.1.0 to 2025.10.1", "2025.10.2 and newer", ("2025.1.0", "2025.10.2")),
                ("2025.1.4<", ">2026.06", ("2025.1.4", "2026.6.1")), (">= 2026.1.0, < 2026.4.1", ">= 2026.4.1", ("2026.1.0", "2026.4.1")),
                ("> 2026.1.0", "2026.4.1", ("2026.1.0", "2026.4.1")), ("", "2026.4.1", ("", "2026.4.1"))):
            with self.subTest(vulneravel=vulneravel):
                de, ate = A.faixa(vulneravel, corrigidas)
                self.assertEqual((A.por_extenso(de) if de else "", A.por_extenso(ate)), espera)
        for corrigidas in ("N/A", "", None, "17.2", "September 5, 2023"):
            self.assertIsNone(A.faixa("< 2026.6.0", corrigidas), "sem a versão que corrige, não há o que atualizar")


class Listas(unittest.TestCase):
    def test_so_os_alertas_do_proprio_home_assistant(self):
        self.assertEqual(A.dos_alertas([alerta(), alerta(pacotes=("nuvem_exemplo",)), alerta(corrigido=None), {"homeassistant": 1, "integrations": [1]}, "x"]),
                         [{"de": "", "corrigido": "2026.12.2", "seguranca": True}])
        self.assertEqual(A.dos_alertas([alerta("2026.8.1", titulo="Database problem", affected_from_version="2026.8.0")]), [{"de": "2026.8.0", "corrigido": "2026.8.1", "seguranca": False}])
        self.assertEqual(A.dos_alertas({"mudou": 1}), [])

    def test_so_as_falhas_graves_do_core(self):
        ficam = [falha(), falha(nome="homeassistant", onde="pip"), falha(nome="", onde="Home Assistant Core"), falha(gravidade="critical")]
        self.assertEqual(len(A.das_falhas(ficam)), 4)
        for fora in (falha(gravidade="medium"), falha(gravidade="low"), falha(state="withdrawn"), falha(withdrawn_at="2026-01-01T00:00:00Z"), falha(nome="Home Assistant Companion app", onde="android"),
                     falha(nome="Home Assistant Supervisor", corrigidas="2026.03.2"), falha(nome="Home Assistant Operating System"), falha(nome="Home Assistant", onde="ios"), falha(corrigidas="N/A"),
                     falha(vulnerabilities=[None, {"package": None}]), falha(vulnerabilities=None), "x"):
            self.assertEqual(A.das_falhas([fora]), [], fora)
        self.assertEqual(A.das_falhas({"message": "API rate limit exceeded"}), [])

    def test_the_names_come_from_the_address(self):
        self.assertEqual(A.core_names(), {"homeassistant", "homeassistantcore"})
        data = {**S.tables.OTHERS.data("service-addresses"), "ha_advisories": "https://api.github.com/repos/home-assistant/nucleo/security-advisories"}
        S.tables.check_services(data)
        with mock.patch.object(S.tables, "address", data.get):
            self.assertEqual(len(A.das_falhas([falha(nome="Home Assistant Nucleo"), falha(nome="Home Assistant Core")])), 1)
        for bad in ("https://api.github.com/repos/outra-pessoa/core/security-advisories", "http://api.github.com/repos/home-assistant/core/security-advisories", "https://api.github.com/repos/home-assistant/core",
                    "https://exemplo.org/repos/home-assistant/core/security-advisories"):
            with self.subTest(bad), self.assertRaises(ValueError):
                S.tables.check_services({**data, "ha_advisories": bad})
        with self.assertRaises(ValueError):
            S.tables.check_services({**data, "ha_alerts": "https://alertas.exemplo.org/alerts.json"})

    def test_o_que_atinge_a_casa(self):
        itens = A.dos_alertas([alerta()]) + A.das_falhas([falha("2025.1.0 to 2025.10.1", "2025.10.2"), falha()])
        self.assertIsNone(A.atinge("2026.12.2", itens), "já atualizada")
        self.assertEqual(A.atinge("2026.12.2b1", itens)["corrigido"], "2026.12.2", "a de teste vem antes da final")
        self.assertEqual(A.atinge("2025.10.0", itens), {"corrigido": "2026.12.2", "seguranca": True}, "a que resolve todas")
        self.assertEqual(A.atinge("2024.5.0", itens[1:]), {"corrigido": "2026.6.0", "seguranca": True}, "antes do começo de uma delas")
        self.assertIsNone(A.atinge(None, itens), "sem saber a versão da casa")
        self.assertIsNone(A.atinge("2024.5.0", itens[1:2]))

    def test_a_frase(self):
        self.assertEqual(A.frase({"corrigido": "2026.12.2", "seguranca": True}), "A 2026.12.2 corrige uma falha de segurança grave da versão da casa.")
        self.assertEqual(A.frase({"corrigido": "2026.8.1", "seguranca": False}), "A 2026.8.1 corrige um problema grave da versão da casa.")

    def test_o_pedido_nao_leva_nada_da_casa(self):
        pedidos = []

        def abrir(req, timeout):
            pedidos.append((req.full_url, dict(req.header_items()), req.data))
            return io.BytesIO(b"[]")
        with mock.patch.object(A.urllib.request, "urlopen", abrir):
            self.assertEqual([A.baixar(A.address(k)) for k in A.LISTAS], [[], []])
        self.assertEqual([p[0] for p in pedidos], ["https://alerts.home-assistant.io/alerts.json", "https://api.github.com/repos/home-assistant/core/security-advisories?state=published&per_page=100"])
        self.assertTrue(all(p[1:] == ({"Accept": "application/json", "User-agent": "Mozilla/5.0"}, None) for p in pedidos), pedidos)


class Guardadas(unittest.TestCase):
    def setUp(self):
        self.arq = os.path.join(pasta_temp(self), "alertas_ha.json")
        self.site = {"alertas": [alerta()], "falhas": [falha()]}
        self.lidas, self.log, self.t, self.hora = [], [], 1_000_000.0, MEIO_DIA
        self.a = self.nova()

    def nova(self):
        return A.Alertas(self.arq, lambda *a: self.log.append(" ".join(map(str, a))), self.baixar, lambda: self.t, lambda: self.hora)

    def baixar(self, url):
        k = next(k for k in A.LISTAS if A.address(k) == url)
        self.lidas.append(k)
        if isinstance(self.site[k], Exception):
            raise self.site[k]
        return self.site[k]

    def test_uma_vez_por_dia(self):
        self.assertIsNone(self.a.para("2026.12.1"), "nada lido ainda")
        self.a.conferir()
        self.a.conferir()
        self.assertEqual(self.lidas, ["alertas", "falhas"])
        self.a = self.nova()  # o app reiniciou
        self.a.conferir()
        self.assertEqual(len(self.lidas), 2, "guardadas no arquivo")
        self.assertEqual(self.a.para("2026.12.1"), {"corrigido": "2026.12.2", "seguranca": True})
        self.t += A.DIA_SEG
        self.site["alertas"] = []
        self.a.conferir()
        self.assertEqual(len(self.lidas), 4)
        self.assertIsNone(self.a.para("2026.12.1"), "o alerta saiu da lista")
        self.t -= 10 * A.DIA_SEG
        self.a.conferir()
        self.assertEqual(len(self.lidas), 6, "o relógio voltou: lê de novo")

    def test_sem_internet(self):
        self.site["falhas"] = OSError("sem rede")
        self.a.conferir()
        self.a.conferir()
        self.assertEqual(self.lidas, ["alertas", "falhas", "falhas"], "a que veio espera um dia; a outra, a próxima hora")
        self.assertEqual(self.log, ["Correção urgente do Home Assistant: não consegui ler a lista de falhas: sem rede"], "no registro, uma vez")
        self.assertEqual(self.a.para("2026.12.1")["corrigido"], "2026.12.2")
        self.site.update(alertas=OSError(), falhas={"message": "API rate limit exceeded"})
        self.t += A.DIA_SEG
        self.a.conferir()
        self.assertEqual(self.a.para("2026.12.1")["corrigido"], "2026.12.2", "vale o que já se sabia")
        self.site.update(alertas=[], falhas=[falha()])
        self.a.conferir()
        self.assertEqual(self.a.para("2026.5.0")["corrigido"], "2026.6.0")

    def test_days_without_reading(self):
        self.site["falhas"] = OSError("sem rede")
        self.a.conferir()
        self.t += (A.STALE_DAYS - 1) * A.DIA_SEG
        self.a.conferir()
        self.assertEqual(self.a.stale_since(), "", "um dia ou dois fora do ar não preocupam ninguém")
        self.t += A.DIA_SEG
        self.assertEqual(self.nova().stale_since(), datetime.fromtimestamp(1_000_000).strftime("%Y-%m-%d"), "o app reiniciou, e o primeiro dia continua")
        self.site["falhas"] = [falha()]
        self.a.conferir()
        self.assertEqual(self.a.stale_since(), "", "voltou")

    def test_a_list_with_another_shape_is_not_read(self):
        self.site["alertas"] = [{"titulo": "Exemplo", "integracoes": []}]
        self.a.conferir()
        self.assertIn("a lista mudou de formato", self.log[0])
        self.site["alertas"] = []
        self.a.conferir()
        self.assertEqual(self.a._ler()["alertas_sem_ler_desde"], 0, "nenhum alerta hoje é uma resposta boa")

    def test_o_arquivo_estragado(self):
        for d in ("não é json", json.dumps([1]), json.dumps({"alertas": 3, "falhas": [1, {"corrigido": "x"}, {"corrigido": "2026.1.0", "de": "y"}], "alertas_em": True, "avisado": "z"})):
            with open(self.arq, "w", encoding="utf-8") as f:
                f.write(d)
            self.assertIsNone(self.a.para("2020.1.0"))
            self.assertEqual(self.a._ler()["alertas_em"], 0)
        with mock.patch.object(A.C, "_gravar_json", side_effect=OSError("disco cheio")):
            self.a.conferir()
        self.assertIn("disco cheio", self.log[-1])

    def test_o_mesmo_avisa_uma_vez_so(self):
        foram, u = [], {"corrigido": "2026.12.2", "seguranca": True}
        manda = lambda: foram.append(1) or True  # noqa: E731
        self.assertFalse(self.a.avisar(None, manda))
        self.hora = MEIO_DIA.replace(hour=3)
        self.assertFalse(self.a.avisar(u, manda), "de madrugada, espera")
        self.hora = MEIO_DIA
        self.assertFalse(self.a.avisar(u, lambda: False), "nenhum celular recebeu: tenta de novo")
        self.assertTrue(self.a.avisar(u, manda))
        self.assertFalse(self.a.avisar(u, manda))
        self.assertFalse(self.nova().avisar({"corrigido": "2026.6.0", "seguranca": True}, manda), "a que ele já mandou resolve essa também")
        self.assertTrue(self.a.avisar({"corrigido": "2027.1.1", "seguranca": True}, manda), "uma correção nova")
        self.assertEqual(len(foram), 2)
        self.a.conferir()
        self.assertEqual(self.a._ler()["avisado"], "2027.1.1", "ler as listas não esquece")


class NoServidor(Base):
    GENTE = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]},
             {"id": "person.carla", "nome": "Carla", "usuario": "u-carla", "celulares": []}, {"id": "person.davi", "nome": "Davi", "usuario": "", "celulares": ["mobile_app_davi"]}]
    LOGINS = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "group_ids": ["system-users"]}, {"id": "u-carla", "group_ids": ["system-admin"]}]
    CASA_EM_DIA = {"ligado": True, "listas": [{"id": "c1", "nome": "Casa em dia", "pronta": "casa_em_dia", "bloco": "esq_meio", "ligada": True}]}

    def setUp(self):
        super().setUp()
        self.idos, self.lidas, self.versao, self.logins = [], [], "2026.12.1", self.LOGINS
        arq = os.path.join(pasta_temp(self), "alertas_ha.json")

        def baixar(url):
            self.lidas.append(url)
            return [alerta()] if "alerts" in url else [falha()]

        def ha_get(caminho):
            if isinstance(self.versao, Exception):
                raise self.versao
            return {"version": self.versao} if caminho == "/config" else []

        def comando(url, token, cmd, timeout=10):
            if isinstance(self.logins, Exception):
                raise self.logins
            return self.logins if cmd["type"] == "config/auth/list" else {}
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "ALERTAS_HA", A.Alertas(arq, S.log, baixar, agora=lambda: MEIO_DIA)), mock.patch.object(S, "ha_get", ha_get),
                  mock.patch.object(S.ws_ha, "perguntar", comando), mock.patch.object(S, "pessoas_com_celular", lambda forcar=False: self.GENTE), mock.patch.object(S, "atalho", lambda: "/app/abc_correria"), mock.patch.object(S, "assist_expostos", lambda: None),
                  mock.patch.object(S, "ha_post", lambda c, corpo, *a: self.idos.append((c, corpo)))):
            p.start()
            self.addCleanup(p.stop)
        S._versao_ha.update(t=0.0, v="")
        self.addCleanup(S._versao_ha.update, t=0.0, v="")

    def test_desligado_nao_sai_para_a_internet(self):
        self.assertIs(S.ler_config()["urgente_aviso"], False, "de início, desligado")
        S.gravar_config({"quadros_on": True, "quadro": {"listas": [dict(self.CASA_EM_DIA["listas"][0], ligada=False)]}})
        S.conferir_urgente()
        S.gravar_config({"quadros_on": False, "quadro": self.CASA_EM_DIA})
        S.conferir_urgente()
        with mock.patch.object(S, "TOKEN", ""):
            S.gravar_config({"urgente_aviso": True})
            S.conferir_urgente()
            self.assertIsNone(S.correcao_urgente())
        self.assertEqual((self.lidas, self.idos), ([], []))

    def test_so_com_o_quadro_mostra_sem_avisar(self):
        S.gravar_config({"quadros_on": True, "quadro": self.CASA_EM_DIA})
        S.conferir_urgente()
        self.assertEqual((len(self.lidas), self.idos), (2, []))
        self.assertEqual(S._leituras_do_quadro(lambda *p: "casa_em_dia" in p)["casa:urgente"], {"corrigido": "2026.12.2", "seguranca": True})
        self.assertIn("Atualize o Home Assistant hoje. A 2026.12.2 corrige uma falha de segurança grave da versão da casa.", S.CASA.manutencao())
        self.versao = "2026.12.2"
        S._versao_ha["t"] = 0.0
        self.assertIsNone(S.correcao_urgente(), "atualizou: a linha some")
        self.assertNotIn("Atualize o Home Assistant", S.CASA.manutencao())

    def test_o_aviso_vai_para_quem_administra_uma_vez(self):
        S.gravar_config({"urgente_aviso": True})
        S.conferir_urgente()
        S.conferir_urgente()
        self.assertEqual(self.idos, [("/services/notify/mobile_app_ana", {
            "title": "CorrerIA · ⚠️ Atualize o Home Assistant hoje", "message": "A 2026.12.2 corrige uma falha de segurança grave da versão da casa.",
            "data": {"tag": "correria-urgente", "group": "correria-urgente", "channel": "Correção urgente", "notification_icon": "mdi:lightning-bolt",
                     "url": "/config/updates", "clickAction": "/config/updates"}})])

    def test_o_que_nao_deu_fica_para_a_hora_seguinte(self):
        S.gravar_config({"urgente_aviso": True})
        self.logins = OSError("reiniciando")
        S.conferir_urgente()
        self.assertEqual(self.idos, [])
        self.logins = self.LOGINS[1:]
        S.conferir_urgente()
        self.assertEqual(self.idos, [], "quem administra está sem celular")
        self.versao, self.logins = OSError("reiniciando"), self.LOGINS
        S.conferir_urgente()
        self.assertEqual(self.idos, [], "sem saber a versão da casa, nada")
        self.versao = "2026.12.1"
        S.conferir_urgente()
        self.assertEqual(len(self.idos), 1)

    def test_the_screen_says_it_cannot_read(self):
        with mock.patch.object(S.ALERTAS_HA, "stale_since", lambda: "2026-12-20"):
            self.assertNotIn("urgente_sem_ler", S.estado()["avisos"], "desligado, ninguém procura")
            S.gravar_config({"urgente_aviso": True})
            self.assertEqual(S.estado()["avisos"]["urgente_sem_ler"], "2026-12-20")
            S.gravar_config({"urgente_aviso": False, "quadros_on": True, "quadro": self.CASA_EM_DIA})
            read = S._leituras_do_quadro(lambda *p: "casa_em_dia" in p)
            self.assertEqual(read["casa:urgente_sem_ler"], "2026-12-20")
            self.assertIn({"nome": "Falhas graves do Home Assistant", "valor": "sem resposta desde 20/12"}, Q.linhas_modelo("casa_em_dia", [], {}, read))
        S.gravar_config({"urgente_aviso": True})
        self.assertNotIn("urgente_sem_ler", S.estado()["avisos"], "em dia")

    def test_a_chave(self):
        with mock.patch.object(S, "conferir_urgente") as confere:
            st, e = self.j("/api/config", {"urgente_aviso": True})
            self.assertEqual((st, e["avisos"]["urgente"]), (200, True))
            self.assertTrue(espera(lambda: confere.called), "ligou: confere agora")
            self.assertEqual(self.j("/api/config", {"urgente_aviso": 1}), (400, {"erro": "Ligado ou desligado."}))
            self.assertIs(json.loads(S.texto_opcoes())["aviso_correcao_urgente"], True)
            self.assertEqual(S.mudar_opcoes({"aviso_correcao_urgente": False}), "Opções mudadas: o aviso de correção urgente do Home Assistant desligado.")
        self.assertIs(S.ler_config()["urgente_aviso"], False)
        self.assertEqual(S.MUDAR_OPCOES_F["entrada"]["properties"]["aviso_correcao_urgente"], {"type": "boolean"})
        self.assertNotIn("alertas_ha.json", S.copias.ARQUIVOS)

    def test_a_tela_diz_para_quem_vai(self):
        self.assertNotIn("urgente", S.pessoas_do_aviso("u-ana"), "desligado, não pergunta")
        S.gravar_config({"urgente_aviso": True})
        self.assertEqual(S.pessoas_do_aviso("u-ana")["urgente"], ["Ana"])
        self.logins = OSError("fora")
        r = S.pessoas_do_aviso("u-ana")
        self.assertEqual(("urgente" in r, len(r["pessoas"])), (False, 4), "sem a resposta, as pessoas continuam")

    def test_o_laco_chama_de_hora_em_hora(self):
        class Fim(Exception):
            pass
        voltas, quando = [], []

        def dormir(_s):
            espera(lambda: len(quando) >= (len(voltas) + 57) // 60)
            voltas.append(1)
            if len(voltas) >= 64:
                raise Fim
        nada = lambda *a, **k: None  # noqa: E731
        with mock.patch.multiple(S, rodada_sensores=nada, avisar_rondas=nada, avisar_resumo=nada, conferir_rondas=nada, limpar_conversas_velhas=nada, conferir_modelos=nada, backup_sozinho=nada,
                                 vigiar_apps=nada, conferir_urgente=lambda: quando.append(len(voltas))), mock.patch.object(S.time, "sleep", dormir), self.assertRaises(Fim):
            S.laco_sensores()
        self.assertEqual(quando, [2, 62])


class NoQuadro(unittest.TestCase):
    U = {"corrigido": "2026.12.2", "seguranca": True}

    @staticmethod
    def update(titulo, nova, ligado="on"):
        return {"entity_id": f"update.{titulo.lower().replace(' ', '_')}", "state": ligado, "attributes": {"title": titulo, "latest_version": nova, "friendly_name": titulo}}

    def linhas(self, estados, u=U):
        return [(x["nome"], x["valor"]) for x in Q._casa_em_dia(estados, datetime(2026, 12, 26, tzinfo=timezone.utc), urgente=u)]

    def test_o_home_assistant_vem_primeiro(self):
        apps = [self.update(f"App {i}", f"1.{i}.0") for i in range(5)]
        self.assertEqual(self.linhas(apps + [self.update("Home Assistant Core", "2026.12.3")]),
                         [("Atualizações", "6"), ("Home Assistant", "Atualize hoje · 2026.12.3"), ("App 0", "1.0.0"), ("App 1", "1.1.0"), ("App 2", "1.2.0"), ("Automações desligadas", "nenhuma")])
        self.assertEqual(self.linhas([]), [("Atualizações", "1"), ("Home Assistant", "Atualize hoje · 2026.12.2"), ("Automações desligadas", "nenhuma")], "a atualização pulada ou sem a entidade")
        self.assertEqual(self.linhas([self.update("Home Assistant Core", "2026.11.0")])[1][1], "Atualize hoje · 2026.12.2", "a entidade ainda não viu a nova")
        self.assertEqual(self.linhas([self.update("Home Assistant Core", "2026.12.3")], None)[:2], [("Atualizações", "1"), ("Home Assistant Core", "2026.12.3")], "sem a falha, a linha de sempre")
        l = Q.linhas_modelo("casa_em_dia", [], {}, {"casa:urgente": self.U})[1]
        self.assertEqual((l["tom"], l["urgente"]), ("atrasado", self.U))


def espera(feito, seg=5):
    ate = A.time.monotonic() + seg
    while not feito() and A.time.monotonic() < ate:
        A.time.sleep(0.01)
    return feito()


if __name__ == "__main__":
    unittest.main()
