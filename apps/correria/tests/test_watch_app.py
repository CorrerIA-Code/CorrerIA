"""O aplicativo do relógio (app/watch_app.py, a pasta apk/relogio): o dia só com o que é da pessoa, o Feito que não repete, a lista sem
preço, a pergunta com o Sim, e tudo o que não pode passar por ali. Os apps são de mentira; casa inventada (Ana, Beto; o Davi não tem login)."""
import json
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import AppFalso, pasta_temp
from tests.test_server import LANCAR, IAFalsa, S
from tests.test_chat_apps import FERR, HOJE, Casa
from integrations import watch_app as R

ANA, BETO = {"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}
GENTE = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}, {"id": "person.davi", "nome": "Davi", "usuario": ""}]
DIA = HOJE.isoformat()


class NoRelogio(Casa):
    def setUp(self):
        super().setUp()
        self.hora, self.perguntas, self.resposta, self.fechados, self.ia_on = 1000.0, [], {}, [], True
        self.c["compromissos"]["hoje"].append({"id": "a|3", "titulo": "Futebol", "inicio": "19:00", "de": "Beto"})
        self.c["remedios_hoje"].append({"id": "m4", "nome": "Remédio do Beto", "hora": "09:00", "quem": "Beto", "situacao": "na hora"})
        self.r["listas"] = [{"nome": "Casa"}, {"nome": "Do Beto", "de": "Beto"}]
        self.r["vencem_hoje"] += [{"id": "todo.beto:t9", "texto": "Do Beto", "lista": "Do Beto", "prazo": "2026-11-02"}, {"id": "todo.casa:t4", "texto": "Pagar a escola de R$ 1.200,00", "lista": "Casa", "de_quem": "Ana"},
                                  {"id": "todo.casa:t5", "texto": "Dividida", "lista": "Casa", "de_quem": "Beto"}]
        self.rel = R.Relogio(self.t.ferr, lambda: mock.Mock(fechados=lambda: self.fechados), lambda: GENTE, self.conversa, lambda: self.ia_on, S.SIM_RE.match, S.erro_para_gente,
                             hoje=lambda: HOJE, agora=lambda: self.hora)

    def faz(self, app, nome, a):
        r = super().faz(app, nome, a)
        if r[0] == 200 and nome == "marcar_feito":
            for x in self.c["remedios_hoje"] + self.c["rotinas_hoje"]:
                if x["id"] == a["id"]:
                    x["situacao"] = "tomado" if a.get("feito", True) else "na hora"
        if r[0] == 200 and nome == "concluir_tarefa":  # como no ResolvIA: a feita sai do resumo, e a desfeita volta
            tarefa = next((x for k in ("atrasadas", "vencem_hoje") for x in self.r[k] if x["id"] == a["id"]), None) or self.saiu
            self.saiu = tarefa
            for k in ("atrasadas", "vencem_hoje"):
                self.r[k] = [x for x in self.r[k] if x is not tarefa] + ([tarefa] if a.get("concluida") is False and k == "vencem_hoje" else [])
        return r

    def conversa(self, corpo, pessoa, login):
        self.perguntas.append((corpo, pessoa["nome"], login))
        return self.resposta

    def dia(self, pessoa=ANA, login="u-ana"):
        return self.rel.hoje(pessoa, login)

    def itens(self, t):
        return {g["titulo"]: [(i["nome"], i["detalhe"], i["feito"]) for i in g["itens"]] for g in t["grupos"]}

    def marca(self, ident, feito=True, pessoa=ANA, login="u-ana", dia=DIA, onde="feito"):
        return self.rel.atender(onde, "POST", {"id": ident, "feito": feito, "dia": dia}, pessoa, login)


