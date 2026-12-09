// Deterministic demo graph (about 150 nodes in 7 source-note clusters) to see the look
// without an AI key: open the Graph page with ?demo=1.
import type { ChainRead, NodeRead } from './api';

const DEMO_TAGS = [['analisi'], ['algebra', 'esame'], ['fisica'], ['analisi', 'esame'], ['storia'], ['fisica', 'lab'], ['algebra']];

export function generateDemoGraph(count = 150, clusters = 7): { nodes: NodeRead[]; chains: ChainRead[] } {
  const nodes: NodeRead[] = [];
  const chains: ChainRead[] = [];
  const members: string[][] = Array.from({ length: clusters }, () => []);
  for (let i = 0; i < count; i++) {
    const c = i % clusters;
    const id = `d${i}`;
    nodes.push({ id, text: `Concetto ${i + 1} del tema ${c + 1}`, quote: `Citazione ${i + 1}`, noteIds: [`demo-note-${c}`], tags: DEMO_TAGS[c % DEMO_TAGS.length] });
    const own = members[c];
    if (own.length > 0) {
      // pseudo-random but fixed: a premise among the earlier nodes of the cluster, sometimes two
      const p1 = own[(i * 7) % own.length];
      const p2 = own[(i * 3 + 1) % own.length];
      chains.push({ id: `dc${i}`, premiseIds: i % 4 === 0 && p2 !== p1 ? [p1, p2] : [p1], conclusionId: id, justification: 'demo' });
    }
    own.push(id);
  }
  // a few bridges between clusters
  for (let c = 0; c < clusters; c++) {
    const from = members[c][2];
    const to = members[(c + 1) % clusters][5];
    chains.push({ id: `bridge${c}`, premiseIds: [from], conclusionId: to, justification: 'demo' });
  }
  return { nodes, chains };
}
