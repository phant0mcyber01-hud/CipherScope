import type {
  AnalyzeResult,
  ExperimentRecord,
  FileInspectResult,
  MagicResult,
  OperationSpec,
  PipelineResult,
  RecipeStep,
  SavedRecipeRecord,
  StegoResult,
} from './types';

interface PyWebViewBridge {
  is_desktop_ipc: () => Promise<boolean>;
  get_operations: () => Promise<{ operations: OperationSpec[]; plugins: { loaded: unknown[]; failed: unknown[] } }>;
  reload_plugins: () => Promise<{ operations: OperationSpec[]; plugins: { loaded: unknown[]; failed: unknown[] } }>;
  run_pipeline: (input_text: string, steps: unknown[]) => Promise<PipelineResult>;
  analyze: (input_text: string, language: string) => Promise<AnalyzeResult>;
  magic: (input_text: string, language: string, timeout_ms: number) => Promise<MagicResult>;
  inspect_file_base64: (filename: string, b64: string, min_string_len: number, hex_bytes: number) => Promise<FileInspectResult>;
  stego_file_base64: (
    filename: string,
    b64: string,
    channels: string,
    bit_plane: number,
    plane_channel: string,
    max_bytes: number
  ) => Promise<StegoResult>;
  pick_and_inspect_file: (
    min_string_len: number,
    hex_bytes: number
  ) => Promise<{ filename: string; inspect: FileInspectResult; stego: StegoResult | null } | null>;
  refresh_last_stego: (
    channels: string,
    bit_plane: number,
    plane_channel: string,
    max_bytes: number
  ) => Promise<StegoResult | null>;
  pick_text_file: () => Promise<{ filename: string; content: string } | null>;
  save_json_dialog: (default_name: string, json_content: string) => Promise<boolean>;
  list_experiments: (search: string) => Promise<{ experiments: ExperimentRecord[] }>;
  create_experiment: (payload: unknown) => Promise<ExperimentRecord>;
  update_experiment: (id: number, body: unknown) => Promise<ExperimentRecord>;
  delete_experiment: (id: number) => Promise<{ deleted: boolean }>;
  list_recipes: () => Promise<{ recipes: SavedRecipeRecord[] }>;
  create_recipe: (name: string, description: string, recipe: unknown[]) => Promise<SavedRecipeRecord>;
  delete_recipe: (id: number) => Promise<{ deleted: boolean }>;
}

declare global {
  interface Window {
    pywebview?: {
      api?: PyWebViewBridge;
    };
  }
}

export function hasNativeDesktopBridge(): boolean {
  if (typeof window === 'undefined') return false;
  return (
    Boolean(window.pywebview) ||
    (typeof navigator !== 'undefined' && navigator.userAgent.includes('CipherScopeDesktop'))
  );
}

async function getDesktopBridge(): Promise<PyWebViewBridge | null> {
  if (typeof window === 'undefined') return null;
  if (window.pywebview?.api) return window.pywebview.api;
  if (hasNativeDesktopBridge() || window.location.pathname.endsWith('/index.html')) {
    return new Promise((resolve) => {
      const done = () => resolve(window.pywebview?.api ?? null);
      window.addEventListener('pywebviewready', done, { once: true });
      window.setTimeout(done, 1800);
    });
  }
  return null;
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const res = String(reader.result ?? '');
      const comma = res.indexOf(',');
      resolve(comma >= 0 ? res.slice(comma + 1) : res);
    };
    reader.onerror = () => reject(reader.error ?? new Error('Failed to read file'));
    reader.readAsDataURL(file);
  });
}

