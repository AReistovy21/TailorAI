import type { ColabGpuAccelerator } from '@/features/machines/schemas';
import { COLAB_MACHINE_ID } from '@/features/quantization/schemas';

export { COLAB_MACHINE_ID };

/** Default Colab GPU for training when available (prefer T4 over A100). */
export const DEFAULT_COLAB_TRAINING_GPU: ColabGpuAccelerator = 'T4';

/** Elapsed seconds before showing a visible Colab disconnect warning (2 hours). */
export const COLAB_LONG_RUN_WARNING_SECONDS = 2 * 60 * 60;

/** Elapsed seconds before showing a stronger Colab disconnect warning (4 hours). */
export const COLAB_LONG_RUN_CRITICAL_SECONDS = 4 * 60 * 60;
