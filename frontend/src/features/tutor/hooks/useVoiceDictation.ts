import { useCallback, useEffect, useRef, useState } from 'react';

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: SpeechRecognitionResultLike;
  };
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

function getSpeechRecognitionCtor(): SpeechRecognitionConstructor | null {
  if (typeof window === 'undefined') return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

export function useVoiceDictation(onFinalTranscript: (text: string) => void) {
  const ctor = getSpeechRecognitionCtor();
  const isSupported = ctor !== null;

  const [isRecording, setIsRecording] = useState(false);
  const [interimText, setInterimText] = useState('');
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const onFinalRef = useRef(onFinalTranscript);
  onFinalRef.current = onFinalTranscript;

  const stop = useCallback(() => {
    const rec = recognitionRef.current;
    if (rec) {
      rec.stop();
      recognitionRef.current = null;
    }
    setIsRecording(false);
    setInterimText('');
  }, []);

  const toggle = useCallback(() => {
    if (isRecording) {
      stop();
      return;
    }
    const RecognitionCtor = getSpeechRecognitionCtor();
    if (!RecognitionCtor) return;

    const rec = new RecognitionCtor();
    rec.lang = 'it-IT';
    rec.interimResults = true;
    rec.continuous = true;

    rec.onresult = (event) => {
      let interim = '';
      let finalChunk = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const result = event.results[i];
        const transcript = result?.[0]?.transcript ?? '';
        if (result?.isFinal) {
          finalChunk += transcript;
        } else {
          interim += transcript;
        }
      }
      setInterimText(interim.trim());
      if (finalChunk.trim()) {
        onFinalRef.current(finalChunk.trim());
      }
    };

    rec.onerror = () => {
      recognitionRef.current = null;
      setIsRecording(false);
      setInterimText('');
    };

    rec.onend = () => {
      recognitionRef.current = null;
      setIsRecording(false);
      setInterimText('');
    };

    recognitionRef.current = rec;
    setIsRecording(true);
    rec.start();
  }, [isRecording, stop]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
        recognitionRef.current = null;
      }
    };
  }, []);

  return {
    isSupported,
    isRecording,
    interimText,
    toggle,
    stop,
  };
}
