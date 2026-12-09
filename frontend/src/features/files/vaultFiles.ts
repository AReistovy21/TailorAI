export const MAX_VAULT_FILES = 200;
export const MAX_VAULT_BYTES = 200 * 1024 * 1024;

export type VaultProblem = 'empty' | 'tooMany' | 'tooBig' | null;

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
  const bytes = files.reduce((sum, f) => sum + f.size, 0);
  const problem = files.length === 0 ? 'empty' : files.length > MAX_VAULT_FILES ? 'tooMany' : bytes > MAX_VAULT_BYTES ? 'tooBig' : null;
  return { files, paths, hidden: all.length - files.length, problem };
}
