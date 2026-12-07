import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  COLAB_GPU_ACCELERATORS,
  type ColabGpuAccelerator,
  type ColabGpuChoice,
  type ColabSpec,
} from '../schemas';

export const COLAB_GPU_STORAGE_KEY = 'tailorai.colab.gpu';
const COLAB_GPU_CHANGE_EVENT = 'tailorai:colab-gpu-change';

const ALLOWED_SET = new Set<string>(COLAB_GPU_ACCELERATORS);

export function isColabGpuAccelerator(value: string): value is ColabGpuAccelerator {
  return ALLOWED_SET.has(value);
}

export function extractEligibleColabGpus(specs: readonly ColabSpec[]): ColabGpuAccelerator[] {
  const seen = new Set<ColabGpuAccelerator>();
  const result: ColabGpuAccelerator[] = [];
  for (const spec of specs) {
    if (!spec.eligible || !isColabGpuAccelerator(spec.accelerator)) {
      continue;
    }
    if (seen.has(spec.accelerator)) {
      continue;
    }
    seen.add(spec.accelerator);
    result.push(spec.accelerator);
  }
  return result;
}

function readStoredColabGpu(): ColabGpuChoice | null {
  try {
    const raw = window.localStorage.getItem(COLAB_GPU_STORAGE_KEY);
    if (raw === 'CPU') {
      return 'CPU';
    }
    if (raw && isColabGpuAccelerator(raw)) {
      return raw;
    }
    return null;
  } catch {
    return null;
  }
}

function writeStoredColabGpu(choice: ColabGpuChoice): void {
  try {
    window.localStorage.setItem(COLAB_GPU_STORAGE_KEY, choice);
  } catch {
    // Storage may be unavailable in restricted browser contexts.
  }
}

export interface UseColabGpuResult {
  selectedChoice: ColabGpuChoice;
  selectedAccelerator: ColabGpuAccelerator | undefined;
  selectChoice: (choice: ColabGpuChoice) => void;
}

export function useColabGpu(
  availableGpus: readonly ColabGpuAccelerator[],
  isReady: boolean,
): UseColabGpuResult {
  const [storedChoice, setStoredChoice] = useState<ColabGpuChoice | null>(() => readStoredColabGpu());

  useEffect(() => {
    const syncFromStorage = () => {
      setStoredChoice(readStoredColabGpu());
    };
    window.addEventListener('storage', syncFromStorage);
    window.addEventListener(COLAB_GPU_CHANGE_EVENT, syncFromStorage);
    return () => {
      window.removeEventListener('storage', syncFromStorage);
      window.removeEventListener(COLAB_GPU_CHANGE_EVENT, syncFromStorage);
    };
  }, []);

  const selectedChoice = useMemo<ColabGpuChoice>(() => {
    if (storedChoice === 'CPU') {
      return 'CPU';
    }
    if (storedChoice !== null) {
      if (!isReady) {
        return storedChoice;
      }
      if (availableGpus.includes(storedChoice)) {
        return storedChoice;
      }
      return availableGpus[0] ?? 'CPU';
    }
    return availableGpus[0] ?? 'CPU';
  }, [storedChoice, availableGpus, isReady]);

  const selectChoice = useCallback((choice: ColabGpuChoice) => {
    writeStoredColabGpu(choice);
    setStoredChoice(choice);
    window.dispatchEvent(new Event(COLAB_GPU_CHANGE_EVENT));
  }, []);

  const selectedAccelerator = selectedChoice === 'CPU' ? undefined : selectedChoice;

  return {
    selectedChoice,
    selectedAccelerator,
    selectChoice,
  };
}
