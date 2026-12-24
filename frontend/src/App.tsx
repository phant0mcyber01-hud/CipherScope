import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, hasNativeDesktopBridge } from './api';
import { CommandPalette } from './components/CommandPalette';
import { ExperimentsView } from './components/ExperimentsView';
import { FileStegoView } from './components/FileStegoView';
import { Header, type ActiveView } from './components/Header';
import { IOPane, type OutputTab } from './components/IOPane';
import { OperationsPane } from './components/OperationsPane';
import { RecipePane } from './components/RecipePane';
import { StatusBar } from './components/StatusBar';
import { t } from './i18n';
import type { SamplePreset } from './samples';
import type {
  AnalyzeResult,
  ExperimentRecord,
  Lang,
  MagicResult,
  OperationSpec,
  PipelineResult,
  RecipeStep,
  SavedRecipeRecord,
} from './types';

function makeUid() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function App() {
  const [lang, setLang] = useState<Lang>('ru');
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    try {
      const saved = localStorage.getItem('cipherscope_theme');
      return saved === 'light' ? 'light' : 'dark';
    } catch {
      return 'dark';
    }
  });
  const [view, setView] = useState<ActiveView>('workbench');
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [operations, setOperations] = useState<OperationSpec[]>([]);
  const [pluginCount, setPluginCount] = useState(0);

  const [isDesktop, setIsDesktop] = useState<boolean>(() => {
    try {
      return hasNativeDesktopBridge() || new URLSearchParams(window.location.search).get('mode') === 'desktop';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    const markDesktop = () => setIsDesktop(true);
    if (hasNativeDesktopBridge()) setIsDesktop(true);
    window.addEventListener('pywebviewready', markDesktop);
    return () => window.removeEventListener('pywebviewready', markDesktop);
  }, []);

  const [input, setInput] = useState(
    'Wkh txlfn eurzq ira mxpsv ryhu wkh odcb grj. Zhofrph slojulp wr FlskhuVfrsh.'
  );
  const [steps, setSteps] = useState<RecipeStep[]>([
    {
      uid: 'init-caesar',
      op_id: 'caesar',
      params: { mode: 'decrypt', shift: 3, alphabet: 'EN', custom_alphabet: '' },
      enabled: true,
      breakpoint: false,
    },
  ]);
  const [autoBake, setAutoBake] = useState(true);

  const [pipelineResult, setPipelineResult] = useState<PipelineResult | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [sweepKey, setSweepKey] = useState(0);

  const [analysis, setAnalysis] = useState<AnalyzeResult | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);

  const [magic, setMagic] = useState<MagicResult | null>(null);
  const [magicLoading, setMagicLoading] = useState(false);

  const [activeTab, setActiveTab] = useState<OutputTab>('output');
  const [toast, setToast] = useState<string | null>(null);
  const [undoSteps, setUndoSteps] = useState<RecipeStep[] | null>(null);

  // Save modals
  const [saveExpOpen, setSaveExpOpen] = useState(false);
  const [expTitle, setExpTitle] = useState('');
  const [expTags, setExpTags] = useState('');
  const [expNotes, setExpNotes] = useState('');

  const [saveRecOpen, setSaveRecOpen] = useState(false);
  const [recName, setRecName] = useState('');
  const [recDesc, setRecDesc] = useState('');

  const tr = t(lang);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    const meta = document.getElementById('cs-theme-meta');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#0b0e13' : '#f4f6f9');
    try {
      localStorage.setItem('cipherscope_theme', theme);
    } catch {
      // ignore
    }
  }, [theme]);

  const showToast = useCallback((msg: string, keepUndo = false) => {
    if (!keepUndo) setUndoSteps(null);
    setToast(msg);
    window.setTimeout(() => {
      setToast((cur) => {
        if (cur === msg) {
          setUndoSteps(null);
          return null;
        }
        return cur;
      });
    }, 3600);
  }, []);

  const opMap = useMemo(() => {
    const m = new Map<string, OperationSpec>();
    operations.forEach((o) => m.set(o.id, o));
    return m;
  }, [operations]);

  useEffect(() => {
    api
      .getOperations()
      .then((res) => {
        setOperations(res.operations);
        setPluginCount(res.operations.filter((o) => o.source === 'plugin').length);
      })
      .catch((err) => showToast(`Failed to load operations: ${err.message}`));
  }, [showToast]);

  const executePipeline = useCallback(
    async (curInput = input, curSteps = steps) => {
      setIsRunning(true);
      try {
        const res = await api.runPipeline(curInput, curSteps);
        setPipelineResult(res);
        setSweepKey((k) => k + 1);
      } catch (err) {
        showToast(err instanceof Error ? err.message : 'Pipeline error');
      } finally {
        setIsRunning(false);
      }
    },
    [input, steps, showToast]
  );

  // Global keyboard shortcuts: Ctrl+K Palette, Ctrl+Enter Bake
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      } else if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        e.preventDefault();
        executePipeline();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [executePipeline]);

  // Auto-bake debounce
  const bakeTimer = useRef<number | null>(null);
  useEffect(() => {
    if (!autoBake || operations.length === 0) return;
    if (bakeTimer.current) window.clearTimeout(bakeTimer.current);
    bakeTimer.current = window.setTimeout(() => {
      executePipeline(input, steps);
    }, 170);
    return () => {
      if (bakeTimer.current) window.clearTimeout(bakeTimer.current);
    };
  }, [input, steps, autoBake, operations.length, executePipeline]);

  // Auto-analyze debounce
  const analyzeTimer = useRef<number | null>(null);
  useEffect(() => {
    if (!input.trim()) {
      setAnalysis(null);
      return;
    }
    if (analyzeTimer.current) window.clearTimeout(analyzeTimer.current);
    analyzeTimer.current = window.setTimeout(async () => {
      setAnalysisLoading(true);
      try {
        const res = await api.analyze(input, 'auto');
        setAnalysis(res);
      } catch {
        // ignore silent background errors
      } finally {
        setAnalysisLoading(false);
      }
    }, 320);
    return () => {
      if (analyzeTimer.current) window.clearTimeout(analyzeTimer.current);
    };
  }, [input]);

  const handleAddOp = useCallback((op: OperationSpec) => {
    const defaults: Record<string, string | number | boolean> = {};
    for (const p of op.params) defaults[p.name] = p.default;
    setSteps((prev) => [
      ...prev,
      { uid: makeUid(), op_id: op.id, params: defaults, enabled: true, breakpoint: false },
    ]);
    setView('workbench');
  }, []);

  const handleClearRecipe = useCallback(() => {
    setSteps((prev) => {
      if (prev.length > 0) {
        setUndoSteps(prev);
        showToast(tr.clearedToast, true);
      }
      return [];
    });
  }, [showToast, tr.clearedToast]);

  const handleUndoClear = () => {
    if (undoSteps) {
      setSteps(undoSteps);
      setUndoSteps(null);
      setToast(null);
    }
  };

  const handleAddSuggested = useCallback(
    (opId: string, params: Record<string, string | number | boolean>) => {
      const op = opMap.get(opId);
      const merged: Record<string, string | number | boolean> = {};
      if (op) {
        for (const p of op.params) merged[p.name] = p.default;
      }
      Object.assign(merged, params);
      setSteps((prev) => [
        ...prev,
        { uid: makeUid(), op_id: opId, params: merged, enabled: true, breakpoint: false },
      ]);
      setActiveTab('output');
    },
    [opMap]
  );

  const handleApplyRecipeList = (
    recipe: {
      op_id: string;
      params: Record<string, string | number | boolean>;
      enabled?: boolean;
      breakpoint?: boolean;
    }[]
  ) => {
    const mapped: RecipeStep[] = recipe.map((r) => {
      const op = opMap.get(r.op_id);
      const merged: Record<string, string | number | boolean> = {};
      if (op) {
        for (const p of op.params) merged[p.name] = p.default;
      }
      Object.assign(merged, r.params ?? {});
      return {
        uid: makeUid(),
        op_id: r.op_id,
        params: merged,
        enabled: r.enabled ?? true,
        breakpoint: r.breakpoint ?? false,
      };
    });
    setSteps(mapped);
    setActiveTab('output');
    executePipeline(input, mapped);
  };

  const handleRunMagic = async () => {
    if (!input.trim()) return;
    setView('workbench');
    setActiveTab('magic');
    setMagicLoading(true);
    try {
      const res = await api.magic(input, 'auto');
      setMagic(res);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Magic search failed');
    } finally {
      setMagicLoading(false);
    }
  };

  const handleReloadPlugins = async () => {
    try {
      const res = await api.reloadPlugins();
      setOperations(res.operations);
      const pCount = res.operations.filter((o) => o.source === 'plugin').length;
      setPluginCount(pCount);
      showToast(`Plugins reloaded (${pCount} ops)`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Plugin reload failed');
    }
  };

  const handleLoadSample = (sample: SamplePreset) => {
    setInput(sample.input);
    const mapped: RecipeStep[] = sample.steps.map((s) => ({ ...s, uid: makeUid() }));
    setSteps(mapped);
    setView('workbench');
    setActiveTab('output');
    setMagic(null);
  };

  const handleExportJson = async () => {
    const payload = {
      format: 'cipherscope-recipe/v1',
      name: 'CipherScope Recipe',
      steps: steps.map((s) => ({
        op_id: s.op_id,
        params: s.params,
        enabled: s.enabled,
        breakpoint: s.breakpoint,
      })),
    };
    const jsonStr = JSON.stringify(payload, null, 2);
    const savedViaNative = await api.saveNativeJsonDialog('cipherscope-recipe.json', jsonStr);
    if (savedViaNative !== null) {
      if (savedViaNative) showToast('Pipeline exported');
      return;
    }
    const blob = new Blob([jsonStr], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'cipherscope-recipe.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportJson = (raw: string) => {
    try {
      const parsed = JSON.parse(raw);
      const list = Array.isArray(parsed) ? parsed : parsed.steps;
      if (!Array.isArray(list)) throw new Error('Expected a steps array.');
      handleApplyRecipeList(list);
      showToast('Pipeline imported');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Invalid recipe JSON');
    }
  };

  const handleSaveExperiment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expTitle.trim()) return;
    try {
      await api.createExperiment({
        title: expTitle.trim(),
        input_text: input,
        recipe: steps,
        output_preview: pipelineResult?.output.text ?? '',
        notes: expNotes.trim(),
        tags: expTags.trim(),
      });
      setSaveExpOpen(false);
      setExpTitle('');
      setExpTags('');
      setExpNotes('');
      showToast('Experiment saved');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to save experiment');
    }
  };

  const handleSaveRecipe = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recName.trim()) return;
    try {
      await api.createRecipe(recName.trim(), recDesc.trim(), steps);
      setSaveRecOpen(false);
      setRecName('');
      setRecDesc('');
      showToast('Template saved');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to save template');
    }
  };

  const handleLoadExperiment = (exp: ExperimentRecord) => {
    setInput(exp.input_text);
    handleApplyRecipeList(exp.recipe);
    setView('workbench');
    showToast(`Loaded “${exp.title}”`);
  };

  const handleLoadSavedRecipe = (rec: SavedRecipeRecord) => {
    handleApplyRecipeList(rec.recipe);
    setView('workbench');
    showToast(`Loaded “${rec.name}”`);
  };

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-cs-text lg:h-screen lg:overflow-hidden">
      <Header
        view={view}
        setView={setView}
        lang={lang}
        toggleLang={() => setLang((l) => (l === 'ru' ? 'en' : 'ru'))}
        theme={theme}
        toggleTheme={() => setTheme((th) => (th === 'dark' ? 'light' : 'dark'))}
        autoBake={autoBake}
        setAutoBake={setAutoBake}
        onQuickMagic={handleRunMagic}
        isMagicRunning={magicLoading}
        pluginCount={pluginCount}
        onReloadPlugins={handleReloadPlugins}
        onOpenPalette={() => setPaletteOpen(true)}
        isDesktop={isDesktop}
      />

      {view === 'workbench' ? (
        <main
          id="cs-main-workbench"
          className="grid flex-1 grid-cols-1 lg:min-h-0 lg:grid-cols-[280px_340px_1fr] lg:grid-rows-[minmax(0,1fr)] lg:overflow-hidden"
        >
          <OperationsPane operations={operations} lang={lang} onAdd={handleAddOp} />
          <RecipePane
            steps={steps}
            stepTraces={pipelineResult?.steps ?? []}
            opMap={opMap}
            lang={lang}
            isRunning={isRunning}
            onUpdateParam={(uid, name, val) =>
              setSteps((prev) =>
                prev.map((s) => (s.uid === uid ? { ...s, params: { ...s.params, [name]: val } } : s))
              )
            }
            onMove={(uid, dir) =>
              setSteps((prev) => {
                const idx = prev.findIndex((s) => s.uid === uid);
                const nextIdx = idx + dir;
                if (idx < 0 || nextIdx < 0 || nextIdx >= prev.length) return prev;
                const copy = [...prev];
                const [item] = copy.splice(idx, 1);
                copy.splice(nextIdx, 0, item);
                return copy;
              })
            }
            onReorder={(fromIdx, toIdx) =>
              setSteps((prev) => {
                if (fromIdx < 0 || toIdx < 0 || fromIdx >= prev.length || toIdx >= prev.length)
                  return prev;
                const copy = [...prev];
                const [item] = copy.splice(fromIdx, 1);
                copy.splice(toIdx, 0, item);
                return copy;
              })
            }
            onDuplicate={(uid) =>
              setSteps((prev) => {
                const idx = prev.findIndex((s) => s.uid === uid);
                if (idx < 0) return prev;
                const target = prev[idx];
                const clone: RecipeStep = {
                  ...target,
                  uid: makeUid(),
                  params: { ...target.params },
                };
                const copy = [...prev];
                copy.splice(idx + 1, 0, clone);
                return copy;
              })
            }
            onToggleEnabled={(uid) =>
              setSteps((prev) => prev.map((s) => (s.uid === uid ? { ...s, enabled: !s.enabled } : s)))
            }
            onToggleBreakpoint={(uid) =>
              setSteps((prev) =>
                prev.map((s) => (s.uid === uid ? { ...s, breakpoint: !s.breakpoint } : s))
              )
            }
            onRemove={(uid) => setSteps((prev) => prev.filter((s) => s.uid !== uid))}
            onClear={handleClearRecipe}
            onBake={() => executePipeline(input, steps)}
            onMagic={handleRunMagic}
            onOpenSaveExp={() => setSaveExpOpen(true)}
            onOpenSaveRecipe={() => setSaveRecOpen(true)}
            onExportJson={handleExportJson}
            onImportJson={handleImportJson}
            onOpenPalette={() => setPaletteOpen(true)}
          />
          <IOPane
            input={input}
            setInput={setInput}
            lang={lang}
            result={pipelineResult}
            isRunning={isRunning}
            sweepKey={sweepKey}
            analysis={analysis}
            analysisLoading={analysisLoading}
            magic={magic}
            magicLoading={magicLoading}
            activeTab={activeTab}
            setActiveTab={setActiveTab}
            onRunMagic={handleRunMagic}
            onLoadSample={handleLoadSample}
            onSwapIO={() => {
              const out = pipelineResult?.output;
              if (!out) return;
              if (out.is_binary && out.hex) {
                setInput(out.hex);
                setSteps([
                  {
                    uid: makeUid(),
                    op_id: 'hex_decode',
                    params: {},
                    enabled: true,
                    breakpoint: false,
                  },
                ]);
              } else if (out.text) {
                setInput(out.text);
                setSteps([]);
              }
            }}
            onApplyRecipe={handleApplyRecipeList}
            onAddSuggested={handleAddSuggested}
          />
        </main>
      ) : null}

      {view === 'files' ? (
        <main id="cs-main-workbench" className="flex-1 overflow-y-auto">
          <FileStegoView
            lang={lang}
            onSendToWorkbench={(txt) => {
              setInput(txt);
              setView('workbench');
              setActiveTab('output');
            }}
          />
        </main>
      ) : null}

      {view === 'history' ? (
        <main id="cs-main-workbench" className="flex-1 overflow-y-auto">
          <ExperimentsView
            lang={lang}
            onLoadExperiment={handleLoadExperiment}
            onLoadRecipe={handleLoadSavedRecipe}
          />
        </main>
      ) : null}

      <StatusBar
        lang={lang}
        opsCount={operations.length}
        pluginCount={pluginCount}
        elapsedMs={pipelineResult?.elapsed_ms ?? null}
        isDesktop={isDesktop}
      />

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        operations={operations}
        lang={lang}
        onAddOp={handleAddOp}
        onLoadSample={handleLoadSample}
        onRunMagic={handleRunMagic}
        onClearRecipe={handleClearRecipe}
      />

      {/* Save Experiment Modal */}
      {saveExpOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={tr.saveExp}
          className="cs-anim-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 overscroll-contain"
          onClick={() => setSaveExpOpen(false)}
        >
          <form
            onClick={(e) => e.stopPropagation()}
            onSubmit={handleSaveExperiment}
            className="cs-anim-modal w-full max-w-md space-y-3 rounded-lg border border-borderstrong bg-surface p-4 shadow-xl"
          >
            <h3 className="font-display text-sm font-semibold text-cs-text">{tr.saveExp}</h3>
            <input
              type="text"
              name="experiment_title"
              autoComplete="off"
              aria-label={tr.expTitlePlaceholder}
              required
              value={expTitle}
              onChange={(e) => setExpTitle(e.target.value)}
              placeholder={tr.expTitlePlaceholder}
              className="w-full"
            />
            <input
              type="text"
              name="experiment_tags"
              autoComplete="off"
              aria-label={tr.expTagsPlaceholder}
              value={expTags}
              onChange={(e) => setExpTags(e.target.value)}
              placeholder={tr.expTagsPlaceholder}
              className="w-full"
            />
            <textarea
              rows={3}
              name="experiment_notes"
              aria-label={tr.expNotesPlaceholder}
              value={expNotes}
              onChange={(e) => setExpNotes(e.target.value)}
              placeholder={tr.expNotesPlaceholder}
              className="w-full"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSaveExpOpen(false)}
                className="rounded border border-borderline bg-elevated px-3 py-1.5 text-xs text-cs-text"
              >
                {tr.cancel}
              </button>
              <button
                type="submit"
                className="rounded bg-cobalt px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-600"
              >
                {tr.save}
              </button>
            </div>
          </form>
        </div>
      ) : null}

      {/* Save Recipe Modal */}
      {saveRecOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={tr.saveRecipe}
          className="cs-anim-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 overscroll-contain"
          onClick={() => setSaveRecOpen(false)}
        >
          <form
            onClick={(e) => e.stopPropagation()}
            onSubmit={handleSaveRecipe}
            className="cs-anim-modal w-full max-w-md space-y-3 rounded-lg border border-borderstrong bg-surface p-4 shadow-xl"
          >
            <h3 className="font-display text-sm font-semibold text-cs-text">{tr.saveRecipe}</h3>
            <input
              type="text"
              name="recipe_name"
              autoComplete="off"
              aria-label="Template name"
              required
              value={recName}
              onChange={(e) => setRecName(e.target.value)}
              placeholder="Template name…"
              className="w-full"
            />
            <textarea
              rows={2}
              name="recipe_description"
              aria-label="Template description"
              value={recDesc}
              onChange={(e) => setRecDesc(e.target.value)}
              placeholder="Short description…"
              className="w-full"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSaveRecOpen(false)}
                className="rounded border border-borderline bg-elevated px-3 py-1.5 text-xs text-cs-text"
              >
                {tr.cancel}
              </button>
              <button
                type="submit"
                className="rounded bg-cobalt px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-600"
              >
                {tr.save}
              </button>
            </div>
          </form>
        </div>
      ) : null}

      {toast ? (
        <div
          role="status"
          aria-live="polite"
          className="cs-anim-toast fixed bottom-9 right-4 z-50 flex items-center gap-3 rounded-md border border-borderstrong bg-elevated px-3.5 py-2 text-xs font-medium text-cs-text shadow-xl"
        >
          <span>{toast}</span>
          {undoSteps ? (
            <button
              type="button"
              onClick={handleUndoClear}
              className="font-semibold text-signal hover:underline"
            >
              {tr.undo}
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export default App;