class ODia(NoRelogio):
    def test_so_o_que_e_da_pessoa(self):
        t = self.dia()
        self.assertEqual(self.itens(t), {
            "Compromissos": [("Dentista", "15:00 · Ana · Rua das Flores, 10", False), ("Feriado", "dia todo", False)],
            "Remédios": [("Vitamina D", "08:00 · 2 gotas · Davi · atrasado (10 min)", False), ("Colírio", "20:00", False), ("Xarope", "07:00 · pulado", False)],
            "Rotinas": [("Levar o lixo", "atrasada 2 dias", False)],
            "Tarefas": [("Trocar a lâmpada", "venceu 31/10 · Casa", False), ("Ligar para o síndico", "14:30 · Casa", False), ("Pagar a escola", "Casa", False)]})
        self.assertEqual((t["titulo"], t["dia"], t["nome"], t["ia"], t["avisos"], t["vazio"]), ("Hoje, segunda 02/11", DIA, "Ana", True, [], ""))
        self.assertNotIn("R$", json.dumps(t, ensure_ascii=False))
        for n in ("Escola", "Luz"):
            self.assertNotIn(f'"{n}"', json.dumps(t, ensure_ascii=False), "as contas não vão para o pulso")
        beto = self.itens(self.dia(BETO, "u-beto"))
        self.assertIn(("Futebol", "19:00 · Beto", False), beto["Compromissos"])
        self.assertIn(("Arrumar a cama", "manhã · Beto", True), beto["Rotinas"])
        self.assertNotIn("Dentista", str(beto))

    def test_de_quem_e(self):
        outros = {"beto", "carla"}
        for de, sai in (("", False), (None, False), ("casa", False), ("Ana", False), ("ANA", False), ("Davi", False), ("Beto", True), ("Beto e Carla", True), ("Beto, Ana", False), ("Beto e Davi", False)):
            self.assertEqual(R.do_outro(de, "Ana", outros), sai, de)

    def test_o_que_o_toque_faz(self):
        t = self.dia()
        por = {i["nome"]: i for g in t["grupos"] for i in g["itens"]}
        self.assertEqual((por["Dentista"]["id"], por["Dentista"]["pode"]), ("", False), "o compromisso só se vê")
        self.assertEqual((por["Colírio"]["id"], por["Colírio"]["pode"], por["Colírio"]["volta"]), ("cronologia|m2", True, True))
        self.assertFalse(por["Xarope"]["pode"], "o pulado também")
        self.assertNotIn("liga", por["Colírio"], "o relógio não escolhe a ferramenta")

    def test_vazio_so_quando_os_dois_responderam(self):
        self.c = {"compromissos": {"hoje": []}}
        self.r = {}
        self.assertEqual((self.dia()["grupos"], self.dia()["vazio"]), ([], "Nada para hoje."))
        self.recusa = "resolvia"
        t = self.dia()
        self.assertEqual((t["vazio"], t["avisos"]), ("", ["O calendário não respondeu."]))

    def test_a_agenda_que_nao_respondeu(self):
        self.c["calendarios_sem_resposta"] = ["Família"]
        self.assertEqual(self.dia()["avisos"], ["A agenda Família não respondeu."])

    def test_sem_a_ia(self):
        self.ia_on = False
        self.assertFalse(self.dia()["ia"])


class SemUmApp(NoRelogio):
    SEM = ("resolvia", "economia")

    def test_dito_pelo_nome(self):
        self.assertEqual(self.dia()["avisos"], ["O ResolvIA não está ligado ao CorrerIA."])
        self.assertEqual(self.rel.compras(ANA)["avisos"], ["O EconomIA não está ligado ao CorrerIA."])
        self.assertEqual(self.rel.compras(ANA)["vazio"], "", "não diz que a lista está vazia")
        self.fechados = ["ResolvIA"]
        self.assertEqual(self.dia()["avisos"], ["O ResolvIA não abre para você."])
        with self.assertRaisesRegex(ValueError, "O ResolvIA não está ligado"):
            self.fechados = []
            self.marca("resolvia|todo.casa:t1")


