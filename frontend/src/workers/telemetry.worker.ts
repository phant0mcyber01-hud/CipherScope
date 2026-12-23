/// <reference lib="webworker" />

export interface WorkerTelemetryRequest {
  id: number;
  text: string;
}

export interface WorkerTelemetryResponse {
  id: number;
  byteLength: number;
  charLength: number;
  entropy: number;
  printableRatio: number;
  icEn: number;
  icRu: number;
  nullBytes: number;
  highBytes: number;
}

const encoder = new TextEncoder();

function computeInstantTelemetry(text: string): Omit<WorkerTelemetryResponse, 'id'> {
  const bytes = encoder.encode(text);
  const byteLength = bytes.length;
  const charLength = text.length;

  if (byteLength === 0) {
    return {
      byteLength: 0,
      charLength: 0,
      entropy: 0,
      printableRatio: 0,
      icEn: 0,
      icRu: 0,
      nullBytes: 0,
      highBytes: 0,
    };
  }

  const freq = new Uint32Array(256);
  let printable = 0;
  let nullBytes = 0;
  let highBytes = 0;

  for (let i = 0; i < byteLength; i++) {
    const b = bytes[i];
    freq[b]++;
    if (b === 0) nullBytes++;
    else if (b >= 128) highBytes++;
    if ((b >= 32 && b <= 126) || b === 9 || b === 10 || b === 13) printable++;
  }

  let entropy = 0;
  for (let i = 0; i < 256; i++) {
    const c = freq[i];
    if (c > 0) {
      const p = c / byteLength;
      entropy -= p * Math.log2(p);
    }
  }

  // Fast EN & RU Index of Coincidence
  const enCounts = new Uint32Array(26);
  const ruCounts = new Uint32Array(33);
  let enTotal = 0;
  let ruTotal = 0;

  const sampleLimit = Math.min(charLength, 65536);
  for (let i = 0; i < sampleLimit; i++) {
    const code = text.charCodeAt(i);
    if (code >= 65 && code <= 90) {
      enCounts[code - 65]++;
      enTotal++;
    } else if (code >= 97 && code <= 122) {
      enCounts[code - 97]++;
      enTotal++;
    } else if (code >= 0x0410 && code <= 0x042f) {
      ruCounts[code - 0x0410]++;
      ruTotal++;
    } else if (code >= 0x0430 && code <= 0x044f) {
      ruCounts[code - 0x0430]++;
      ruTotal++;
    } else if (code === 0x0401 || code === 0x0451) {
      ruCounts[32]++;
      ruTotal++;
    }
  }

  let icEn = 0;
  if (enTotal > 1) {
    let num = 0;
    for (let i = 0; i < 26; i++) {
      const c = enCounts[i];
      num += c * (c - 1);
    }
    icEn = num / (enTotal * (enTotal - 1));
  }

  let icRu = 0;
  if (ruTotal > 1) {
    let num = 0;
    for (let i = 0; i < 33; i++) {
      const c = ruCounts[i];
      num += c * (c - 1);
    }
    icRu = num / (ruTotal * (ruTotal - 1));
  }

  return {
    byteLength,
    charLength,
    entropy,
    printableRatio: printable / byteLength,
    icEn,
    icRu,
    nullBytes,
    highBytes,
  };
}

self.onmessage = (event: MessageEvent<WorkerTelemetryRequest>) => {
  const { id, text } = event.data;
  const metrics = computeInstantTelemetry(text);
  const response: WorkerTelemetryResponse = { id, ...metrics };
  self.postMessage(response);
};
