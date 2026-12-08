import { useEffect, useRef } from 'react';

/**
 * The input level (RMS 0..1) of the microphone, only to draw the dictation waveform.
 * The audio is never recorded or sent anywhere; the words come from the Web Speech API.
 * Without a microphone (or permission) the level stays 0.
 */
export function useMicLevel(active: boolean) {
  const levelRef = useRef(0);
  useEffect(() => {
    levelRef.current = 0;
    if (!active || typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) return;
    let cancelled = false;
    let stream: MediaStream | null = null;
    let ctx: AudioContext | null = null;
    let raf = 0;
    void (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (cancelled || typeof AudioContext === 'undefined') return;
        ctx = new AudioContext();
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 512;
        ctx.createMediaStreamSource(stream).connect(analyser);
        const buf = new Float32Array(analyser.fftSize);
        const tick = () => {
          analyser.getFloatTimeDomainData(buf);
          let sum = 0;
          for (const v of buf) sum += v * v;
          levelRef.current = Math.sqrt(sum / buf.length);
          raf = requestAnimationFrame(tick);
        };
        tick();
      } catch {
        // permission denied or no device: flat waveform
      }
    })();
    return () => {
      cancelled = true;
      cancelAnimationFrame(raf);
      stream?.getTracks().forEach((track) => track.stop());
      void ctx?.close();
      levelRef.current = 0;
    };
  }, [active]);
  return levelRef;
}
