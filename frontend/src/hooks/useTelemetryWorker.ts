import { useEffect, useRef, useState } from 'react';
import type { WorkerTelemetryResponse } from '../workers/telemetry.worker';

export type InstantTelemetry = Omit<WorkerTelemetryResponse, 'id'>;

const INITIAL_TELEMETRY: InstantTelemetry = {
  byteLength: 0,
  charLength: 0,
  entropy: 0,
  printableRatio: 0,
  icEn: 0,
  icRu: 0,
  nullBytes: 0,
  highBytes: 0,
};

export function useTelemetryWorker(text: string): InstantTelemetry {
  const [telemetry, setTelemetry] = useState<InstantTelemetry>(INITIAL_TELEMETRY);
  const workerRef = useRef<Worker | null>(null);
  const seqRef = useRef(0);

  useEffect(() => {
    const worker = new Worker(new URL('../workers/telemetry.worker.ts', import.meta.url), {
      type: 'module',
    });
    workerRef.current = worker;
    worker.onmessage = (e: MessageEvent<WorkerTelemetryResponse>) => {
      if (e.data.id === seqRef.current) {
        const { id: _unused, ...rest } = e.data;
        setTelemetry(rest);
      }
    };
    return () => {
      worker.terminate();
      workerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const worker = workerRef.current;
    if (!worker) return;
    const nextId = ++seqRef.current;
    worker.postMessage({ id: nextId, text });
  }, [text]);

  return telemetry;
}
