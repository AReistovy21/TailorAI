import { inlineImageUrl, listAllOfKind } from './api';

const RETRY_MS = 10_000;

let index: Promise<Map<string, string>> | null = null;
let loadedAt = 0;

function load(): Promise<Map<string, string>> {
  loadedAt = Date.now();
  index = listAllOfKind('image')
    .then((items) => {
      const byName = new Map<string, string>();
      for (const f of items) if (!byName.has(f.name.toLowerCase())) byName.set(f.name.toLowerCase(), f.id);
      return byName;
    })
    .catch(() => {
      index = null;
      return new Map<string, string>();
    });
  return index;
}

/** URL of the user's image with this name (any folder, case ignored), or null. A miss re-reads the list at most every 10 s. */
export async function resolveWikiImage(name: string): Promise<string | null> {
  const key = (name.split('/').pop() ?? name).trim().toLowerCase();
  let found = (await (index ?? load())).get(key);
  if (!found && Date.now() - loadedAt > RETRY_MS) found = (await load()).get(key);
  return found ? inlineImageUrl(found) : null;
}
