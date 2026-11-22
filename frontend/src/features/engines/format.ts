import type { InstalledEngine, RegisteredEngine } from './schemas';

// Same rule as the backend (generation service `check_model_kind`), case-sensitive like it.
const SERVER_FORMAT = 'server-defined';
const FOLDER_FORMATS = new Set(['safetensors', 'awq', 'gptq', 'fp8']);

export function isServerDefinedEngine(engine: RegisteredEngine | null | undefined): boolean {
  return Boolean(engine?.weightFormats.includes(SERVER_FORMAT));
}

// P01.15: `managed` serves the model of its active session and takes neither modelFile nor modelName.
export function isSelfServedEngine(engine: RegisteredEngine | null | undefined): boolean {
  return engine?.name === 'managed';
}

export function engineTakesFolder(engine: RegisteredEngine): boolean {
  return engine.weightFormats.some((format) => FOLDER_FORMATS.has(format));
}

export function engineTakesFile(engine: RegisteredEngine): boolean {
  return engine.weightFormats.some(
    (format) => format !== SERVER_FORMAT && !FOLDER_FORMATS.has(format),
  );
}

/**
 * Same rule as the backend engine manager for sessions: a single file whose extension is one
 * of the installed engine's formats (case-insensitive); a session never loads a folder.
 */
export function installedEngineTakesFile(engine: InstalledEngine, fileName: string): boolean {
  const dot = fileName.lastIndexOf('.');
  if (dot < 0) {
    return false;
  }
  const extension = fileName.slice(dot + 1).toLowerCase();
  return engine.supportedFormats.some((format) => format.trim().toLowerCase() === extension);
}
