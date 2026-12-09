import { useCallback, useEffect, useRef, useState } from 'react';
import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { CARD, Notice } from '@/components/ui/page-kit';
import { useT } from '@/lib/i18n';
import { getVoices, segmentAudioUrl, type Podcast } from '../api';
import { clampSegment, filterVoices, loadPrefs, savePrefs, voiceForSpeaker, type Prefs } from '../lib';

const synth = typeof window !== 'undefined' ? window.speechSynthesis : undefined;

/** Reads the script aloud one segment at a time (Chrome cuts long utterances), chained on `onend`. */
export function Player({ podcast, onBack }: { podcast: Podcast; onBack: () => void }) {
  const t = useT();
  const count = podcast.segments.length;
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [prefs, setPrefs] = useState<Prefs>(loadPrefs);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [cloudAvailable, setCloudAvailable] = useState(false);
  const [cloud, setCloud] = useState(false);
  const [cloudFailed, setCloudFailed] = useState(false);
  const audio = useRef<HTMLAudioElement | null>(null);
  const token = useRef(0); // a stale `onend` of a cancelled utterance must not advance
  const lineRefs = useRef<(HTMLLIElement | null)[]>([]);

  useEffect(() => {
    getVoices().then((v) => setCloudAvailable(v.cloud), () => undefined);
  }, []);

  useEffect(() => {
    if (!synth) return;
    const load = () => setVoices(filterVoices(synth.getVoices(), podcast.language));
    load();
    synth.addEventListener?.('voiceschanged', load);
    return () => synth.removeEventListener?.('voiceschanged', load);
  }, [podcast.language]);

  const speak = useCallback(
    (i: number) => {
      token.current += 1;
      const mine = token.current;
      if (cloud) {
        audio.current?.pause();
        const a = new Audio(segmentAudioUrl(podcast.id, i));
        a.playbackRate = prefs.speed;
        a.onended = () => {
          if (token.current !== mine) return;
          if (i + 1 < count) {
            setIndex(i + 1);
            speak(i + 1);
          } else setPlaying(false);
        };
        a.onerror = () => {
          if (token.current !== mine) return;
          setCloudFailed(true);
          setPlaying(false);
        };
        audio.current = a;
        setCloudFailed(false);
        void a.play().catch(() => a.onerror?.(new Event('error')));
        return;
      }
      if (!synth) return;
      synth.cancel();
      const seg = podcast.segments[i];
      const u = new SpeechSynthesisUtterance(seg.text);
      u.lang = podcast.language;
      u.rate = prefs.speed;
      const v = voiceForSpeaker(voices, prefs.voices, seg.speaker);
      if (v) u.voice = v;
      u.onend = () => {
        if (token.current !== mine) return;
        if (i + 1 < count) {
          setIndex(i + 1);
          speak(i + 1);
        } else setPlaying(false);
      };
      u.onerror = () => {
        if (token.current === mine) setPlaying(false);
      };
      synth.speak(u);
    },
    [podcast, prefs, voices, count, cloud],
  );

  const stop = () => {
    token.current += 1;
    synth?.cancel();
    audio.current?.pause();
  };
  useEffect(() => () => stop(), []);
  useEffect(() => {
    lineRefs.current[index]?.scrollIntoView?.({ block: 'nearest' });
  }, [index]);

  const jump = (i: number) => {
    const next = clampSegment(i, count);
    setIndex(next);
    if (playing) speak(next);
  };
  const toggle = () => {
    if (playing) {
      stop();
      setPlaying(false);
    } else {
      setPlaying(true);
      speak(index);
    }
  };
  const update = (p: Prefs) => {
    setPrefs(p);
    savePrefs(p);
    if (playing) {
      stop(); // a change applies at the next play
      setPlaying(false);
    }
  };
  const voiceSelect = (sp: 'A' | 'B', label: string) => (
    <label className="flex items-center gap-2 text-xs">
      {label}
      <select
        value={prefs.voices[sp] ?? ''}
        onChange={(e) => update({ ...prefs, voices: { ...prefs.voices, [sp]: e.target.value || undefined } })}
        className="rounded-lg border bg-background px-2 py-1 text-xs"
      >
        <option value="">{t.podcasts.default}</option>
        {voices.map((v) => <option key={v.name} value={v.name}>{v.name}</option>)}
      </select>
    </label>
  );

  return (
    <section aria-label={podcast.title} className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-title text-xl">{podcast.title}</h2>
        <Button size="sm" variant="ghost" onClick={onBack}>{t.podcasts.back}</Button>
      </div>
      {synth || cloudAvailable ? (
        <div className={`${CARD} space-y-3`}>
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="outline" aria-label={t.podcasts.prev} onClick={() => jump(index - 1)}><SkipBack className="h-4 w-4" /></Button>
            <Button size="sm" aria-label={playing ? t.podcasts.pause : t.podcasts.resume} onClick={toggle}>
              {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            </Button>
            <Button size="sm" variant="outline" aria-label={t.podcasts.next} onClick={() => jump(index + 1)}><SkipForward className="h-4 w-4" /></Button>
            <span className="text-xs tabular-nums text-muted-foreground">{t.podcasts.progress.replace('{n}', String(index + 1)).replace('{m}', String(count))}</span>
          </div>
          {cloudAvailable ? (
            <div className="space-y-1">
              <label className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={cloud} onChange={(e) => { stop(); setPlaying(false); setCloud(e.target.checked); }} />
                {t.podcasts.cloudVoices}
              </label>
              <Notice role="status">{t.podcasts.cloudNotice}</Notice>
              {cloudFailed ? <Notice>{t.podcasts.cloudError}</Notice> : null}
            </div>
          ) : null}
          <div className="flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-2 text-xs">
              {t.podcasts.speed} {prefs.speed.toFixed(1)}x
              <input type="range" min={0.8} max={1.5} step={0.1} value={prefs.speed} onChange={(e) => update({ ...prefs, speed: Number(e.target.value) })} />
            </label>
            {cloud ? null : voiceSelect('A', t.podcasts.voiceA)}
            {!cloud && podcast.style === 'dialogue' ? voiceSelect('B', t.podcasts.voiceB) : null}
          </div>
        </div>
      ) : (
        <Notice>{t.podcasts.noSpeech}</Notice>
      )}
      <h3 className="text-sm font-medium">{t.podcasts.transcript}</h3>
      <ol className="max-h-[50vh] space-y-1 overflow-y-auto">
        {podcast.segments.map((s, i) => (
          <li key={i} ref={(el) => { lineRefs.current[i] = el; }}>
            <button
              type="button"
              aria-current={i === index}
              onClick={() => jump(i)}
              className={`w-full rounded-lg px-3 py-2 text-left text-sm ${i === index ? 'bg-accent font-medium' : 'hover:bg-accent/50'}`}
            >
              {podcast.style === 'dialogue' ? <span className="mr-2 text-xs text-muted-foreground">{s.speaker}</span> : null}
              {s.text}
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}
