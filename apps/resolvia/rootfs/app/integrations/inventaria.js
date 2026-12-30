// Os cômodos, os equipamentos e a área Bens do InventarIA, nas tarefas (a ligação é o shared/inventory-link.js).
import { InventoryLink } from "../shared/inventory-link.js";

export class Inventaria extends InventoryLink {
  constructor(options) {
    super({ app: "ResolvIA", bens: () => true, ...options });
  }
}
