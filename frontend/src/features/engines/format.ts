import type { RegisteredEngine } from './schemas';

// Same rule as the backend (generation service `check_model_kind`), case-sensitive like it.
const SERVER_FORMAT = 'server-defined';
const FOLDER_FORMATS = new Set(['safetensors', 'awq', 'gptq', 'fp8']);

export function isServerDefinedEngine(engine: RegisteredEngine | null | undefined): boolean {
  return Boolean(engine?.weightFormats.includes(SERVER_FORMAT));
}

export function engineTakesFolder(engine: RegisteredEngine): boolean {
  return engine.weightFormats.some((format) => FOLDER_FORMATS.has(format));
}

export function engineTakesFile(engine: RegisteredEngine): boolean {
  return engine.weightFormats.some(
    (format) => format !== SERVER_FORMAT && !FOLDER_FORMATS.has(format),
  );
}