class OFeito(NoRelogio):
    def test_o_remedio_vai_e_volta(self):
        self.assertEqual(self.marca("cronologia|m2"), (200, {"feito": True}))
        self.assertEqual(self.marca("cronologia|m2"), (200, {"feito": True}), "o toque repetido")
        self.assertEqual(self.feitos, [("cronologia_marcar_feito", {"id": "m2"})], "uma vez só no app")
        self.assertIn(("Colírio", "20:00", True), self.itens(self.dia())["Remédios"])
        self.assertEqual(self.marca("cronologia|m2", False), (200, {"feito": False}))
        self.assertEqual(self.feitos[-1], ("cronologia_marcar_feito", {"id": "m2", "feito": False}))

    def test_a_tarefa_feita_fica_com_o_desfazer(self):
        """O ResolvIA tira a tarefa feita do resumo: por dez minutos ela continua no relógio."""
        self.marca("resolvia|todo.casa:t1")
        self.assertIn(("Trocar a lâmpada", "venceu 31/10 · Casa", True), self.itens(self.dia())["Tarefas"])
        self.assertNotIn("Trocar a lâmpada", str(self.dia(BETO, "u-beto")), "só no de quem fez")
        self.assertEqual(self.marca("resolvia|todo.casa:t1"), (200, {"feito": True}), "a resposta que se perdeu no caminho: o pedido de novo não repete")
        self.assertEqual(len(self.feitos), 1)
        self.marca("resolvia|todo.casa:t1", False)
        self.assertEqual(self.feitos[-1], ("resolvia_concluir_tarefa", {"id": "todo.casa:t1", "concluida": False}))
        self.assertIn(("Trocar a lâmpada", "venceu 31/10 · Casa", False), self.itens(self.dia())["Tarefas"])
        self.marca("resolvia|todo.casa:t1")
        self.hora += R.DESFAZER_SEG + 1
        self.assertNotIn("Trocar a lâmpada", str(self.dia()))
        with self.assertRaisesRegex(ValueError, "não está mais na sua lista"):
            self.marca("resolvia|todo.casa:t1", False)
        self.assertEqual(self.rel.feitos, {}, "e nada sobra na memória")

    def test_o_unico_item_do_grupo(self):
        self.r = {"atrasadas": [], "vencem_hoje": [{"id": "todo.casa:t1", "texto": "Só esta", "lista": "Casa"}]}
        self.marca("resolvia|todo.casa:t1")
        self.assertEqual(self.itens(self.dia())["Tarefas"], [("Só esta", "Casa", True)])

    def test_o_que_nao_e_do_dia_dela_nao_passa(self):
        """Por cima da tela: a tarefa do Beto, uma conta, uma ferramenta, o que não existe."""
        for ident in ("resolvia|todo.beto:t9", "resolvia|todo.casa:t5", "cronologia|m4", "cronologia|b1", "cronologia|gerencia|v:1", "gerencia|v:1", "resolvia_apagar_tarefa|todo.casa:t1", "cronologia|a|1",
                      "economia|Arroz 5 kg", "x", "|"):
            with self.assertRaises(ValueError, msg=ident):
                self.marca(ident)
        for corpo in ({}, {"id": "cronologia|m2"}, {"id": "cronologia|m2", "feito": "sim", "dia": DIA}, {"id": "", "feito": True, "dia": DIA}, {"id": "cronologia|m2", "feito": 1, "dia": DIA}):
            with self.assertRaisesRegex(ValueError, "Pedido inválido"):
                self.rel.feito(corpo, ANA, "u-ana")
        with self.assertRaises(ValueError):
            self.marca("cronologia|m2", onde="comprei")
        self.assertEqual(self.feitos, [])

    def test_o_que_esperou_a_rede_ate_o_dia_seguinte(self):
        for dia in ("2026-11-01", "", None):
            with self.assertRaisesRegex(ValueError, "O dia virou"):
                self.marca("cronologia|m2", dia=dia)
        self.assertEqual(self.feitos, [])

    def test_o_app_que_recusou_ou_sumiu(self):
        self.recusa = "marcar"
        with self.assertRaisesRegex(ValueError, "Diga quem fez"):
            self.marca("cronologia|m2")
        self.assertEqual(self.rel.feitos, {})
        self.recusa = "cronologia"
        with self.assertRaisesRegex(ValueError, "O calendário não respondeu"):
            self.marca("cronologia|m2")

    def test_dois_toques_ao_mesmo_tempo(self):
        fila = [threading.Thread(target=self.marca, args=("cronologia|m2",)) for _ in range(4)]
        [f.start() for f in fila]
        [f.join(20) for f in fila]
        self.assertEqual(len(self.feitos), 1)


