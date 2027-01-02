"""Erros de tela que as funções da página mostram sem navegador: a pergunta de cada comprado, quem recebe o aviso, o endereço dos Gráficos. Casa inventada."""
import json
import unittest

from page_functions import HAS_NODE, on_screen

PEOPLE = "AV_PEOPLE = {pessoas: [{id: 'person.ana', nome: 'Ana', celular: true, eu: %s}, {id: 'person.beto', nome: 'Beto', celular: false, eu: false}]}"


@unittest.skipUnless(HAS_NODE, "sem o Node")
class Screen(unittest.TestCase):
    def says(self, cfg, run, **more):
        return on_screen({"cfg": cfg, "run": f"(function(){{ {run} }})()", **more})[0]

    def test_cada_comprado_tem_a_sua_pergunta(self):
        """Três consumíveis na primeira compra, marcados de uma vez: a pergunta passa de um para o outro, e diz os que vêm depois."""
        names = ["Sabão", "Filtro", "Ração"]
        cfg = {"lista": [{"produto": n} for n in names + ["Sal"]], "repor": {"inventario": True}}
        got = self.says(cfg, """
            setMODE('addon'); RESTOCK_KEPT.all = {cronologia:{itens:[]}, inventario:{tem:true, itens:%s.map(function(n){ return {nome:n}; })}};
            var seen = []; purchaseToday(state.lista.slice());
            seen.push([RESTOCK_COMP.produto, RESTOCK_NEXT.map(function(x){ return x.produto; })]);
            restockChooseDur(20, 'dia'); seen.push(RESTOCK_COMP.produto);
            nextBought(); seen.push(RESTOCK_COMP.produto);
            nextBought(); seen.push(RESTOCK_COMP);
            return [seen, state.reposicao.map(function(r){ return [r.nome, r.cada]; })];""" % json.dumps(names))
        self.assertEqual(got, [[["Sabão", ["Filtro", "Ração"]], "Filtro", "Ração", None], [["Sabão", 20]]])

    def test_ligar_o_aviso_marca_quem_ligou(self):
        for me, before, who in (("true", [], ["person.ana"]), ("false", [], ["person.ana"]), ("true", ["person.beto"], ["person.beto"])):
            got = self.says({"baixou_para": before}, PEOPLE % me + "; JUST_ON = 'baixou'; marksWhoTurnedOn(); return state.baixou_para;")
            self.assertEqual(got, who, (me, before))

    def test_as_pessoas_que_chegam_depois_do_toque(self):
        got = self.says({}, "JUST_ON = 'lojas'; var early = marksWhoTurnedOn(); " + PEOPLE % "true" + "; return [early, marksWhoTurnedOn(), state.lojas_para];")
        self.assertEqual(got, [False, True, ["person.ana"]])

    def test_as_tabelas_que_vieram_e_as_que_nao(self):
        says = lambda j: self.says({}, f"return tablesTxt({j});")  # noqa: E731
        self.assertEqual(says("{changed:['Lojas da internet'], failed:1, de:20}"), "Tabela nova: Lojas da internet. Uma não veio: continua valendo a que está aqui")
        self.assertEqual(says("{changed:[], failed:20, de:20}"), "Não consegui buscar agora. Continuam valendo as tabelas que estão aqui.")
        self.assertEqual(says("{changed:[], failed:3, de:20}"), "3 não vieram: continuam valendo as que estão aqui")
        self.assertEqual(says("{changed:['A', 'B'], failed:0, de:20}"), "Tabela nova: A, B")

    def test_o_acabando_por_escrito(self):
        self.assertEqual(self.says({}, "return [3, 1, 0, -2, null].map(function(d){ return soonTxt({r:{dias:d}}); });"),
                         ["Acaba em 3 dias", "Acaba amanhã", "Acaba hoje", "Já deve ter acabado", "Acaba em poucos dias"])

    def test_de_onde_veio_cada_preco(self):
        """Clube, Encarte até, Encarte vencido e Da internet; o do site da loja não diz nada."""
        day = "fmtDayISO.format(new Date(Date.now() + %d * 864e5))"
        got = self.says({}, f"""var until = {day % 3}, gone = {day % -3};
            return [{{clube:true, via:'web'}}, {{via:'encarte', ate:until}}, {{via:'encarte', ate:gone}}, {{via:'encarte'}}, {{via:'web'}}, {{via:'site'}}, {{}}].map(function(y){{
              var s = priceSign(y); return s && s.t.replace(brDate(until).slice(0, 5), 'DIA'); }});""")
        self.assertEqual(got, ["Clube", "Encarte até DIA", "Encarte vencido", "Encarte", "Da internet", None, None])

    def test_a_faixa_dos_precos_velhos(self):
        for days, said in ((3, False), (7, False), (8, True), (22, True)):
            got = self.says({}, f"D.gerado_em = new Date(Date.now() - {days} * 864e5).toISOString(); return pricesAge();")
            self.assertEqual(bool(got), said, days)
        self.assertRegex(got, r"^Preços de \d\d/\d\d, há 22 dias$")

    def test_os_campos_do_novo_item(self):
        """«2» é a quantidade, «1,5 kg» é o quanto; o recado, o dia e a surpresa entram no item, e a data que já passou não."""
        fill = lambda v: self.says({}, f"var it = {{produto:'X'}}, v = Object.assign(fieldsOf(), {v}); var wrong = applyFields(it, v); return wrong ? 'não: ' + wrong.slice(0, 12) : it;")  # noqa: E731
        self.assertEqual(fill("{much:'2', note:' bem maduro '}"), {"produto": "X", "qtd": 2, "recado": "bem maduro"})
        self.assertEqual(fill("{much:'1,5kg'}"), {"produto": "X", "quanto": "1,5 kg"})
        self.assertEqual(fill("{when:'calma'}"), {"produto": "X", "calma": True})
        self.assertEqual(fill("{when:'ano', month:'12'}"), {"produto": "X", "a_partir": "12"})
        self.assertEqual(fill("{when:'dia', day:'25/12/2099'}"), {"produto": "X", "a_partir": "2099-12-25"})
        self.assertEqual(fill("{secret:'25/12/2099'}"), {"produto": "X", "surpresa": {"ate": "2099-12-25"}})
        self.assertEqual([fill(v)[:5] for v in ("{much:'muito'}", "{when:'dia', day:'01/01/2020'}", "{secret:'ontem'}")], ["não: "] * 3)
        self.assertEqual(self.says({}, "var it = {produto:'X', qtd:3, recado:'a', calma:true}; applyFields(it, fieldsOf(it)); return it;"), {"produto": "X", "qtd": 3, "recado": "a", "calma": True}, "abrir e salvar não muda nada")


if __name__ == "__main__":
    unittest.main()
