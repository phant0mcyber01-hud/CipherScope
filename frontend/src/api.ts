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

export const api = {
  getOperations: () =>
    jsonRequest<{ operations: OperationSpec[]; plugins: { loaded: unknown[]; failed: unknown[] } }>('/api/operations'),

  reloadPlugins: () =>
    jsonRequest<{ operations: OperationSpec[]; plugins: { loaded: unknown[]; failed: unknown[] } }>('/api/plugins/reload', {
      method: 'POST',
    }),

  runPipeline: (input_text: string, steps: RecipeStep[]) =>
    jsonRequest<PipelineResult>('/api/pipeline/run', {
      method: 'POST',
      body: JSON.stringify({
        input_text,
        steps: steps.map((s) => ({
          op_id: s.op_id,
          params: s.params,
          enabled: s.enabled,
          breakpoint: s.breakpoint,
        })),
      }),
    }),

  analyze: (input_text: string, language: 'auto' | 'EN' | 'RU' = 'auto') =>
    jsonRequest<AnalyzeResult>('/api/analyze', {
      method: 'POST',
      body: JSON.stringify({ input_text, language }),
    }),

  magic: (input_text: string, language: 'auto' | 'EN' | 'RU' = 'auto', timeout_ms = 3500) =>
    jsonRequest<MagicResult>('/api/magic', {
      method: 'POST',
      body: JSON.stringify({ input_text, language, timeout_ms, depth: 2, max_results: 12 }),
    }),

  inspectFile: async (file: File, minStringLen = 4, hexBytes = 2048): Promise<FileInspectResult> => {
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

  listExperiments: (search = '') =>
    jsonRequest<{ experiments: ExperimentRecord[] }>(`/api/experiments?search=${encodeURIComponent(search)}`),

  createExperiment: (payload: {
    title: string;
    input_text: string;
    recipe: RecipeStep[];
    output_preview: string;
    notes: string;
    tags: string;
  }) =>
    jsonRequest<ExperimentRecord>('/api/experiments', {
      method: 'POST',
      body: JSON.stringify({
        ...payload,
        recipe: payload.recipe.map((s) => ({
          op_id: s.op_id,
          params: s.params,
          enabled: s.enabled,
          breakpoint: s.breakpoint,
        })),
      }),
    }),

  updateExperiment: (id: number, body: { title?: string; notes?: string; tags?: string }) =>
    jsonRequest<ExperimentRecord>(`/api/experiments/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  deleteExperiment: (id: number) =>
    jsonRequest<{ deleted: boolean }>(`/api/experiments/${id}`, { method: 'DELETE' }),

  listRecipes: () => jsonRequest<{ recipes: SavedRecipeRecord[] }>('/api/recipes'),

  createRecipe: (name: string, description: string, recipe: RecipeStep[]) =>
    jsonRequest<SavedRecipeRecord>('/api/recipes', {
      method: 'POST',
      body: JSON.stringify({
        name,
        description,
        recipe: recipe.map((s) => ({
          op_id: s.op_id,
          params: s.params,
          enabled: s.enabled,
          breakpoint: s.breakpoint,
        })),
      }),
    }),

  deleteRecipe: (id: number) =>
    jsonRequest<{ deleted: boolean }>(`/api/recipes/${id}`, { method: 'DELETE' }),
};
