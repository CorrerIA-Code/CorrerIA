"""O aviso do banco que o GerencIA não entendeu: o que aparece e o que não aparece, o texto sem números, a forma aprendida, a resposta da pessoa, os 7 dias e o
que nunca sai da casa. Bancos, lojas, pessoas e valores inventados."""
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import unittest
import unittest.mock as mock
import zipfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from tests.base import ROOT, Server as Server  # noqa: E402
from tests.test_emails import S, WithServer  # noqa: E402
from tests.test_purchase_notices import ANA, BETO, NOT_VALID_LIST  # noqa: E402
from services import notice_sensors, purchase_notices as C, unread_notices as U  # noqa: E402

SPENT = [
    ("Cartão usado", "Passou R$ 32,40 no cartão final 1234: PADARIA LUME", "Padaria Lume", True), ("Banco Lua", "Você usou seu cartão de crédito em PADARIA LUME: R$ 25,90", "Padaria Lume", True),
    ("Transação no crédito", "R$ 25,90 em Mercado Solaris às 14:20", "Mercado Solaris", True), ("Seu cartão foi utilizado", "Valor R$ 25,90, LOJA LUME, 01/02 14:20", "Loja Lume", True),
    ("Débito", "Débito de R$ 12,00 em 01/02 na conta 12345-6: Lanches da Ana", "Lanches da Ana", False), ("Pix enviado", "Você enviou R$ 30,00 para Beto Exemplo", "Beto Exemplo", False),
    ("Gasto no cartão", "Novo gasto de R$ 19,90 em Livraria Aurora. Não foi você? Bloqueie no app.", "Livraria Aurora", True),
    ("Cartão de crédito", "R$ 25,90 | Padaria Lume | 01/02 às 14:20", "Padaria Lume", True), ("Débito automático", "Débito automático de R$ 120,00: LUZ EXEMPLO", "Luz Exemplo", False),
    ("Banco Lua informa", "CARTAO FINAL 1234 TRANSACAO R$ 80,00 LOJA LUME 01/02/26 14:20", "Loja Lume", True), ("Passou R$ 30,00", "Padaria Lume. Entra na fatura de janeiro.", "", False),
    ("Seu dinheiro saiu", "Saiu R$ 50,00 da sua conta, dia 01/02", "", False), ("Lançamento no cartão", "LOJA LUME R$ 120,00. Limite disponível R$ 900,00", "", True),
]
OTHERS = [
    ("Só para você", "Cartão com R$ 50,00 de desconto na primeira compra. Peça o seu!"), ("Seu limite aumentou", "Agora você tem R$ 5.000,00 para comprar no cartão"),
    ("Empréstimo", "Simule um empréstimo de R$ 10.000,00 com parcelas de R$ 300,00"), ("Pix recebido", "Você recebeu R$ 50,00 de Beto"), ("Pix pra você", "Beto mandou R$ 50,00"),
    ("Dinheiro na conta", "Caiu na sua conta: R$ 2.000,00"), ("Fatura fechada", "Sua fatura fechou em R$ 900,00 e vence em 10/01"), ("Fatura", "A fatura do cartão final 1234 é de R$ 900,00"),
    ("Pagamento da fatura", "Pagamento de R$ 900,00 da sua fatura efetuado"), ("Boleto", "Boleto de R$ 120,00 pago no débito"), ("Compra cancelada", "A compra de R$ 25,90 em LOJA LUME foi cancelada"),
    ("Código", "Código 123456 para a compra de R$ 25,90"), ("Black Friday", "TV por apenas R$ 1.999,00 no cartão"), ("Rendeu!", "Sua conta rendeu R$ 3,21 ontem"), ("Cofrinho", "Você guardou R$ 50,00"),
    ("Parcele a fatura", "Parcele sua fatura em 12x de R$ 90,00"), ("Extrato", "Saldo em conta: R$ 1.000,00 em 01/02"), ("Pix agendado", "Pix de R$ 30,00 agendado para 10/01"),
    ("Ganhe R$ 20,00", "Indique um amigo e ganhe R$ 20,00 na conta"), ("Crédito pré-aprovado", "R$ 8.000,00 em até 24 vezes, na conta hoje"), ("Estorno", "Estorno de R$ 25,90 no cartão final 1234"),
    ("Pix no crédito", "Faça um Pix de até R$ 500,00 e pague depois"), ("Lembrete", "Conta de luz de R$ 120,00 para pagar amanhã"), ("Consórcio", "Parcelas de R$ 450,00 para sua casa"),
    ("Últimas unidades", "Fone R$ 99,00 no app"), ("Seguro", "Contrate o seguro do cartão a partir de R$ 9,90"), ("Cartão usado", "Passou US$ 20,00 no cartão final 1234"), ("", ""),
]
NEW = "Passou R$ 32,40 no cartão final 1234: PADARIA LUME"  # um jeito que a tabela não conhece