class ALista(NoRelogio):
    def test_sem_preco(self):
        t = self.rel.atender("compras", "GET", {}, ANA, "u-ana")[1]
        self.assertEqual(self.itens(t), {"Para comprar": [("2 × Arroz 5 kg", "", False), ("Leite: integral", "", False)], "Já comprado": [("Café", "", True)]})
        self.assertNotIn("R$", json.dumps(t, ensure_ascii=False))
        self.lista = {}
        self.assertEqual(self.rel.compras(ANA)["vazio"], "A lista está vazia.")

    def test_comprado_e_de_volta(self):
        self.assertEqual(self.marca("economia|Arroz 5 kg", onde="comprei"), (200, {"feito": True}))
        self.marca("economia|Arroz 5 kg", onde="comprei")
        self.assertEqual(self.feitos, [("economia_comprei", {"produto": "Arroz 5 kg"})])
        self.assertNotIn("Arroz", str(self.dia()), "o comprado não aparece no dia")
        self.marca("economia|Arroz 5 kg", False, onde="comprei")
        self.assertEqual(self.feitos[-1], ("economia_comprei", {"produto": "Arroz 5 kg", "desfazer": True}))
        with self.assertRaisesRegex(ValueError, "não está mais"):
            self.marca("economia|Feijão", onde="comprei")

    def test_com_o_economia_que_nao_desfaz(self):
        ferr = dict(FERR["economia"][1][1], entrada={"type": "object", "properties": {"produto": {"type": "string"}}})
        achar = self.t.ferr.achar
        with mock.patch.object(self.t.ferr, "achar", lambda fid, l=None: dict(achar(fid, l), entrada=ferr["entrada"]) if fid == "economia_comprei" else achar(fid, l)):
            self.lista = {"Café": (1, "sem preço", False)}
            self.assertFalse(self.rel.compras(ANA)["grupos"][0]["itens"][0]["volta"])
            self.lista = {"Café": (1, "sem preço", True)}
            hoje = self.t.ferr.usar
            with mock.patch.object(self.t.ferr, "usar", lambda f, *a: ("- Café: sem preço na última busca; comprado 1 vez, a última em 02/11/2026", False) if f["id"] == "economia_lista" else hoje(f, *a)):
                self.assertFalse(self.rel.compras(ANA)["grupos"][0]["itens"][0]["pode"])
                with self.assertRaisesRegex(ValueError, "não está mais"):
                    self.marca("economia|Café", False, onde="comprei")


