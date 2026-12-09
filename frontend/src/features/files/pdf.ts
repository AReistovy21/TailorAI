export const MAX_UPLOAD = 50 * 1024 * 1024;

/** Client-side pre-check before the upload; the server validates again. */
export function pdfUploadProblem(file: { name: string; size: number }): 'type' | 'size' | null {
  if (!file.name.toLowerCase().endsWith('.pdf')) return 'type';
  return file.size > MAX_UPLOAD ? 'size' : null;
}
