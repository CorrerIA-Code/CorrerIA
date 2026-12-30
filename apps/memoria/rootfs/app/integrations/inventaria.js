// Os cômodos e os equipamentos do InventarIA, nos blocos e nas folhas (a ligação é o shared/inventory-link.js). A área Bens de lá
// fica de fora.
import { InventoryLink } from "../shared/inventory-link.js";

export class Inventaria extends InventoryLink {
  constructor(options) {
    super({ app: "MemorIA", ...options });
  }
}