class APergunta(NoRelogio):
    def pergunta(self, texto="O que tem hoje?", **corpo):
        return self.rel.atender("perguntar", "POST", {"texto": texto, "pedido": "p1", **corpo}, ANA, "u-ana")[1]

    def responde(self, texto, **m):
        self.resposta = {"mensagens": [{"papel": "eu", "texto": "x"}, {"papel": "ia", "texto": texto, **m}]}

    def test_curta(self):
        self.responde("*Dentista* às _15h_.\n- E o lixo.\nhttps://casa.exemplo/x")
        self.assertEqual(self.pergunta(), {"texto": "Dentista às 15h.\nE o lixo.", "mais": False})
        self.assertEqual(self.perguntas, [({"texto": "O que tem hoje?", "pedido": "p1", "mudanca": None, "relogio": True}, "Ana", "u-ana")])
        self.responde("Uma frase com umas quarenta e poucas letras. " * 12)
        r = self.pergunta()
        self.assertTrue(r["mais"] and len(r["texto"]) <= R.LETRAS and r["texto"].endswith("."))
        self.responde("palavra " * 90)
        self.assertTrue(self.pergunta()["texto"].endswith("palavra…"))
        self.resposta = {}
        self.assertEqual(self.pergunta()["texto"], "Não veio resposta. Pergunte de novo.")

    def test_o_sim_vai_com_o_codigo(self):
        longa = "Vou fazer isto:\n" + "- Criar a tarefa de regar as plantas\n" * 12 + "Toque em *Sim* para confirmar."
        self.responde(longa, confirmar=True, mudanca="ab12")
        r = self.pergunta()
        self.assertEqual((r["mudanca"], r["mais"]), ("ab12", False))
        self.assertTrue(r["texto"].endswith("para confirmar."), "o que pede o Sim é lido inteiro")
        self.responde("Feito!")
        self.pergunta("Sim", mudanca="ab12")
        self.assertEqual(self.perguntas[-1][0]["mudanca"], "ab12")
        self.resposta = {"mensagens": [], "aviso": S.TROCADA}
        self.assertEqual(self.pergunta("Sim", mudanca="ab12"), {"texto": S.TROCADA, "mais": False})

    def test_um_sim_falado_sem_mudanca_na_tela(self):
        n = len(self.perguntas)
        for t in ("sim", "Pode!", "ok", "Beleza."):
            self.assertEqual(self.pergunta(t)["texto"], R.SEM_SIM)
        self.assertEqual(len(self.perguntas), n, "nem chega à Conversa")

    def test_dinheiro_nao_aparece(self):
        for t in ("O saldo é R$ 1.234,56.", "Você gastou 300 reais.", "Uns US$ 20", "São € 5", "Custou 12,90 no mercado", "Faltam 50 centavos", "Deu mil Reais"):
            self.responde(t, confirmar=True, mudanca="ab12")
            self.assertEqual(self.pergunta(), {"texto": R.DINHEIRO, "mais": False}, t)
        for t in ("São 3 tarefas.", "A temperatura é 23,5 graus.", "Choveu 12,25% mais.", "Às 15h30, dentista."):
            self.responde(t)
            self.assertEqual(self.pergunta()["texto"], t)


class AsRotas(NoRelogio):
    def test_o_que_nao_existe(self):
        for rota, metodo in (("hoje", "POST"), ("feito", "GET"), ("conversa", "GET"), ("", "GET"), ("hoje/x", "GET")):
            self.assertEqual(self.rel.atender(rota, metodo, {}, ANA, "u-ana")[0], 404, rota)
        for rota, metodo in (("hoje", "GET"), ("perguntar", "POST")):
            self.assertEqual(self.rel.atender(rota, metodo, {}, ANA, "")[0], 403, "sem quem é a pessoa")


