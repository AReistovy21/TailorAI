import { act, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { JobProgressTracker } from '@/features/jobs/components/JobProgressTracker';

type Listener = (event: Event) => void;

class MockEventSource {
  static instances: MockEventSource[] = [];

  readonly url: string;
  readonly init: EventSourceInit | undefined;
  readonly close = vi.fn();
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

describe('JobProgressTracker', () => {
  beforeEach(() => {
    MockEventSource.instances = [];
    vi.stubGlobal('EventSource', MockEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders Italian empty state when no jobId is provided', () => {
    render(<JobProgressTracker jobId={null} />);

    expect(screen.getByText(/Nessun job selezionato/i)).toBeInTheDocument();
    expect(MockEventSource.instances).toHaveLength(0);
  });

  it('renders loading state while waiting for the first stream event', () => {
    render(<JobProgressTracker jobId="550e8400-e29b-41d4-a716-446655440000" />);

    expect(screen.getByRole('status')).toHaveTextContent('Connessione allo stream del job…');
  });

  it('updates progress bar, status, and message on status events', () => {
    render(<JobProgressTracker jobId="550e8400-e29b-41d4-a716-446655440000" />);
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 62,
          message: 'Calcolo metriche di rischio',
        }),
      );
    });

    expect(screen.getByText('In esecuzione')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '62');
    expect(screen.getByText('62%')).toBeInTheDocument();
    expect(screen.getByText('Calcolo metriche di rischio')).toBeInTheDocument();
  });

  it('renders completed state and closes stream on done event', () => {
    render(<JobProgressTracker jobId="550e8400-e29b-41d4-a716-446655440000" />);
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'done',
        JSON.stringify({
          status: 'succeeded',
          progress: 100,
          message: 'Elaborazione completata',
        }),
      );
    });

    expect(screen.getByText('Completato')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '100');
    expect(screen.getByText('100%')).toBeInTheDocument();
    expect(screen.getByText('Elaborazione completata')).toBeInTheDocument();
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('renders Italian error alert and closes stream on error event', () => {
    render(<JobProgressTracker jobId="550e8400-e29b-41d4-a716-446655440000" />);
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'error',
        JSON.stringify({
          status: 'failed',
          code: 'job_not_found',
          message: 'Job not found',
        }),
      );
    });

    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('Il job non esiste più o non è accessibile.');
    expect(alert).not.toHaveTextContent('Job not found');
    expect(alert).toHaveTextContent('job_not_found');
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('renders generic Italian error alert on connection failure', () => {
    render(<JobProgressTracker jobId="550e8400-e29b-41d4-a716-446655440000" />);
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit('error');
    });

    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('Impossibile collegarsi allo stream del job');
    expect(source.close).toHaveBeenCalledTimes(1);
  });

  it('renders speed and ETA when provided and omits them when null or zero (P1c.9a)', () => {
    render(<JobProgressTracker jobId="550e8400-e29b-41d4-a716-446655440000" />);
    const source = MockEventSource.instances[0];

    act(() => {
      source.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 44,
          message: 'Download',
          bytesPerSecond: 38000000,
          etaSeconds: 112,
        }),
      );
    });

    expect(screen.getByText(/38/)).toBeInTheDocument();
    expect(screen.getByText(/MB\/s/)).toBeInTheDocument();
    expect(screen.getByText(/1 min 52 s/)).toBeInTheDocument();

    act(() => {
      source.emit(
        'status',
        JSON.stringify({
          status: 'running',
          progress: 50,
          message: 'Verifica',
          bytesPerSecond: null,
          etaSeconds: 0,
        }),
      );
    });

    expect(screen.queryByText(/MB\/s|KB\/s|B\/s|GB\/s/)).not.toBeInTheDocument();
    expect(screen.queryByText(/rimasti|NaN/)).not.toBeInTheDocument();
  });
});
