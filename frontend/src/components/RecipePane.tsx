import { useRef, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  BookmarkPlus,
  ChevronRight,
  CopyPlus,
  Download,
  Eye,
  EyeOff,
  GripVertical,
  Layers,
  OctagonAlert,
  Play,
  Radar,
  Save,
  Trash2,
  Upload,
} from 'lucide-react';
import { CATEGORY_META, t } from '../i18n';
import type { Lang, OperationSpec, ParamSpec, PipelineStepTrace, RecipeStep } from '../types';

interface RecipePaneProps {
  steps: RecipeStep[];
  stepTraces: PipelineStepTrace[];
  opMap: Map<string, OperationSpec>;
  lang: Lang;
  isRunning: boolean;
  onUpdateParam: (uid: string, name: string, value: string | number | boolean) => void;
  onMove: (uid: string, dir: -1 | 1) => void;
  onReorder: (fromIdx: number, toIdx: number) => void;
  onDuplicate: (uid: string) => void;
  onToggleEnabled: (uid: string) => void;
  onToggleBreakpoint: (uid: string) => void;
  onRemove: (uid: string) => void;
  onClear: () => void;
  onBake: () => void;
  onMagic: () => void;
  onOpenSaveExp: () => void;
  onOpenSaveRecipe: () => void;
  onExportJson: () => void;
  onImportJson: (raw: string) => void;
  onOpenPalette: () => void;
}

