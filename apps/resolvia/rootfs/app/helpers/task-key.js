// Como a tarefa é conhecida nos mapas «lista › tarefa › valor»: o nome sem acento, em minúsculas e com um espaço só. O servidor e a tela usam a mesma.
import { fold } from "../shared/text.js";

export const taskKey = (s) => fold(s).slice(0, 255);