class Rules(unittest.TestCase):
    def test_what_looks_like_money_that_left(self):
        for title, text, store, on_card in SPENT:
            with self.subTest(text=text):
                self.assertIsNone(C.read(title, text), "a tabela não entende")
                got = U.read(title, text, "com.nu.production", "Nubank")
                self.assertEqual((got["loja"], got["cartao"]), (store, on_card))

    def test_what_never_bothers(self):
        for title, text in OTHERS + NOT_VALID_LIST:
            with self.subTest(title=title, text=text):
                self.assertIsNone(U.read(title, text, "com.nu.production", "Nubank"))

    def test_the_app_must_be_a_bank(self):
        self.assertIsNone(U.read("Beto", "Te mando o pix de R$ 50,00 amanhã", "com.google.android.apps.messaging", ""), "o de mensagens, só com o nome de um banco da casa")
        self.assertIsNone(U.read("Beto", NEW, "com.whatsapp", ""))
        self.assertTrue(U.read("", "BANCO LUA: " + NEW, "com.google.android.apps.messaging", "Banco Lua"))
        self.assertIsNone(U.read("Pedido pago", "Seu pagamento de R$ 50,00 saiu", "com.lojaexemplo.app", ""))
        self.assertTrue(U.read("", NEW, "com.bancosol.app", ""), "um banco que ninguém conhece, com o final do cartão")

    def test_the_installments(self):
        got = U.read("Movimentação", "Saída de R$ 120,00 em 3x no cartão final 1234", "x.itau", "Itaú")
        self.assertEqual((got["total"], got["valor"], got["vezes"]), (120, 40, 3))
        got = U.read("Movimentação", "Saída de 3x de R$ 40,00 no cartão final 1234", "x.itau", "Itaú")
        self.assertEqual((got["total"], got["valor"], got["vezes"]), (120, 40, 3))

    def test_the_kept_text_has_no_numbers_of_the_person(self):
        for text, kept in {
            "Passou R$ 1.032,40 no cartão 5162 3456 7890 1234 em 01/02/2026 às 14h20": "Passou R$ 1.032,40 no cartão •••• em 01/02/2026 às 14h20",
            "Pix de R$ 30,00 para Beto, CPF 123.456.789-00": "Pix de R$ 30,00 para Beto, CPF ••••", "CPF 123 456 789 00, R$ 30,00": "CPF ••••, R$ 30,00",
            "CPF: ***.456.789-**. R$ 30,00": "CPF: ••••. R$ 30,00", "Ag 1234 conta 12345-6: R$ 30,00": "Ag •••• conta ••••: R$ 30,00", "cartão ****1234, R$ 30,00": "cartão ••••, R$ 30,00",
            "Chave ana@exemplo.com R$ 30,00": "Chave •••• R$ 30,00", "Chave (48) 99999-1234, R$ 30,00": "Chave ••••, R$ 30,00", "ID E12345678202601 R$ 30,00": "ID •••• R$ 30,00",
            "Saída de R$ 120,00 em 3x. Limite disponível R$ 5.000,00": "Saída de R$ 120,00 em 3x. Limite disponível R$ ••••", "CNPJ 12.345.678/0001-90 R$ 30,00": "CNPJ •••• R$ 30,00",
        }.items():
            with self.subTest(text=text):
                self.assertEqual(U.without_numbers("", text), kept)
        self.assertLessEqual(len(U.without_numbers("Oi", "Passou " * 200)), 300)

    def test_the_shape_has_no_value_store_or_name(self):
        def form(text, *names):
            return U.shape(U.without_numbers("", text), names)
        self.assertEqual(form(NEW), "passou R$ no cartao final …")
        self.assertEqual(form("Passou R$ 7,00 no cartão final 9876: LOJA LUME"), form(NEW), "«loja» é do nome")
        self.assertEqual(form("Passou R$ 7,00 no cartão final 9876: POSTO DA ANA 012"), form(NEW), "outra loja, outro valor e outro cartão: a mesma forma")
        self.assertEqual(form("Ana, você usou R$ 12,00 em Café do Beto, 01/02 às 14:20"), "… voce usou R$ em …")
        self.assertEqual(form("Você enviou R$ 30,00 para Beto Exemplo"), "voce enviou R$ para …")
        self.assertEqual(form("saída de r$ 30,00 em padaria lume"), "saida de R$ em …", "tudo em minúsculas: o que não é da tabela pode ser um nome")
        self.assertEqual(form("Passou R$ 30,00 no roxinho em padaria lume, Ana", "Padaria Lume", "Ana"), "passou R$ no roxinho em …", "a loja que a pessoa escreveu também sai")
        self.assertEqual(form("Compra em 3x de R$ 40,00 em LOJA LUME"), form("Compra de R$ 40,00 em LOJA LUME").replace("de R$", "R$"), "as parcelas não mudam a forma")
        self.assertTrue(U.can_teach(form(NEW)))
        self.assertFalse(U.can_teach(form("R$ 30,00 em PADARIA LUME")), "serviria para qualquer aviso")

    def notice(self, **new):
        return {"quando": "2026-11-02T09:20:00", "banco": "Banco Lua", "texto": NEW, "valor": 32.4, "total": 32.4, "vezes": 0, **new}

    def test_the_same_purchase(self):
        def same(entry, bank="", **notice):
            return U.is_same_purchase(self.notice(**notice), {"tipo": "despesa", "descricao": "Almoço", "valor": 32.4, "data": "2026-11-02", **entry}, bank)
        self.assertTrue(same({}), "à mão, no mesmo dia")
        self.assertTrue(same({}, "Banco Lua"))
        self.assertFalse(same({}, "Banco Sol"), "noutro banco")
        self.assertFalse(same({"valor": 32.5}))
        self.assertFalse(same({"tipo": "receita"}))
        self.assertFalse(same({"data": "2026-11-03"}), "noutro dia, só com o nome")
        self.assertTrue(same({"data": "2026-11-04", "descricao": "PADARIA LUME LTDA"}), "a fatura traz o dia seguinte")
        self.assertFalse(same({"data": "2026-11-05", "descricao": "PADARIA LUME LTDA"}))
        self.assertFalse(same({"data": "2026-11-03", "descricao": "Compra no cartão"}), "uma palavra do banco não é o nome")
        self.assertFalse(same({"data": "?"}))
        self.assertTrue(same({"valor": 10.8, "parcela": "1/3"}, valor=10.8, total=32.4, vezes=3))

    def test_one_entry_answers_for_one_notice(self):
        two = [self.notice(id="1"), self.notice(id="2")]
        entry = ({"tipo": "despesa", "descricao": "Padaria", "valor": 32.4, "data": "2026-11-02"}, "")
        self.assertEqual([x["id"] for x in U.not_here_yet(two, [entry])], ["2"])
        self.assertEqual(U.not_here_yet(two, [entry, entry]), [])


