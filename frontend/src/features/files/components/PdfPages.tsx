import * as pdfjs from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { useEffect, useRef, useState } from 'react';

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

const MAX_WIDTH = 900;

/** Draws every page of a PDF as a canvas in the app's own style (no browser viewer). */
export function PdfPages({ url, label, failed }: { url: string; label: string; failed: string }) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    let live = true;
    const task = pdfjs.getDocument(url);
    (async () => {
      const pdf = await task.promise;
      const width = Math.min(el.clientWidth || MAX_WIDTH, MAX_WIDTH);
      const ratio = window.devicePixelRatio || 1;
      for (let n = 1; n <= pdf.numPages && live; n += 1) {
        const page = await pdf.getPage(n);
        const scale = width / page.getViewport({ scale: 1 }).width;
        const viewport = page.getViewport({ scale: scale * ratio });
        const canvas = document.createElement('canvas');
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        canvas.style.width = `${width}px`;
        canvas.setAttribute('role', 'img');
        canvas.setAttribute('aria-label', `${label} ${n}/${pdf.numPages}`);
        canvas.className = 'mx-auto rounded-xl border bg-white shadow-sm';
        const ctx = canvas.getContext('2d');
        if (!ctx) continue;
        await page.render({ canvasContext: ctx, viewport }).promise;
        if (live) el.appendChild(canvas);
      }
    })().catch(() => live && setError(true));
    return () => {
      live = false;
      void task.destroy();
      el.replaceChildren();
    };
  }, [url, label]);

  return (
    <>
      <div ref={host} className="flex w-full flex-col gap-4" />
      {error ? <p role="alert" className="text-sm text-destructive">{failed}</p> : null}
    </>
  );
}
