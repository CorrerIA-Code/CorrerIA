"""Quem abre este módulo (web/parts/access.js, do CorrerIA, do GerencIA e do OdisseIA): a escolha aparece no toque, e os pedidos vão um de cada vez."""
import json
import os
import subprocess
import unittest

SHARED = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOUSE = """
const { editAccess } = await import('./web/parts/access.js');
const names = { a: 'Ana', b: 'Beto', c: 'Tablet' };
const home = { todos: false, quem: ['b'] };  // o que o servidor guarda; a Ana administra
const answer = () => ({ administra: true, todos: home.todos, logins: Object.keys(names).map(id => ({ id, nome: names[id], admin: id === 'a', pode: id === 'a' || home.quem.includes(id) })) });
const sent = [], notices = [], undos = [];
let fails = '';
Object.assign(globalThis, { S: { acesso: answer() }, render: () => {}, toast: (t, undo) => { notices.push(t); undos.push(undo); },
  writeAccess: async c => { sent.push(c); const why = fails; await new Promise(r => setTimeout(r, 5)); if (why) throw new Error(why); Object.assign(home, c); return answer(); } });
const open = () => S.acesso.logins.filter(u => u.pode).map(u => u.id).join('');
const tap = id => editAccess({ quem: S.acesso.logins.filter(u => (u.id === id ? !u.pode : u.pode) && !u.admin).map(u => u.id) }, names[id]);
const out = [];
"""


def run(steps):
    code = HOUSE + steps + "\nconsole.log(JSON.stringify(out));"
    done = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True, cwd=SHARED)
    return json.loads(done.stdout)


class AccessWindow(unittest.TestCase):
    def test_dois_toques_seguidos_valem_os_dois(self):
        out = run("const [x, y] = [tap('b'), tap('c')]; out.push(open()); await x; out.push(open()); await y; out.push(open(), home.quem, sent.length, notices);")
        self.assertEqual(out, ["ac", "ac", "ac", ["c"], 2, ["Beto", "Tablet"]])

    def test_o_desfazer_e_o_que_nao_deu(self):
        out = run("await tap('b'); out.push(home.quem); await undos[0].fazer(); out.push(home.quem, [...notices], undos[1] ?? null);"
                  "fails = 'Sem conexão.'; await Promise.all([tap('b'), tap('c')]); out.push(open(), home.quem, notices.slice(2));"
                  "fails = ''; await editAccess({ todos: true }, 'Todos'); out.push(S.acesso.todos, open());")
        self.assertEqual(out, [[], ["b"], ["Beto", "Desfeito"], None, "ab", ["b"], ["Sem conexão."] * 2, True, "ab"])


if __name__ == "__main__":
    unittest.main()
