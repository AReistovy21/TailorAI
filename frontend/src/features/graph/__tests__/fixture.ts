import type { ChainRead, NodeRead } from '../api';

const texts = [
  'La derivata di x^n è n x^(n-1).',
  'La derivata di una somma è la somma delle derivate.',
  'La derivata di un prodotto segue la regola di Leibniz: (fg)\' = f\'g + fg\'.',
  'Un limite esiste se i limiti destro e sinistro coincidono.',
  'La derivata è il limite del rapporto incrementale.',
  'Una funzione derivabile in un punto è continua in quel punto.',
  'Il teorema di Lagrange garantisce un punto con derivata pari alla pendenza della secante.',
  'Se la derivata è positiva su un intervallo la funzione è crescente.',
  'Il teorema di Rolle è un caso particolare del teorema di Lagrange.',
  'Un massimo locale interno ha derivata nulla (teorema di Fermat).',
  'L\'integrale definito misura l\'area con segno sotto una curva.',
  'Il teorema fondamentale del calcolo lega derivata e integrale.',
  'Una primitiva di x^n è x^(n+1)/(n+1) per n diverso da -1.',
];

export const fixtureNodes: NodeRead[] = texts.map((text, i) => ({
  id: `n${i}`,
  text,
  quote: `quote ${i}`,
  noteIds: [`note${i % 3}`],
  tags: [],
}));

// last two nodes (n11, n12) and n10 stay chain-less on purpose: they must not drift away
export const fixtureChains: ChainRead[] = [
  { id: 'c0', premiseIds: ['n4'], conclusionId: 'n0', justification: 'j' },
  { id: 'c1', premiseIds: ['n0', 'n1'], conclusionId: 'n2', justification: 'j' },
  { id: 'c2', premiseIds: ['n4'], conclusionId: 'n5', justification: 'j' },
  { id: 'c3', premiseIds: ['n6'], conclusionId: 'n7', justification: 'j' },
  { id: 'c4', premiseIds: ['n6'], conclusionId: 'n8', justification: 'j' },
  { id: 'c5', premiseIds: ['n7', 'n9'], conclusionId: 'n3', justification: 'j' },
];
