// shared/admin-only.js (igual nos três apps em Node): só quem administra o Home Assistant importa, restaura e apaga tudo.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { manages, refusal, DONT_KNOW, ONLY_WHO } from "../rootfs/app/shared/admin-only.js";

const HOME = [
  { id: "u-ana", is_owner: true, group_ids: ["system-admin"] },
  { id: "u-carla", is_owner: false, group_ids: ["system-admin"] },
  { id: "u-beto", is_owner: false, group_ids: ["system-users"] },
  { id: "u-davi" },
];
const home = (itemList = HOME) => {
  const requests = [];
  return { pedidos: requests, send: async (m) => (requests.push(m), itemList) };
};

describe("Só quem administra", () => {
  it("quem é dono da casa e quem está no grupo dos administradores pode; os outros, não", async () => {
    const ha = home();
    assert.equal(await manages(ha, "u-ana"), true);
    assert.equal(await manages(ha, "u-carla"), true);
    assert.equal(await manages(ha, "u-beto"), false);
    assert.equal(await manages(ha, "u-davi"), false, "sem os grupos");
    assert.equal(await manages(ha, "u-que-saiu"), false);
    assert.deepEqual(ha.pedidos[0], { type: "config/auth/list" });
  });

  it("sem ninguém identificado, só no modo de desenvolvimento, e sem perguntar ao Home Assistant", async () => {
    const ha = home();
    assert.equal(await manages(ha, ""), false);
    assert.equal(await manages(ha, null, true), true);
    assert.equal(await manages(ha, "u-beto", true), false, "com alguém, vale quem é");
    assert.equal(ha.pedidos.length, 1);
  });

  it("sem a resposta do Home Assistant, não sabe: ninguém apaga na dúvida", async () => {
    assert.equal(await manages({ send: async () => Promise.reject(new Error("caiu")) }, "u-ana"), null);
    assert.equal(
      await manages(
        {
          send() {
            throw new Error("sem conexão");
          },
        },
        "u-ana",
      ),
      null,
    );
    assert.equal(await manages(home(null), "u-ana"), null);
    assert.deepEqual(await refusal(home(null), "u-ana", "zerar"), { code: "unavailable", status: 503, message: DONT_KNOW });
  });

  it("a recusa diz o que só quem administra faz", async () => {
    assert.equal(await refusal(home(), "u-ana", "zerar"), null);
    for (const [action, sentence] of [
      ["importar", "Só quem administra importa dados."],
      ["restaurar", "Só quem administra restaura uma cópia."],
      ["zerar", "Só quem administra apaga tudo."],
      ["listas", "Só quem administra cria listas."],
      ["banco", "Só quem administra baixa o banco de dados."],
    ]) {
      assert.equal(ONLY_WHO[action], sentence);
      assert.deepEqual(await refusal(home(), "u-beto", action), { code: "unauthorized", status: 403, message: sentence });
    }
  });
});