async function jsonRequest<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err?.detail?.message ?? err?.detail ?? msg;
    } catch {
      // ignore parse errors
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

function serializeSteps(steps: RecipeStep[]) {
  return steps.map((s) => ({
    op_id: s.op_id,
    params: s.params,
    enabled: s.enabled,
    breakpoint: s.breakpoint,
  }));
}

export const api = {
  getOperations: async () => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.get_operations();
    return jsonRequest<{ operations: OperationSpec[]; plugins: { loaded: unknown[]; failed: unknown[] } }>('/api/operations');
  },

  reloadPlugins: async () => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.reload_plugins();
    return jsonRequest<{ operations: OperationSpec[]; plugins: { loaded: unknown[]; failed: unknown[] } }>(
      '/api/plugins/reload',
      { method: 'POST' }
    );
  },

  runPipeline: async (input_text: string, steps: RecipeStep[]) => {
    const bridge = await getDesktopBridge();
    const cleanSteps = serializeSteps(steps);
    if (bridge) return bridge.run_pipeline(input_text, cleanSteps);
    return jsonRequest<PipelineResult>('/api/pipeline/run', {
      method: 'POST',
      body: JSON.stringify({ input_text, steps: cleanSteps }),
    });
  },

  analyze: async (input_text: string, language: 'auto' | 'EN' | 'RU' = 'auto') => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.analyze(input_text, language);
    return jsonRequest<AnalyzeResult>('/api/analyze', {
      method: 'POST',
      body: JSON.stringify({ input_text, language }),
    });
  },

  magic: async (input_text: string, language: 'auto' | 'EN' | 'RU' = 'auto', timeout_ms = 3500) => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.magic(input_text, language, timeout_ms);
    return jsonRequest<MagicResult>('/api/magic', {
      method: 'POST',
      body: JSON.stringify({ input_text, language, timeout_ms, depth: 2, max_results: 12 }),
    });
  },

  pickNativeBinaryFile: async (minStringLen = 4, hexBytes = 2048) => {
    const bridge = await getDesktopBridge();
    if (!bridge) return null;
    return bridge.pick_and_inspect_file(minStringLen, hexBytes);
  },

  refreshNativeStego: async (channels: string, bitPlane: number, planeChannel: string, maxBytes = 512) => {
    const bridge = await getDesktopBridge();
    if (!bridge) return null;
    return bridge.refresh_last_stego(channels, bitPlane, planeChannel, maxBytes);
  },

  pickNativeTextFile: async () => {
    const bridge = await getDesktopBridge();
    if (!bridge) return null;
    return bridge.pick_text_file();
  },

  saveNativeJsonDialog: async (defaultName: string, jsonContent: string): Promise<boolean | null> => {
    const bridge = await getDesktopBridge();
    if (!bridge) return null;
    return bridge.save_json_dialog(defaultName, jsonContent);
  },

  inspectFile: async (file: File, minStringLen = 4, hexBytes = 2048): Promise<FileInspectResult> => {
    const bridge = await getDesktopBridge();
    if (bridge) {
      const b64 = await fileToBase64(file);
      return bridge.inspect_file_base64(file.name, b64, minStringLen, hexBytes);
    }
    const fd = new FormData();
    fd.append('file', file);
    fd.append('min_string_len', String(minStringLen));
    fd.append('hex_bytes', String(hexBytes));
    const res = await fetch('/api/files/inspect', { method: 'POST', body: fd });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err?.detail?.message ?? `HTTP ${res.status}`);
    }
    return res.json() as Promise<FileInspectResult>;
  },

  stegoFile: async (
    file: File,
    channels: string,
    bitPlane: number,
    planeChannel: string,
    maxBytes = 512
  ): Promise<StegoResult> => {
    const bridge = await getDesktopBridge();
    if (bridge) {
      const b64 = await fileToBase64(file);
      return bridge.stego_file_base64(file.name, b64, channels, bitPlane, planeChannel, maxBytes);
    }
    const fd = new FormData();
    fd.append('file', file);
    fd.append('channels', channels);
    fd.append('bit_plane', String(bitPlane));
    fd.append('plane_channel', planeChannel);
    fd.append('max_bytes', String(maxBytes));
    fd.append('include_planes', 'true');
    const res = await fetch('/api/files/stego', { method: 'POST', body: fd });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err?.detail?.message ?? `HTTP ${res.status}`);
    }
    return res.json() as Promise<StegoResult>;
  },

  listExperiments: async (search = '') => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.list_experiments(search);
    return jsonRequest<{ experiments: ExperimentRecord[] }>(`/api/experiments?search=${encodeURIComponent(search)}`);
  },

  createExperiment: async (payload: {
    title: string;
    input_text: string;
    recipe: RecipeStep[];
    output_preview: string;
    notes: string;
    tags: string;
  }) => {
    const clean = { ...payload, recipe: serializeSteps(payload.recipe) };
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.create_experiment(clean);
    return jsonRequest<ExperimentRecord>('/api/experiments', {
      method: 'POST',
      body: JSON.stringify(clean),
    });
  },

  updateExperiment: async (id: number, body: { title?: string; notes?: string; tags?: string }) => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.update_experiment(id, body);
    return jsonRequest<ExperimentRecord>(`/api/experiments/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    });
  },

  deleteExperiment: async (id: number) => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.delete_experiment(id);
    return jsonRequest<{ deleted: boolean }>(`/api/experiments/${id}`, { method: 'DELETE' });
  },

  listRecipes: async () => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.list_recipes();
    return jsonRequest<{ recipes: SavedRecipeRecord[] }>('/api/recipes');
  },

  createRecipe: async (name: string, description: string, recipe: RecipeStep[]) => {
    const clean = serializeSteps(recipe);
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.create_recipe(name, description, clean);
    return jsonRequest<SavedRecipeRecord>('/api/recipes', {
      method: 'POST',
      body: JSON.stringify({ name, description, recipe: clean }),
    });
  },

  deleteRecipe: async (id: number) => {
    const bridge = await getDesktopBridge();
    if (bridge) return bridge.delete_recipe(id);
    return jsonRequest<{ deleted: boolean }>(`/api/recipes/${id}`, { method: 'DELETE' });
  },
};
