"""As escolhas em botões que ainda não tinham o ícone. Confere na fonte da página."""
import re
import unittest

from support import read_screen


class ChoiceIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = read_screen()

    def test_cada_escolha_com_o_icone(self):
        for excerpt in (
            # o Onde comprar e a Lista do Novo item
            "${icPick(o[2])}<span>${o[1]}</span>",
            "[['', 'Automático', T_IC.zap]].concat(cs.map(function(c){ return [c, DEPARTMENTS[c], IC_PICK[c]]; }))",
            "[l.id, l.nome, icList(l.id)]",  # O emoji da lista, ou o IC_PICK.lista
            # Mover itens
            'aria-pressed="${ed.alvo === id}">${icPick(icList(id))}',
            # Alterar os selecionados (na janela, com as escolhas da família, .seg.choices)
            "bt('setor', '', 'Manter', IC_SAME)}${bt('setor', 'auto', 'Automático', T_IC.zap)",
            "bt('setor', s, DEPARTMENTS[s], IC_PICK[s])", "bt('lista', '', 'Manter', IC_SAME)", "bt('lista', l.id, l.nome, icList(l.id))",
            "function icList(id){ var l = listObj(id); return l && l.icone || IC_PICK.lista; }",
            # As Ações do item, o A cada da Nova reposição e o Tipo de loja da Nova loja (eram caixas de seleção)
            "choicesHtml(sectorOptions(cs), s)", "cap(RESTOCK_UNIT[k][1]), IC_PICK.cal]", "[x.id, x.singular, IC_PICK[x.id]]",

            "${icPick(ic)}<span>${name}</span></button>",
            # o Roteiro, a Reposição e o Desconto fixo
            "${drawIcon(m ? T_IC.pin : IC_PICK.online, 'b-ic')}${m ? stopsTxt(m) : 'Só online'}",
            # Todo prazo em botões (a enable_due_date): o calendário, o x do Nunca e o lápis do Outro; O lugar das distâncias
            "ic:!x.n ? (c.zero ? IC_PICK.lista : IC_PICK.nunca) : c.ic ? c.ic() : x.un === 'km' ? T_IC.pin : IC_PICK.cal}; }).concat({id:'outro', nome:'Outro', ic:T_IC.edit})",
            # O Ordenar por e o Só o que está na lista das Ofertas
            "${icAg(x[2])}<span>${x[1]}</span></button>", "${icPick(IC_PICK.lista)}<span>Só o que está na lista</span></span>",
            "${icPick(T_IC.tag)}<span>${n}%</span></button>", "${icPick(T_IC.edit)}<span>Outro</span></button>",
            # o Pronto da câmera e o Avaliar de novo, pelo começo do texto
            "[/^Pronto$/, 'check'], [/^Avaliar de novo/, 'refresh']",
        ):
            self.assertIn(excerpt, self.p, excerpt)

    def test_os_icones_existem(self):
        for name in ("pin", "check", "zap", "tag", "edit", "refresh"):
            self.assertRegex(self.p, r"(\b" + name + r": |T_IC\." + name + r" = )desenhoSvg\(icons\.[A-Z_]+\)", name)
        for name in ("lista", "cal", "online"):
            self.assertRegex(self.p, r"\b" + name + r":desenhoSvg\(icons\.[A-Z_]+\)", name)
        departments = re.search(r"var DEPARTMENTS = \{([^}]*)\}", self.p).group(1)
        for k in re.findall(r"(\w+):", departments):
            self.assertRegex(self.p, r"\b" + k + r":desenhoSvg\(icons\.[A-Z_]+\)", f"o setor {k} tem o ícone no IC_PICK")

    def test_cada_opcao_da_casa_com_o_seu_desenho(self):
        """Em Interesses, as seis opções tinham o mesmo coração; em Restrições e Nunca mostrar, o mesmo sinal."""
        map_data = re.search(r"var IC_TAG = \{(.*?)\};\n", self.p, re.S).group(1)
        drawing = dict(re.findall(r"(\w+):(desenhoSvg\(icons\.[A-Z_]+\)|IC_PICK\.\w+)", map_data))
        interests = re.findall(r"'(\w+)'", re.search(r"var INTERESTS = \[([^\]]*)\]", self.p).group(1))
        never = re.findall(r"'(\w+)'", re.search(r"var NEVER = \[([^\]]*)\]", self.p).group(1))
        restr = re.findall(r"\{id:'(\w+)'", re.search(r"var RESTR = \[(.*?)\];", self.p).group(1))
        self.assertEqual((len(interests), len(never), len(restr)), (6, 6, 4))
        for group in (interests, never, restr):
            self.assertEqual(len({drawing[k] for k in group}), len(group), group)

    def test_nenhum_css_esconde_o_icone_de_um_botao(self):
        """Por falta de lugar, só o no-clipping.js tira o ícone de um botão, medindo, e por último. Uma regra daqui tirava os do Tema nas telas de até
        380 px. Só as abas podem (no celular, só o nome). O desenho do item (.i-ic) e o do título de um campo (.t-ic) não são o ícone de um botão."""
        css = re.sub(r"/\*.*?\*/", "", "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", self.p, re.S)), flags=re.S)
        some = r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])|(?<![-\w])(?:width|height)\s*:\s*0(?![.\d])"
        bad = [" ".join(sel.split()) for item_list, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if re.search(some, body)
                 for sel in item_list.split(",") if re.search(r"(?:\bsvg|\.(?:pick|b|h)-ic|\.ic)(?![-\w])[^ >+~]*\s*$", sel)]
        self.assertEqual(bad, [".more-tab-row button > svg"])


if __name__ == "__main__":
    unittest.main()