class PeloServidor(NoRelogio):
    """A Tela de verdade: a pessoa vem do cabeçalho que o site põe, e vale o que ela abre."""

    def setUp(self):
        super().setUp()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Tela)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.url = f"http://127.0.0.1:{srv.server_address[1]}"
        for alvo, com in ((S, {"RELOGIO": self.rel, "SHARE_DIR": self.share}),):
            p = mock.patch.multiple(alvo, **com)
            p.start()
            self.addCleanup(p.stop)
        self.rel.apps = lambda: self.t.ferr.apps

    def http(self, rota, corpo=None, quem="u-ana"):
        q = urllib.request.Request(f"{self.url}/api/relogio/{rota}", data=None if corpo is None else json.dumps(corpo).encode(), headers={"Content-Type": "application/json", **({"X-Remote-User-Id": quem} if quem else {})})
        try:
            with urllib.request.urlopen(q, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_cada_um_o_seu(self):
        self.assertIn("Dentista", str(self.http("hoje")[1]))
        self.assertNotIn("Dentista", str(self.http("hoje", quem="u-beto")[1]))
        self.assertEqual(self.http("feito", {"id": "cronologia|m2", "feito": True, "dia": DIA}), (200, {"feito": True}))
        self.assertEqual(self.http("feito", {"id": "cronologia|m2", "feito": True, "dia": DIA}, "u-beto")[0], 200)
        self.assertEqual(self.http("feito", {"id": "cronologia|m4", "feito": True, "dia": DIA}), (400, {"erro": R.SAIU}))
        self.assertEqual(self.http("hoje", {})[0], 404)
        self.assertEqual(self.http("nada")[0], 404)
        self.assertEqual(self.http("hoje", quem="")[0], 403)

    def test_o_app_que_a_pessoa_nao_abre(self):
        os.makedirs(os.path.join(self.share, "resolvia"), exist_ok=True)
        with open(os.path.join(self.share, "resolvia", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"todos": False, "quem": []}, f)
        r = self.http("hoje", quem="u-beto")[1]
        self.assertEqual((r["avisos"], "Tarefas" in str(r["grupos"])), (["O ResolvIA não abre para você."], False))
        self.assertEqual(self.http("feito", {"id": "resolvia|todo.beto:t9", "feito": True, "dia": DIA}, "u-beto"), (400, {"erro": "O ResolvIA não abre para você."}))
        self.assertEqual(self.feitos, [])

    def test_quem_nao_abre_o_correria(self):
        with mock.patch.object(S.ACESSO, "barra", return_value=(403, "Você não abre este app.")):
            self.assertEqual(self.http("hoje")[0], 403)
            self.assertEqual(self.http("perguntar", {"texto": "oi"})[0], 403)
        self.assertEqual(self.perguntas, [])

    def test_um_erro_na_leitura(self):
        with mock.patch.object(self.rel, "compras", side_effect=ValueError("Pedido inválido.")):
            self.assertEqual(self.http("compras"), (400, {"erro": "Pedido inválido."}))


class AConversaDeVerdade(NoRelogio):
    def test_a_ia_sabe_que_e_o_relogio_e_o_sim_faz_a_mudanca(self):
        self.addCleanup(S._gravar_tela, "u-ana", [])
        share, app = pasta_temp(self), AppFalso()
        self.addCleanup(app.fechar)
        app.publicar(share)
        apagar = {"chamar": [{"ferramenta": "gerencia_apagar", "argumentos": {"id": "l1"}, "resumo": "Apagar a padaria de ontem"}]}
        falsa = IAFalsa(apagar, LANCAR)
        with mock.patch.object(S, "APPS", S.apps.Apps(share, S.log, cache=0)), mock.patch.object(S, "AGENTE", S.ia.Agente(S.FERR, falsa, S.log)), mock.patch.object(S, "ler_config", lambda le=S.ler_config: dict(le(), ia_on=True)):
            r = S.RELOGIO.perguntar({"texto": "apaga a padaria de ontem", "pedido": "n1"}, ANA, "u-ana")
            self.assertIn("relógio", falsa.pedidos[0])
            self.assertIn("Apagar a padaria de ontem", r["texto"])
            self.assertEqual(app.feitos, [], "espera o Sim")
            self.assertEqual(S.RELOGIO.perguntar({"texto": "Sim", "mudanca": "outra", "pedido": "n2"}, ANA, "u-ana")["texto"], S.TROCADA)
            r = S.RELOGIO.perguntar({"texto": "Sim", "mudanca": r["mudanca"], "pedido": "n3"}, ANA, "u-ana")
            self.assertIn("Feito", r["texto"])
            self.assertEqual([(f["nome"], f["pessoa"]["nome"]) for f in app.feitos], [("apagar", "Ana")])
            self.assertEqual(S.RELOGIO.perguntar({"texto": "lança a feira", "pedido": "n4"}, ANA, "u-ana"), {"texto": R.DINHEIRO, "mais": False}, "com valor, o Sim fica no celular")
            self.assertEqual(S.RELOGIO.perguntar({"texto": "sim", "pedido": "n5"}, ANA, "u-ana")["texto"], R.SEM_SIM)
            self.assertEqual(len(app.feitos), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