function ParamControl({
  spec,
  value,
  lang,
  onChange,
}: {
  spec: ParamSpec;
  value: string | number | boolean;
  lang: Lang;
  onChange: (v: string | number | boolean) => void;
}) {
  const label = lang === 'ru' ? spec.label_ru : spec.label;

  if (spec.type === 'boolean') {
    return (
      <label className="flex cursor-pointer items-center gap-2 rounded border border-borderline/70 bg-canvas/60 px-2 py-1.5 text-xs text-cs-text">
        <input
          type="checkbox"
          name={spec.name}
          checked={Boolean(value)}
          onChange={(e) => onChange(e.target.checked)}
          className="h-3.5 w-3.5 accent-blue-600"
        />
        <span className="truncate">{label}</span>
      </label>
    );
  }

  return (
    <label className="flex flex-col gap-1 text-xs">
      <span className="text-[11px] font-medium text-cs-muted">{label}</span>
      {spec.type === 'select' ? (
        <select
          name={spec.name}
          value={String(value ?? spec.default)}
          onChange={(e) => onChange(e.target.value)}
          className="w-full px-2 py-1 text-xs"
        >
          {(spec.options ?? []).map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      ) : spec.type === 'textarea' ? (
        <textarea
          rows={2}
          name={spec.name}
          autoComplete="off"
          spellCheck={false}
          value={String(value ?? '')}
          placeholder={spec.placeholder}
          onChange={(e) => onChange(e.target.value)}
          className="cipher-mono w-full px-2 py-1 font-mono text-xs"
        />
      ) : spec.type === 'number' ? (
        <input
          type="number"
          name={spec.name}
          inputMode="numeric"
          value={value === '' ? '' : Number(value)}
          min={spec.min ?? undefined}
          max={spec.max ?? undefined}
          step={spec.step ?? 1}
          onChange={(e) => onChange(e.target.value === '' ? '' : Number(e.target.value))}
          className="w-full px-2 py-1 font-mono text-xs tabular-nums"
        />
      ) : (
        <input
          type="text"
          name={spec.name}
          autoComplete="off"
          spellCheck={false}
          value={String(value ?? '')}
          placeholder={spec.placeholder}
          onChange={(e) => onChange(e.target.value)}
          className="cipher-mono w-full px-2 py-1 font-mono text-xs"
        />
      )}
    </label>
  );
}

export function RecipePane({
  steps,
  stepTraces,
  opMap,
  lang,
  isRunning,
  onUpdateParam,
  onMove,
  onReorder,
  onDuplicate,
  onToggleEnabled,
  onToggleBreakpoint,
  onRemove,
  onClear,
  onBake,
  onMagic,
  onOpenSaveExp,
  onOpenSaveRecipe,
  onExportJson,
  onImportJson,
  onOpenPalette,
}: RecipePaneProps) {
  const tr = t(lang);
  const fileRef = useRef<HTMLInputElement>(null);
  const [collapsedSteps, setCollapsedSteps] = useState<Record<string, boolean>>({});
  const [dragIdx, setDragIdx] = useState<number | null>(null);

  const handleFileImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    onImportJson(text);
    e.target.value = '';
  };

  return (
    <section
      aria-label={tr.recipe}
      className="flex min-h-0 flex-col overflow-hidden border-b border-borderline bg-surface/80 lg:h-full lg:border-b-0 lg:border-r"
    >
      <div className="flex items-center justify-between border-b border-borderline bg-surface px-3 py-2.5">
        <div className="flex items-center gap-2">
          <h2 className="font-display text-xs font-semibold tracking-tight text-cs-text">{tr.recipe}</h2>
          <span className="tabular-nums rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-cs-muted">
            {steps.length}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onExportJson}
            disabled={steps.length === 0}
            title={tr.exportJson}
            aria-label={tr.exportJson}
            className="flex h-7 w-7 items-center justify-center rounded border border-transparent text-cs-muted hover:border-borderline hover:bg-elevated hover:text-cs-text disabled:opacity-35"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            title={tr.importJson}
            aria-label={tr.importJson}
            className="flex h-7 w-7 items-center justify-center rounded border border-transparent text-cs-muted hover:border-borderline hover:bg-elevated hover:text-cs-text"
          >
            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".json,application/json"
            className="hidden"
            onChange={handleFileImport}
          />
          <button
            type="button"
            onClick={onClear}
            disabled={steps.length === 0}
            title={tr.clear}
            aria-label={tr.clear}
            className="flex h-7 w-7 items-center justify-center rounded border border-transparent text-cs-muted hover:border-rose-500/30 hover:bg-rose-500/12 hover:text-rose-400 disabled:opacity-35"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Pipeline Canvas */}
      <div className="bench-grid-bg max-h-96 overflow-y-auto px-3 py-3 lg:max-h-none lg:flex-1">
        {steps.length === 0 ? (
          <div className="flex h-full min-h-[160px] flex-col items-center justify-center rounded-lg border border-dashed border-borderstrong/60 bg-surface/75 px-5 py-8 text-center">
            <div className="mb-2.5 flex h-9 w-9 items-center justify-center rounded-md border border-borderline bg-elevated text-cs-muted">
              <Layers className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="font-display text-xs font-semibold text-cs-text">{tr.recipeEmptyTitle}</div>
            <p className="mt-1 max-w-[240px] text-[11px] leading-relaxed text-cs-muted">{tr.recipeEmpty}</p>
            <button
              type="button"
              onClick={onOpenPalette}
              className="mt-3 rounded-md border border-borderstrong bg-elevated px-3 py-1 text-[11px] font-medium text-cs-text hover:border-signal"
            >
              Ctrl+K — {tr.quickSearch}
            </button>
          </div>
        ) : (
          <div className="space-y-0">
            {steps.map((step, idx) => {
              const spec = opMap.get(step.op_id);
              const meta = spec ? CATEGORY_META[spec.category] : CATEGORY_META.utility;
              const trace = stepTraces[idx];
              const isCollapsed = Boolean(collapsedSteps[step.uid]);

              return (
                <div key={step.uid} className="cs-anim-step">
                  <div
                    draggable
                    onDragStart={() => setDragIdx(idx)}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={() => {
                      if (dragIdx !== null && dragIdx !== idx) onReorder(dragIdx, idx);
                      setDragIdx(null);
                    }}
                    className={`select-none rounded-md border border-borderline border-l-2 bg-surface transition-opacity duration-150 ${
                      meta.accent
                    } ${step.enabled ? '' : 'opacity-45'} ${
                      step.breakpoint ? 'ring-1 ring-amberlp/70' : ''
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1.5 border-b border-borderline/70 px-2 py-1.5">
                      <div className="flex min-w-0 items-center gap-1">
                        <GripVertical
                          className="h-3.5 w-3.5 shrink-0 cursor-grab text-cs-dim"
                          aria-hidden="true"
                        />
                        {spec && spec.params.length > 0 ? (
                          <button
                            type="button"
                            aria-expanded={!isCollapsed}
                            onClick={() =>
                              setCollapsedSteps((prev) => ({ ...prev, [step.uid]: !prev[step.uid] }))
                            }
                            aria-label="Toggle step parameters"
                            className="rounded p-0.5 text-cs-dim hover:text-cs-text"
                          >
                            <ChevronRight
                              className={`h-3.5 w-3.5 transition-transform duration-150 ${
                                isCollapsed ? '' : 'rotate-90'
                              }`}
                              aria-hidden="true"
                            />
                          </button>
                        ) : null}
                        <span className="rounded bg-elevated px-1.5 py-0.5 font-mono text-[10px] font-medium tabular-nums text-cs-muted">
                          {String(idx + 1).padStart(2, '0')}
                        </span>
                        <span className="truncate text-xs font-medium text-cs-text">
                          {spec ? (lang === 'ru' ? spec.name_ru : spec.name) : step.op_id}
                        </span>
                      </div>

                      <div className="flex shrink-0 items-center gap-0.5">
                        {trace ? (
                          <span
                            className={`mr-1 hidden rounded px-1.5 py-0.5 font-mono text-[10px] tabular-nums sm:inline-block ${
                              trace.status === 'error'
                                ? 'bg-rose-500/15 text-rose-400'
                                : trace.status === 'ok'
                                ? 'bg-elevated text-cs-muted'
                                : 'bg-elevated text-cs-dim'
                            }`}
                          >
                            {trace.status === 'ok' ? `${trace.byte_length} B` : trace.status}
                          </span>
                        ) : null}
                        <button
                          type="button"
                          onClick={() => onMove(step.uid, -1)}
                          disabled={idx === 0}
                          aria-label="Move step up"
                          className="rounded p-1 text-cs-muted hover:bg-elevated hover:text-cs-text disabled:opacity-30"
                        >
                          <ArrowUp className="h-3 w-3" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onMove(step.uid, 1)}
                          disabled={idx === steps.length - 1}
                          aria-label="Move step down"
                          className="rounded p-1 text-cs-muted hover:bg-elevated hover:text-cs-text disabled:opacity-30"
                        >
                          <ArrowDown className="h-3 w-3" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onDuplicate(step.uid)}
                          title={tr.duplicate}
                          aria-label={tr.duplicate}
                          className="rounded p-1 text-cs-muted hover:bg-elevated hover:text-cs-text"
                        >
                          <CopyPlus className="h-3 w-3" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onToggleEnabled(step.uid)}
                          aria-label={step.enabled ? 'Disable step' : 'Enable step'}
                          className={`rounded p-1 hover:bg-elevated ${
                            step.enabled ? 'text-tealok' : 'text-cs-dim'
                          }`}
                        >
                          {step.enabled ? (
                            <Eye className="h-3 w-3" aria-hidden="true" />
                          ) : (
                            <EyeOff className="h-3 w-3" aria-hidden="true" />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => onToggleBreakpoint(step.uid)}
                          title="Breakpoint"
                          aria-label="Toggle breakpoint"
                          className={`rounded p-1 hover:bg-elevated ${
                            step.breakpoint ? 'text-amberlp' : 'text-cs-dim'
                          }`}
                        >
                          <OctagonAlert className="h-3 w-3" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onRemove(step.uid)}
                          aria-label="Remove step"
                          className="rounded p-1 text-cs-muted hover:bg-rose-500/15 hover:text-rose-400"
                        >
                          <Trash2 className="h-3 w-3" aria-hidden="true" />
                        </button>
                      </div>
                    </div>

                    {spec && spec.params.length > 0 && !isCollapsed ? (
                      <div className="cs-anim-drawer grid grid-cols-1 gap-2 bg-elevated/35 px-2.5 py-2 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
                        {spec.params.map((p) => (
                          <ParamControl
                            key={p.name}
                            spec={p}
                            value={step.params[p.name] ?? p.default}
                            lang={lang}
                            onChange={(val) => onUpdateParam(step.uid, p.name, val)}
                          />
                        ))}
                      </div>
                    ) : null}
                  </div>

                  {idx < steps.length - 1 ? (
                    <div className="flex justify-center py-0.5" aria-hidden="true">
                      <div className="h-2.5 w-[1px] bg-borderstrong" />
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Control Deck */}
      <div className="space-y-2 border-t border-borderline bg-surface px-2.5 py-2.5">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onBake}
            disabled={isRunning}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-md bg-cobalt px-3 py-2 text-xs font-semibold text-white hover:bg-blue-600 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
            <span>{tr.bake}</span>
          </button>
          <button
            type="button"
            onClick={onMagic}
            className="flex items-center justify-center gap-1.5 rounded-md border border-borderstrong bg-elevated px-3 py-2 text-xs font-medium text-cs-text hover:border-signal hover:bg-hoverbg"
          >
            <Radar className="h-3.5 w-3.5 text-amberlp" aria-hidden="true" />
            <span>{tr.magic}</span>
          </button>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={onOpenSaveExp}
            className="flex items-center justify-center gap-1.5 rounded-md border border-borderline bg-elevated px-2 py-1.5 text-xs font-medium text-cs-text hover:border-borderstrong"
          >
            <Save className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
            <span>{tr.saveExp}</span>
          </button>
          <button
            type="button"
            onClick={onOpenSaveRecipe}
            disabled={steps.length === 0}
            className="flex items-center justify-center gap-1.5 rounded-md border border-borderline bg-elevated px-2 py-1.5 text-xs font-medium text-cs-text hover:border-borderstrong disabled:opacity-40"
          >
            <BookmarkPlus className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
            <span>{tr.saveRecipe}</span>
          </button>
        </div>
      </div>
    </section>
  );
}