def notice(text=NEW, ent=ANA, s=0, app="com.bancolua.app", title="Cartão usado"):
    return {"entity_id": ent, "state": text[:255], "attributes": {"package": app, "android.title": title, "android.text": text, "post_time": int((time.time() + s) * 1000)}}


class House(WithServer):
    def setUp(self):
        super().setUp()
        for path in (S.PENDING_FILE, S.LEARNED_FILE):
            if os.path.exists(path):
                os.remove(path)
        self.adjust(email=False, ia=False, compras=True, compras_sensores={ANA: "", BETO: ""}, openfinance=False)
        with S.LOCK:
            d = S.load()
            d["lancamentos"] = []
            d["bancos"] = [{"id": "b-lua", "nome": "Banco Lua", "contas": [{"id": "c-beto", "pessoa": "Beto", "cartao": True}, {"id": "c-ana", "pessoa": "Ana", "cartao": True}]}]
            S.save(d, version=False)
        phones = [{"ent": ANA, "nome": "Celular da Ana", "agora": "", "pessoa": "Ana Maria", "sugestao": True}, {"ent": BETO, "nome": "Celular do Beto", "agora": "", "pessoa": "", "sugestao": True}]
        mock.patch.object(S, "notice_sensors_of_house", lambda force=False: phones).start()
        self.logged = []
        mock.patch.object(S, "log", lambda *a: self.logged.append(" ".join(map(str, a)))).start()
        self.addCleanup(mock.patch.stopall)

    def waiting(self):
        return S.waiting(S.load())

    def lines(self):
        return [x for it in self.items() for x in (it.get("resultado") or {}).get("lancamentos", [])]

    def launch(self, **new):
        with S.LOCK:
            d = S.load()
            d["lancamentos"].append({"id": "l-1", "tipo": "despesa", "descricao": "Almoço", "valor": 32.4, "data": datetime.now().date().isoformat(), "pago": True, **new})
            d["rev"] += 1
            S.save(d, version=False)

    # ---- o que espera
    def test_it_waits_for_the_person(self):
        stamp = S.emails_stamp()
        self.assertIsNone(S.purchase_arrived(notice()))
        [x] = self.waiting()
        self.assertEqual({k: x[k] for k in ("banco", "pessoa", "valor", "total", "vezes", "cartao", "app")},
                         {"banco": "Banco Lua", "pessoa": "Ana Maria", "valor": 32.4, "total": 32.4, "vezes": 0, "cartao": True, "app": "com.bancolua.app"})
        self.assertEqual(x["texto"], "Cartão usado · Passou R$ 32,40 no cartão final ••••: PADARIA LUME")
        self.assertEqual(self.lines(), [])
        self.assertNotEqual(S.emails_stamp(), stamp, "a tela aberta fica sabendo")
        self.assertEqual(S.emails_state()["compras"]["nao_entendidos"], [x], "a tela recebe o texto")

    def test_the_same_notice_counts_once(self):
        first = notice()
        S.purchase_arrived(first)
        S.purchase_arrived(first)  # o Home Assistant reiniciou
        S.purchase_arrived(notice(ent=BETO, s=2))  # o mesmo cartão noutro celular
        S.purchase_arrived(notice(s=40))  # o banco refez o aviso
        self.assertEqual(len(self.waiting()), 1)
        S.purchase_arrived(notice(s=-3600))
        self.assertEqual(len(self.waiting()), 2, "uma hora antes é outro gasto")

    def test_what_is_not_a_spending_does_not_wait(self):
        for k, (title, text) in enumerate(OTHERS):
            S.purchase_arrived(notice(text, title=title, s=-k))
        S.purchase_arrived(notice(s=-90000))
        self.adjust(compras_sensores={BETO: ""})
        S.purchase_arrived(notice())
        self.assertEqual((self.waiting(), os.path.exists(S.PENDING_FILE)), ([], False))

    def test_every_one_waits_for_the_person(self):
        for k in range(35):
            S.purchase_arrived(notice(NEW.replace("32,40", f"{k + 1},00"), s=-k * 400))
        self.assertEqual((len(self.waiting()), self.waiting()[0]["valor"], self.waiting()[-1]["valor"]), (35, 1, 35), "a compra mais antiga também espera")

    def test_the_house_chooses_for_how_long(self):
        S.purchase_arrived(notice())
        x = self.waiting()[0]
        month = lambda n: dict(x, id=f"d{n}", quando=(datetime.now() - timedelta(days=n)).isoformat(timespec="seconds"))  # noqa: E731
        d = S.load()
        d["ajustes"]["banco_dias"] = 30
        S.save(d, version=False)
        S.save_pending([x, month(20), month(29), month(31)])
        S.tidy()
        with open(S.PENDING_FILE, encoding="utf-8") as f:
            self.assertEqual([n["id"] for n in json.load(f)["avisos"]], [x["id"], "d20", "d29"], "um mês de férias")
        d["ajustes"]["banco_dias"] = 7
        S.save(d, version=False)
        self.assertEqual([n["id"] for n in S.pending()], [x["id"]])

    # ---- o mesmo gasto uma vez só
    def test_already_launched_by_hand(self):
        S.purchase_arrived(notice())
        self.launch()
        self.assertEqual(self.waiting(), [])
        with S.LOCK:
            d = S.load()
            d["lancamentos"] = []
            S.save(d, version=False)
        self.assertEqual(len(self.waiting()), 1, "apagou o lançamento: o aviso volta")
        self.launch(pago=False)
        self.assertEqual(len(self.waiting()), 1, "a conta que está a pagar ainda precisa da pessoa")

    def test_already_waiting_from_the_bank_or_the_bill(self):
        S.purchase_arrived(notice())
        line = {"tipo": "despesa", "descricao": "PADARIA LUME", "valor": 32.4, "data": (datetime.now() + timedelta(days=1)).date().isoformat(), "banco": "Banco Lua", "cartao": True}
        for source in ("banco", ""):
            with self.subTest(source=source):
                S._write_emails({"itens": [{"id": "a" * 12, "origem": source, "estado": "conferir", "resultado": {"lancamentos": [line], "investimentos": []}}], "vistos": []})
                self.assertEqual(self.waiting(), [])
        S._write_emails({"itens": [], "vistos": []})
        S.purchase_arrived(notice("Compra de R$ 32,40 APROVADA em PADARIA LUME", title="Compra aprovada", s=5))
        self.assertEqual((self.waiting(), len(self.lines())), ([], 1), "o banco mandou dois avisos do mesmo gasto")

    # ---- a resposta
    def test_yes_teaches_the_next_ones(self):
        S.purchase_arrived(notice(s=-7200))
        S.purchase_arrived(notice("Passou R$ 9,00 no cartão final 1234: CAFÉ DO BETO", s=-3600))
        S.purchase_arrived(notice("Saída de R$ 77,00 no cartão final 1234", title="Outro jeito", s=-60))
        first = self.waiting()[-1]
        self.launch(descricao="Padaria")
        r = S.answer({"id": first["id"], "resposta": "compra", "loja": "Padaria", "cartao": True})
        self.assertEqual([x["valor"] for x in r["compras"]["nao_entendidos"]], [77], "o outro jeito continua esperando")
        self.assertEqual([(x["valor"], x["banco"], x["cartao"], x["pessoa"]) for x in self.lines()], [(9, "Banco Lua", True, "Ana Maria")], "o igual foi para a conferência")
        [learned] = r["compras"]["aprendidos"]
        self.assertEqual((learned["banco"], learned["forma"], learned["compra"]), ("Banco Lua", "cartao usado passou R$ no cartao final …", True))
        eid = S.purchase_arrived(notice("Passou R$ 15,00 no cartão final 9999: LOJA LUME", s=5))
        self.assertEqual((eid, [x["valor"] for x in self.lines()]), (self.items()[0]["id"], [9, 15]))
        S.purchase_arrived(notice("Passou R$ 16,00 no cartão final 9999: LOJA LUME", app="com.itau.app", s=9))
        self.assertEqual([x["valor"] for x in self.waiting()], [16, 77], "de outro banco, pergunta")
        self.assertIsNone(S.purchase_arrived(notice("Passou R$ 17,00 no cartão final 9999: LOJA LUME, cancelada", s=12)), "o que a tabela descarta não volta pelo aprendido")
        self.assertEqual(len(self.lines()), 2)

    def test_the_account_kind_of_the_answer(self):
        S.purchase_arrived(notice("Você enviou R$ 30,00 para Beto Exemplo", title="Pix enviado"))
        S.answer({"id": self.waiting()[0]["id"], "resposta": "compra", "loja": "Beto", "cartao": False})
        S.purchase_arrived(notice("Você enviou R$ 45,00 para Loja Lume", title="Pix enviado", s=9))
        self.assertEqual([(x["descricao"], x["valor"], x["cartao"]) for x in self.lines()], [("Loja Lume", 45, False)])

    def test_no_hides_that_shape(self):
        S.purchase_arrived(notice(s=-3600))
        S.purchase_arrived(notice("Passou R$ 9,00 no cartão final 1234: CAFÉ DO BETO"))
        S.answer({"id": self.waiting()[0]["id"], "resposta": "nao"})
        S.purchase_arrived(notice("Passou R$ 15,00 no cartão final 1234: LOJA LUME", s=5))
        self.assertEqual((self.waiting(), self.lines()), ([], []))
        [learned] = S.learned()
        self.assertFalse(learned["compra"])
        r = S.answer({"esquecer": learned["id"]})
        self.assertEqual(r["compras"]["aprendidos"], [])
        S.purchase_arrived(notice("Passou R$ 16,00 no cartão final 1234: LOJA LUME", s=9))
        self.assertEqual(len(self.waiting()), 1, "esquecido, volta a perguntar")

    def test_a_shape_that_says_nothing_is_not_learned(self):
        text = "R$ 30,00 em PADARIA LUME 01/02 14:20"
        S.purchase_arrived(notice(text, title="Loja"))
        S.answer({"id": self.waiting()[0]["id"], "resposta": "nao"})
        self.assertEqual((self.waiting(), S.learned()), ([], []))

    def test_dismiss_all_and_the_strange_answers(self):
        S.purchase_arrived(notice())
        S.answer({"id": "não existe", "resposta": "nao"})
        self.assertEqual(len(self.waiting()), 1, "respondido noutro aparelho: nada muda")
        for body in ({}, {"resposta": "talvez"}, {"dispensar": "um"}):
            with self.assertRaises(ValueError):
                S.answer(body)
        self.assertEqual(S.answer({"dispensar": "todos"})["compras"]["nao_entendidos"], [])
        self.assertEqual((S.learned(), os.path.exists(S.PENDING_FILE)), ([], False), "dispensar não ensina")

    # ---- o prazo e a tabela nova
    def test_seven_days(self):
        S.purchase_arrived(notice())
        self.assertEqual((len(S.pending(datetime.now() + timedelta(days=6))), S.pending(datetime.now() + timedelta(days=8))), (1, []))
        x = self.waiting()[0]
        S.save_pending([dict(x, quando=(datetime.now() - timedelta(days=8)).isoformat(timespec="seconds"))])
        self.assertEqual(self.waiting(), [])
        self.assertTrue(os.path.exists(S.PENDING_FILE))
        S.tidy()
        self.assertFalse(os.path.exists(S.PENDING_FILE), "o texto sai do disco mesmo que ninguém abra o app")
        S.tidy()

    def test_the_deadline_holds_when_the_data_does_not_open(self):
        S.purchase_arrived(notice())
        x = self.waiting()[0]
        S.save_pending([x, dict(x, id="velho", quando=(datetime.now() - timedelta(days=61)).isoformat(timespec="seconds"))])
        with mock.patch.object(S.store, "read_correctly", side_effect=S.store.DataError()):
            S.tidy_quietly()
        with open(S.PENDING_FILE, encoding="utf-8") as f:
            self.assertEqual([n["id"] for n in json.load(f)["avisos"]], [x["id"]], "o que ainda vale fica")
        with mock.patch.object(S.store, "read_correctly", side_effect=OSError("Passou R$ 32,40")):
            S.tidy_quietly()
        self.assertEqual(self.logged[-1], "Avisos do banco: OSError", "o registro não leva o texto do erro")

    def test_the_key_turned_off_erases_the_texts(self):
        S.purchase_arrived(notice())
        self.adjust(compras=False)
        self.assertEqual(self.waiting(), [])
        S.tidy()
        self.assertFalse(os.path.exists(S.PENDING_FILE))

    def test_a_new_table_reads_what_was_waiting(self):
        with open(os.path.join(ROOT, "app", "tables", "bank-notices.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        self.addCleanup(C.use_table, data)
        S.purchase_arrived(notice())
        S.purchase_arrived(notice("Saída de R$ 77,00 no cartão final 1234", title="Outro jeito", s=5))
        S.tidy()
        self.assertEqual(len(self.waiting()), 2, "a mesma tabela não muda nada")
        C.use_table(dict(data, compra=[*data["compra"], "passou"], feita=[*data["feita"], "cartao usado"], nao_saiu=[*data["nao_saiu"], "outro jeito"]))
        S.tidy()
        self.assertEqual((self.waiting(), [(x["valor"], x["banco"], x["pessoa"], x["cartao"]) for x in self.lines()]), ([], [(32.4, "Banco Lua", "Ana Maria", True)]))

    def test_a_broken_file(self):
        with open(S.PENDING_FILE, "w", encoding="utf-8") as f:
            f.write('{"avisos": [{"texto": "Passou')
        with open(S.LEARNED_FILE, "w", encoding="utf-8") as f:
            f.write("{")
        self.assertEqual((self.waiting(), S.learned(), os.path.exists(S.PENDING_FILE)), ([], [], False), "o texto cortado também não pode ficar")
        S.save_pending([{"id": "x", "quando": "2026-11-02T09:20:00"}, {"id": "y", "quando": "ontem"}])
        S.save_learned([{"id": "", "app": "a", "banco": "", "forma": "", "compra": True}])
        self.assertEqual((S.pending(datetime(2026, 11, 3)), S.learned()), ([], []))

    # ---- a privacidade
    def test_the_text_never_leaves(self):
        S.purchase_arrived(notice("Passou R$ 32,40 no cartão 5162 3456 7890 1234 CPF 123.456.789-00: PADARIA SEGREDO"))
        self.assertTrue(self.waiting())
        secret = re.compile(r"segredo|32,40|32\.4|5162|123\.456", re.I)
        d = S.load()
        out = {
            "os dados da tela": json.dumps(d, ensure_ascii=False), "o Exportar em planilha": S.generate_csv(d).decode("utf-8", "ignore"), "o CSV": S.generate_entries_csv(d).decode("utf-8", "ignore"),
            "o banco": S.DATABASE.download().decode("latin-1"), "os outros módulos": json.dumps(S.shared_data.notices(d, S.pending_emails(d), unread=len(self.waiting())), ensure_ascii=False),
            "a Conversa": S.chat_extras(d), "a ferramenta": S.email_tool("faturas_do_email", {})[0], "o Agora do CorrerIA": S.use_tool({"nome": "agora"})["texto"],
            "o registro": "\n".join(self.logged),
        }
        with zipfile.ZipFile(io.BytesIO(S.generate_zip(d))) as z:
            out["o ZIP e o backup"] = "\n".join(n + z.read(n).decode("latin-1") for n in z.namelist())
        for where, text in out.items():
            with self.subTest(where):
                self.assertIsNone(secret.search(text), where)
        with open(S.PENDING_FILE, encoding="utf-8") as f:
            self.assertNotRegex(f.read(), "5162|7890|123.456")
        with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
            self.assertIn(os.path.basename(S.PENDING_FILE), f.read().split("backup_exclude:")[1], "fora do backup do Home Assistant")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(os.stat(S.PENDING_FILE).st_mode), 0o600)

    def test_what_was_learned_has_no_value_store_or_name(self):
        S.purchase_arrived(notice("Ana, passou R$ 32,40 no cartão final 1234: PADARIA SEGREDO, titular ANA MARIA"))
        S.answer({"id": self.waiting()[0]["id"], "resposta": "compra", "loja": "Padaria Segredo", "cartao": True})
        with open(S.LEARNED_FILE, encoding="utf-8") as f:
            kept = re.sub(r'"id": "[0-9a-f]+"', "", f.read().lower())  # o id é sorteado, e às vezes traz um 32
            self.assertNotRegex(kept, r"segredo|padaria|\bana\b|maria|32|1234")

    def test_the_count_may_go(self):
        self.assertNotIn("não entendeu", S.email_tool("faturas_do_email", {})[0])
        S.purchase_arrived(notice())
        self.assertIn("1 aviso do banco com valor que o GerencIA não entendeu", S.email_tool("faturas_do_email", {})[0])
        S.purchase_arrived(notice("Saída de R$ 77,00 no cartão final 1234", title="Outro jeito", s=5))
        S.purchase_arrived(notice("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", title="Compra aprovada", s=9))
        text = S.email_tool("faturas_do_email", {})[0]
        self.assertIn("Farmacia Aurora", text)
        self.assertIn("2 avisos do banco com valor que o GerencIA não entendeu", text)
        self.assertIn("não entendeu e que a pessoa responde no Agora: 2", S.chat_extras(S.load()))
        line = next(x for x in json.loads(S.use_tool({"nome": "agora"})["texto"])["linhas"] if "não entendi" in x["texto"])
        self.assertEqual((line["texto"], line["detalhe"]), ("2 avisos do banco que não entendi", "Diga se é compra"))

    def test_start_from_zero(self):
        S.purchase_arrived(notice())
        S.save_learned([{"id": "f1", "app": "a", "banco": "Banco Lua", "forma": "passou R$ no cartao", "compra": True}])
        with mock.patch.object(S, "ASSETS", mock.Mock()):
            S.reset_extras()
        self.assertEqual((os.path.exists(S.PENDING_FILE), len(S.learned())), (False, 1), "o que aprendeu é configuração")

    # ---- os dois caminhos
    @unittest.skipUnless(shutil.which("node") and os.path.isdir(os.path.join(ROOT, "..", "..", "site", "app", "lib")), "sem o Node ou sem o site")
    def test_the_android_app_through_the_site(self):
        """O aplicativo do CorrerIA manda o aviso ao site, que o conta como o sensor do Home Assistant: a compra e o não entendido chegam iguais."""
        code = """
import { Devices } from "./site/app/lib/device.js";
import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "aparelho-")), ana = { id: "s-ana", login: "u-ana", nome: "Ana" }, saiu = [];
const nada = new Proxy(function () {}, { get: () => nada, apply: () => undefined });
const casa = new Proxy({ emitir: (tipo, dados) => saiu.push(dados && dados.new_state) }, { get: (o, k) => o[k] || nada });
const a = new Devices(pasta, { pessoas: { d: { sessoes: [{ id: "s-ana", login: "u-ana" }] }, doLogin: () => true }, casa });
const avisos = JSON.parse(process.argv[1]), agora = Date.now(), estados = [];
for (const [k, x] of avisos.entries()) { a.counted(ana, { marca: "celular-da-ana-0001", conta: ["compras"], avisos: [{ ...x, em: agora - 9000 + k * 1000 }] }); estados.push(a.estado(`sensor.site_${a.idOf("s-ana")}_last_notification`)); }
fs.rmSync(pasta, { recursive: true, force: true });
console.log(JSON.stringify(estados));
process.exit(0);
"""
        sent = [{"pacote": "com.bancolua.app", "titulo": "Compra aprovada", "texto": "Compra de R$ 25,90 APROVADA em FARMACIA AURORA"}, {"pacote": "com.bancolua.app", "titulo": "Cartão usado", "texto": NEW}]
        r = subprocess.run(["node", "--input-type=module", "-e", code, json.dumps(sent)], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=os.path.join(ROOT, "..", ".."))
        self.assertEqual(r.returncode, 0, r.stderr)
        for state in json.loads(r.stdout):
            self.assertTrue(notice_sensors.is_notice(state), "a tela oferece o celular, como um sensor de aviso")
            self.adjust(compras_sensores={state["entity_id"]: ""})
            S.purchase_arrived(state)
        self.assertEqual(([x["descricao"] for x in self.lines()], [x["texto"] for x in self.waiting()]), (["Farmacia Aurora"], ["Cartão usado · Passou R$ 32,40 no cartão final ••••: PADARIA LUME"]))


class Route(unittest.TestCase):
    def test_who_answers(self):
        s = Server()
        self.addCleanup(s.stop)
        code, _, d = s.get("/api/state")
        d["ajustes"]["compras"] = True
        self.assertEqual(s.put("/api/state", d)[0], 200)
        now = datetime.now().isoformat(timespec="seconds")
        with open(os.path.join(s.dirs["data"], "avisos_banco.json"), "w", encoding="utf-8") as f:
            json.dump({"avisos": [{"id": "a1", "app": "com.lua", "banco": "", "pessoa": "", "quando": now, "texto": "Passou R$ 32,40 no cartão final ••••", "loja": "", "valor": 32.4, "total": 32.4, "vezes": 0, "cartao": True}]}, f)
        self.assertEqual([x["id"] for x in s.get("/api/emails")[2]["compras"]["nao_entendidos"]], ["a1"])
        self.assertNotIn("Passou", json.dumps(s.get("/api/rev")[2]) + json.dumps(s.get("/api/state")[2]))
        self.assertEqual(s.post("/api/avisos/banco", {"resposta": "talvez"})[0], 400)
        code, _, r = s.post("/api/avisos/banco", {"id": "a1", "resposta": "nao"})
        self.assertEqual((code, r["compras"]["nao_entendidos"], len(r["compras"]["aprendidos"])), (200, [], 1))


if __name__ == "__main__":
    unittest.main()
