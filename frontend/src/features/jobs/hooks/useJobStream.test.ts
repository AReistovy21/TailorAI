import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';

type Listener = (event: Event) => void;

class MockEventSource {
  static instances: MockEventSource[] = [];

  readonly url: string;
  readonly init: EventSourceInit | undefined;
  readonly close = vi.fn(() => {
    this.closed = true;
  });

  closed = false;
  private listeners = new Map<string, Set<Listener>>();

  constructor(url: string, init?: EventSourceInit) {
    this.url = url;
    this.init = init;
    MockEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: Listener): void {
    const set = this.listeners.get(type) ?? new Set<Listener>();
    set.add(listener);
    this.listeners.set(type, set);
  }

  removeEventListener(type: string, listener: Listener): void {
    this.listeners.get(type)?.delete(listener);
  }

  emit(type: string, data?: string): void {
    const event =
      data !== undefined ? new MessageEvent(type, { data }) : new Event(type);
    const set = this.listeners.get(type);
    if (!set) {
      return;
    }
    for (const listener of set) {
      listener(event);
    }
  }
}

describe('useJobStream', () => {
  beforeEach(() => {
    MockEventSource.instances = [];
    vi.stubGlobal('EventSource', MockEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('returns empty state and does not open EventSource when jobId is missing', () => {
    const { result } = renderHook(() => useJobStream(null));

    expect(MockEventSource.instances).toHaveLength(0);
    expect(result.current.isEmpty).toBe(true);
    expect(result.current.isLoading).toBe(false);
    expect(result.current.isComplete).toBe(false);
    expect(result.current.isError).toBe(false);
  });

  it('opens EventSource with credentials on the Lab job stream endpoint', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));

    expect(MockEventSource.instances).toHaveLength(1);
    expect(MockEventSource.instances[0].url).toBe(`/api/lab/jobs/${jobId}/stream`);
    expect(MockEventSource.instances[0].init).toEqual({ withCredentials: true });
    expect(result.current.isLoading).toBe(true);
    expect(result.current.isEmpty).toBe(false);
  });

  it('updates status, progress, and message on status events', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 45,
          message: 'Elaborazione dati in corso',
        }),
      );
    });

    expect(result.current.isLoading).toBe(false);
    expect(result.current.status).toBe('running');
    expect(result.current.progress).toBe(45);
    expect(result.current.message).toBe('Elaborazione dati in corso');
    expect(source.close).not.toHaveBeenCalled();
  });

  it('marks complete and closes stream on done event', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'done',
        JSON.stringify({
          status: 'succeeded',
          progress: 100,
          message: 'Job completato',
        }),
      );
    });

    expect(result.current.isLoading).toBe(false);
    expect(result.current.isComplete).toBe(true);
    expect(result.current.status).toBe('succeeded');
    expect(result.current.progress).toBe(100);
    expect(result.current.message).toBe('Job completato');
    expect(source.close).toHaveBeenCalledTimes(1);

    // Subsequent connection error after terminal event must not overwrite completed state.
    act(() => {
      source.emit('error');
    });

    expect(result.current.isComplete).toBe(true);
    expect(result.current.isError).toBe(false);
  });

  it('shows error message and closes stream on server error event', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'error',
        JSON.stringify({
          status: 'failed',
          code: 'worker_failed',
          message: 'Simulation crashed',
        }),
      );
    });

    expect(result.current.isLoading).toBe(false);
    expect(result.current.isError).toBe(true);
    expect(result.current.status).toBe('failed');
    // Unknown codes keep the code but show the generic Italian text, never the English one.
    expect(result.current.error).toEqual({
      code: 'worker_failed',
      message: "Si è verificato un errore durante l'esecuzione del job.",
    });
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('follows a cancelled job: status cancelled, then the final error job_cancelled (P1.25)', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'status',
        JSON.stringify({ status: 'cancelled', progress: 40, message: 'Cancelled' }),
      );
    });

    expect(result.current.status).toBe('cancelled');
    expect(result.current.progress).toBe(40);
    expect(result.current.isError).toBe(false);
    expect(source.close).not.toHaveBeenCalled();

    act(() => {
      source.emit(
        'error',
        JSON.stringify({ status: 'failed', code: 'job_cancelled', message: 'The job was cancelled' }),
      );
    });

    expect(result.current.status).toBe('cancelled');
    expect(result.current.progress).toBe(40);
    expect(result.current.error).toEqual({
      code: 'job_cancelled',
      message: 'Il job è stato annullato.',
    });
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('shows generic Italian error and closes stream on connection failure (401/403/404)', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit('error');
    });

    expect(result.current.isLoading).toBe(false);
    expect(result.current.isError).toBe(true);
    expect(result.current.error?.code).toBeNull();
    expect(result.current.error?.message).toContain('Impossibile collegarsi allo stream del job');
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('handles malformed SSE JSON payload and closes stream', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit('status', '{not-valid-json');
    });

    expect(result.current.isError).toBe(true);
    expect(result.current.error?.message).toContain('aggiornamento non valido');
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('closes EventSource on unmount and when jobId changes', () => {
    const firstId = '550e8400-e29b-41d4-a716-446655440000';
    const secondId = '660e8400-e29b-41d4-a716-446655440001';

    const { rerender, unmount } = renderHook(
      ({ id }: { id: string }) => useJobStream(id),
      { initialProps: { id: firstId } },
    );

    const firstSource = MockEventSource.instances[0];
    expect(firstSource.close).not.toHaveBeenCalled();

    rerender({ id: secondId });
    expect(firstSource.close).toHaveBeenCalledTimes(1);
    expect(MockEventSource.instances).toHaveLength(2);
    expect(MockEventSource.instances[1].url).toBe(`/api/lab/jobs/${secondId}/stream`);

    unmount();
    expect(MockEventSource.instances[1].close).toHaveBeenCalledTimes(1);
  });

  it('tracks bytesPerSecond and etaSeconds from status events and keeps null when unknown (P1c.9a)', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 30,
          message: 'Downloading',
          bytesPerSecond: 15000000,
          etaSeconds: 75,
        }),
      );
    });

    expect(result.current.bytesPerSecond).toBe(15000000);
    expect(result.current.etaSeconds).toBe(75);

    act(() => {
      source.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 35,
          message: 'Verifying',
          bytesPerSecond: null,
          etaSeconds: null,
        }),
      );
    });

    expect(result.current.bytesPerSecond).toBeNull();
    expect(result.current.etaSeconds).toBeNull();
  });

  it('collects ordered deduplicated log events and resets them on jobId change (P2.9)', () => {
    const firstId = '550e8400-e29b-41d4-a716-446655440000';
    const secondId = '660e8400-e29b-41d4-a716-446655440001';

    const { result, rerender } = renderHook(
      ({ id }: { id: string | null }) => useJobStream(id),
      { initialProps: { id: firstId } },
    );

    const source = MockEventSource.instances[0];
    expect(result.current.logs).toEqual([]);

    act(() => {
      source.emit('log', JSON.stringify({ seq: 1, line: 'quantizing tensor blk.0' }));
      source.emit('log', JSON.stringify({ seq: 0, line: 'loading model weights' }));
      source.emit('log', JSON.stringify({ seq: 1, line: 'duplicate ignored' }));
    });

    expect(result.current.logs).toEqual([
      { seq: 0, line: 'loading model weights' },
      { seq: 1, line: 'quantizing tensor blk.0' },
    ]);

    rerender({ id: secondId });
    expect(result.current.logs).toEqual([]);
  });

  it('exposes serverErrorMessage from SSE error payload without altering error shape (P2.9)', () => {
    const jobId = '550e8400-e29b-41d4-a716-446655440000';
    const { result } = renderHook(() => useJobStream(jobId));
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'error',
        JSON.stringify({
          status: 'failed',
          code: 'quantization_failed',
          message: 'llama-quantize exited with code 2',
        }),
      );
    });

    expect(result.current.error?.code).toBe('quantization_failed');
    expect(result.current.serverErrorMessage).toBe('llama-quantize exited with code 2');
  });
});
