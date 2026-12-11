export const MAX_VAULT_FILES = 200;
export const MAX_VAULT_BYTES = 200 * 1024 * 1024;

export type VaultProblem = 'empty' | null;

/** Hidden segments are skipped, except the Handwriting plugin folder. */
const isHidden = (segments: string[]): boolean => segments.some((s) => s.startsWith('.') && s !== '.handwriting');

/** Paths are relative to the vault: the first segment (the vault folder name) is dropped. */
export function prepareVault(all: File[]): { files: File[]; paths: string[]; hidden: number; problem: VaultProblem } {
  const files: File[] = [];
  const paths: string[] = [];
  for (const file of all) {
    const segments = (file.webkitRelativePath || file.name).split('/').slice(1);
    if (segments.length === 0 || isHidden(segments)) continue;
    files.push(file);
    paths.push(segments.join('/'));
  }
  const problem = files.length === 0 ? 'empty' : null;
  return { files, paths, hidden: all.length - files.length, problem };
}

export interface VaultGroup {
  files: File[];
  paths: string[];
}

const INK_PATH = /^\.handwriting\/([^/]+)\.json$/;
const PAGE_ID = /^handwriting-page-id:\s*([0-9a-f-]{36})\s*$/im;

function readHead(file: File): Promise<string> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result ?? ''));
    reader.onerror = () => resolve('');
    reader.readAsText(file.slice(0, 4096));
  });
}

/**
 * Groups that each fit the server's limits (files and bytes per request), imported one after the other.
 * Links between files are not resolved at import, so a note and its images may sit in different groups.
 * A note and its handwriting file must not: the server pairs them by page id within one request.
 */
export async function splitVault(files: File[], paths: string[]): Promise<VaultGroup[]> {
  const inks = new Map<string, number>();
  files.forEach((_, i) => {
    const m = INK_PATH.exec(paths[i] ?? '');
    if (m) inks.set(m[1]!.toLowerCase(), i);
  });
  const units: number[][] = [];
  const used = new Set<number>();
  for (let i = 0; i < files.length; i++) {
    if (inks.size > 0 && INK_PATH.test(paths[i] ?? '')) continue;
    const unit = [i];
    if (inks.size > 0 && (paths[i] ?? '').toLowerCase().endsWith('.md')) {
      const id = PAGE_ID.exec(await readHead(files[i]!))?.[1]?.toLowerCase();
      const ink = id ? inks.get(id) : undefined;
      if (ink !== undefined && !used.has(ink)) {
        used.add(ink);
        unit.push(ink);
      }
    }
    units.push(unit);
  }
  const orphans = [...inks.values()].filter((i) => !used.has(i));
  units.sort((a, b) => (paths[a[0]!] ?? '').localeCompare(paths[b[0]!] ?? ''));
  // Orphans go last, together, so the server reports them once.
  if (orphans.length > 0) units.push(orphans);

  const groups: VaultGroup[] = [];
  let current: VaultGroup = { files: [], paths: [] };
  let bytes = 0;
  for (const unit of units) {
    const size = unit.reduce((sum, i) => sum + files[i]!.size, 0);
    if (current.files.length > 0 && (current.files.length + unit.length > MAX_VAULT_FILES || bytes + size > MAX_VAULT_BYTES)) {
      groups.push(current);
      current = { files: [], paths: [] };
      bytes = 0;
    }
    for (const i of unit) {
      current.files.push(files[i]!);
      current.paths.push(paths[i]!);
    }
    bytes += size;
  }
  if (current.files.length > 0) groups.push(current);
  return groups;
}
