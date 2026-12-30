// Os lugares da prévia: o Local, como o Google acharia, e as cidades dos alertas da Defesa Civil.
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

export const mockPlaces = {
  async placeOfLocation(local) {
    await wait(300);
    if (/^\d*$/.test(local)) throw new Error("O Google não achou este lugar. Escreva o Local com a rua, o número e a cidade.");
    return { lugar: local, endereco: "Rua das Flores, 120, Centro" };
  },

  async cidadesDaRegiao() {
    return [{ ibge: "5200050", nome: "Abadia de Goiás" }, { ibge: "5208707", nome: "Goiânia" }];
  },
};
