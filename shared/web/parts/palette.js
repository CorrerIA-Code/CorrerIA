/* A paleta da família e a Cor do dia. */
// as 12 cores, nesta ordem e com estes nomes, em todos os apps: a cheia (os fundos) e a da letra (os textos no tema claro)
export const PALETA = [['vermelho', 'Vermelho', '#FF5A4F', '#C42A1F'], ['coral', 'Coral', '#FF8A65', '#B23909'], ['laranja', 'Laranja', '#FFA23E', '#A34A07'],
  ['ouro', 'Ouro', '#F2C14E', '#8A6100'], ['verde', 'Verde', '#8BD45F', '#3F7A17'], ['menta', 'Menta', '#4ED3A6', '#0E7A57'],
  ['turquesa', 'Turquesa', '#3CCBDA', '#0B7285'], ['azul', 'Azul', '#62B5FF', '#0B67A8'], ['indigo', 'Índigo', '#8F9BFF', '#3D4BC2'],
  ['lilas', 'Lilás', '#B99BFF', '#6D3FD6'], ['rosa', 'Rosa', '#FF77A9', '#BE185D'], ['grafite', 'Grafite', '#B5B9C2', '#4E5560']]
  .map(([id, nome, fill, ink]) => ({ id, nome, fill, ink }));
export const CORES_ID = PALETA.map(c => c.id);
/* a Cor do dia: as 11 sem o Grafite, na ordem, pelo número do dia da data daqui desde 01/01/1970: a mesma cor o dia todo, em
   todo aparelho e em todos os apps (o servidor faz a mesma conta, e o começo da página também, antes de pintar) */
export const CORES_DIA = CORES_ID.filter(id => id !== 'grafite');
export const numeroDoDia = (d = new Date()) => Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000);
export const corDoDia = d => CORES_DIA[((numeroDoDia(d) % CORES_DIA.length) + CORES_DIA.length) % CORES_DIA.length];
