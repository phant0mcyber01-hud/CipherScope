import { memo, useDeferredValue, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowUpDown,
  Check,
  Copy,
  FileUp,
  OctagonAlert,
  Plus,
  Radar,
  Trash2,
} from 'lucide-react';
import { useTelemetryWorker } from '../hooks/useTelemetryWorker';
import { api, hasNativeDesktopBridge } from '../api';
import { t } from '../i18n';
import { SAMPLE_PRESETS, type SamplePreset } from '../samples';
import type { AnalyzeResult, Lang, MagicResult, PipelineResult } from '../types';
import { AnalysisDrawer } from './AnalysisDrawer';
import { RunePad } from './RunePad';

export type OutputTab = 'output' | 'hex' | 'steps' | 'analysis' | 'magic';

interface IOPaneProps {
  input: string;
  setInput: (val: string) => void;
  lang: Lang;
  result: PipelineResult | null;
  isRunning: boolean;
  sweepKey: number;
  analysis: AnalyzeResult | null;
  analysisLoading: boolean;
  magic: MagicResult | null;
  magicLoading: boolean;
  activeTab: OutputTab;
  setActiveTab: (tab: OutputTab) => void;
  onRunMagic: () => void;
  onLoadSample: (sample: SamplePreset) => void;
  onSwapIO: () => void;
  onApplyRecipe: (recipe: { op_id: string; params: Record<string, string | number | boolean> }[]) => void;
  onAddSuggested: (opId: string, params: Record<string, string | number | boolean>) => void;
}

const StructuredHexInspector = memo(function StructuredHexInspector({ hexStr }: { hexStr: string }) {
  const deferredHex = useDeferredValue(hexStr);
  const rows = useMemo(() => {
    const tokens = deferredHex.trim().split(/\s+/).filter(Boolean);
    const out: { offset: string; bytes: string[]; ascii: string }[] = [];
    for (let i = 0; i < tokens.length; i += 16) {
      const slice = tokens.slice(i, i + 16);
      const ascii = slice
        .map((h) => {
          const code = parseInt(h, 16);
          return code >= 32 && code <= 126 ? String.fromCharCode(code) : '·';
        })
        .join('');
      out.push({ offset: i.toString(16).padStart(8, '0'), bytes: slice, ascii });
    }
    return out;
  }, [deferredHex]);

  if (rows.length === 0) {
    return (
      <div translate="no" className="p-4 font-mono text-xs text-cs-dim">
        00000000  (empty stream)
      </div>
    );
  }

  return (
    <div translate="no" className="overflow-x-auto p-3 font-mono text-xs leading-relaxed">
      <table className="w-full border-collapse">
        <thead>
          <tr className="border-b border-borderline text-left text-[10px] tracking-wider text-cs-dim">
            <th className="py-1 pr-4 font-medium">Offset</th>
            <th className="py-1 pr-4 font-medium">00 01 02 03 04 05 06 07  08 09 0A 0B 0C 0D 0E 0F</th>
            <th className="py-1 font-medium">ASCII</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.offset} className="hover:bg-elevated/45">
              <td className="select-none py-0.5 pr-4 tabular-nums text-cs-dim">{row.offset}</td>
              <td className="whitespace-nowrap py-0.5 pr-4">
                {Array.from({ length: 16 }).map((_, idx) => {
                  const b = row.bytes[idx];
                  if (!b) {
                    return (
                      <span key={idx} className="inline-block w-[22px] text-transparent">
                        {'  '}
                      </span>
                    );
                  }
                  const val = parseInt(b, 16);
                  const cls =
                    val === 0
                      ? 'text-cs-dim'
                      : val >= 32 && val <= 126
                      ? 'text-cs-text'
                      : 'text-amberlp';
                  return (
                    <span
                      key={idx}
                      className={`inline-block w-[22px] ${idx === 7 ? 'mr-1.5' : ''} ${cls}`}
                    >
                      {b}
                    </span>
                  );
                })}
              </td>
              <td className="cipher-mono whitespace-pre py-0.5 tracking-widest text-tealok">
                {row.ascii}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
});

export function IOPane({
  input,
  setInput,
  lang,
  result,
  isRunning,
  sweepKey,
  analysis,
  analysisLoading,
  magic,
  magicLoading,
  activeTab,
  setActiveTab,
  onRunMagic,
  onLoadSample,
  onSwapIO,
  onApplyRecipe,
  onAddSuggested,
}: IOPaneProps) {
  const tr = t(lang);
  const [copied, setCopied] = useState(false);
  const [runePadOpen, setRunePadOpen] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  // Off-thread TypeScript Web Worker telemetry (zero main-thread lag)
  const liveTelemetry = useTelemetryWorker(input);

  const outputText = result?.output.text ?? '';
  const outputHex = result?.output.hex ?? '';
  const topDetection = analysis?.detections?.[0] ?? null;

  const liveIc = liveTelemetry.icRu > liveTelemetry.icEn ? liveTelemetry.icRu : liveTelemetry.icEn;

  const handleCopy = async () => {
    const target = activeTab === 'hex' ? outputHex : outputText;
    if (!target) return;
    await navigator.clipboard.writeText(target);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1400);
  };

  const handleLoadTextFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setInput(text);
    e.target.value = '';
  };

  const tabBtn = (id: OutputTab, label: string, badge?: string | number) => {
    const active = activeTab === id;
    return (
      <button
        type="button"
        onClick={() => setActiveTab(id)}
        className={`relative flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-medium whitespace-nowrap ${
          active
            ? 'border-signal text-cs-text'
            : 'border-transparent text-cs-muted hover:text-cs-text'
        }`}
      >
        <span>{label}</span>
        {badge !== undefined && badge !== '' && badge !== 0 ? (
          <span className="tabular-nums rounded bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-cs-muted">
            {badge}
          </span>
        ) : null}
      </button>
    );
  };

  return (
    <div className="flex min-h-0 flex-col overflow-hidden bg-canvas lg:h-full">
      {/* INPUT STREAM */}
      <div className="flex min-h-0 flex-col border-b border-borderline lg:h-[43%]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderline bg-surface px-3 py-2">
          <div className="flex items-center gap-2">
            <h2 className="font-display text-xs font-semibold tracking-tight text-cs-text">{tr.input}</h2>
            <span className="tabular-nums rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-cs-muted">
              {liveTelemetry.charLength} {tr.chars} · {liveTelemetry.byteLength} {tr.bytes}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              aria-expanded={runePadOpen}
              onClick={() => setRunePadOpen((v) => !v)}
              className={`flex items-center gap-1 rounded-md border px-2 py-1 text-xs font-medium ${
                runePadOpen
                  ? 'border-amberlp bg-elevated text-amberlp'
                  : 'border-borderline bg-elevated text-cs-muted hover:border-borderstrong hover:text-cs-text'
              }`}
            >
              <span translate="no" className="font-mono">
                ᚠ
              </span>
              <span>{tr.runePad}</span>
            </button>

            <select
              name="sample_preset"
              aria-label={tr.samples}
              defaultValue=""
              onChange={(e) => {
                const s = SAMPLE_PRESETS.find((x) => x.id === e.target.value);
                if (s) onLoadSample(s);
                e.target.value = '';
              }}
              className="px-2 py-1 text-xs"
            >
              <option value="">{tr.samples}…</option>
              {SAMPLE_PRESETS.map((s) => (
                <option key={s.id} value={s.id}>
                  {lang === 'ru' ? s.label_ru : s.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={async () => {
                if (hasNativeDesktopBridge()) {
                  const picked = await api.pickNativeTextFile();
                  if (picked) setInput(picked.content);
                  return;
                }
                fileRef.current?.click();
              }}
              className="flex items-center gap-1 rounded-md border border-borderline bg-elevated px-2 py-1 text-xs text-cs-text hover:border-borderstrong"
            >
              <FileUp className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
              <span className="hidden sm:inline">{tr.loadFile}</span>
            </button>
            <input ref={fileRef} type="file" className="hidden" onChange={handleLoadTextFile} />

            <button
              type="button"
              onClick={() => setInput('')}
              aria-label="Clear input"
              className="flex h-7 w-7 items-center justify-center rounded-md border border-borderline bg-elevated text-cs-muted hover:border-rose-500/40 hover:text-rose-400"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {runePadOpen ? (
          <RunePad
            lang={lang}
            onInsert={(ch) => setInput(input + ch)}
            onClose={() => setRunePadOpen(false)}
          />
        ) : null}

        <textarea
          name="cipher_input"
          aria-label={tr.input}
          autoComplete="off"
          spellCheck={false}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Paste ciphertext, Base64, Hex, Morse, or Liber Primus runes (ᚠᚢᚦᚩᚱ)…"
          className="cipher-mono min-h-[120px] flex-1 resize-none rounded-none border-0 bg-canvas p-3 font-mono text-sm leading-relaxed text-cs-text placeholder:text-cs-dim focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-signal"
        />

        {/* Instant Web Worker Telemetry Strip */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-borderline bg-surface/90 px-3 py-1 text-[11px] text-cs-muted">
          <div translate="no" className="flex flex-wrap items-center gap-3 font-mono tabular-nums">
            <span className="flex items-center gap-1">
              <Activity className="h-3 w-3 text-signal" aria-hidden="true" />
              <span>H={liveTelemetry.entropy.toFixed(2)} b/B</span>
            </span>
            <span>IC={liveIc.toFixed(4)}</span>
            <span className="text-cs-dim">
              ASCII {Math.round(liveTelemetry.printableRatio * 100)}%
            </span>
          </div>

          {topDetection ? (
            <div className="flex items-center gap-1.5">
              <span className="truncate font-medium text-cs-text">
                {lang === 'ru' ? topDetection.label_ru : topDetection.label}{' '}
                <span className="font-mono tabular-nums text-cs-muted">
                  ({Math.round(topDetection.confidence * 100)}%)
                </span>
              </span>
              {topDetection.suggested_operation ? (
                <button
                  type="button"
                  onClick={() =>
                    onAddSuggested(
                      topDetection.suggested_operation!.op_id,
                      topDetection.suggested_operation!.params
                    )
                  }
                  className="flex items-center gap-0.5 rounded border border-borderstrong bg-elevated px-1.5 py-0.5 text-[10px] font-medium text-cs-text hover:border-signal"
                >
                  <Plus className="h-2.5 w-2.5 text-signal" aria-hidden="true" />
                  <span>{tr.addSuggested}</span>
                </button>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>

      {/* OUTPUT STREAM */}
      <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden lg:h-[57%]">
        {/* Compositor-only 1px execution progress sweep */}
        {sweepKey > 0 ? (
          <div
            key={sweepKey}
            aria-hidden="true"
            className="cs-progress-sweep pointer-events-none absolute inset-x-0 top-0 z-10 h-[1.5px] bg-signal"
          />
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderline bg-surface px-2">
          <div className="flex items-center overflow-x-auto">
            {tabBtn('output', tr.tabOutput)}
            {tabBtn('hex', tr.tabHex)}
            {tabBtn('steps', tr.tabSteps, result?.steps.length ?? 0)}
            {tabBtn('analysis', tr.tabAnalysis, analysis?.detections.length || 0)}
            {tabBtn('magic', tr.tabMagic, magic?.results.length || 0)}
          </div>

          <div className="flex items-center gap-1.5 py-1 pr-1">
            {result ? (
              <span
                translate="no"
                className="tabular-nums rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-cs-muted"
              >
                {result.output.byte_length} {tr.bytes} · {isRunning ? '…' : `${result.elapsed_ms.toFixed(1)} ms`}
              </span>
            ) : null}
            <button
              type="button"
              onClick={onSwapIO}
              disabled={!outputText}
              title={tr.swapIO}
              className="flex items-center gap-1 rounded-md border border-borderline bg-elevated px-2 py-1 text-[11px] font-medium text-cs-text hover:border-borderstrong disabled:opacity-35"
            >
              <ArrowUpDown className="h-3 w-3 text-cs-dim" aria-hidden="true" />
              <span className="hidden sm:inline">{tr.swapIO}</span>
            </button>
            <button
              type="button"
              onClick={handleCopy}
              disabled={!outputText && !outputHex}
              className="flex items-center gap-1 rounded-md border border-borderline bg-elevated px-2 py-1 text-[11px] font-medium text-cs-text hover:border-borderstrong disabled:opacity-35"
            >
              {copied ? (
                <Check className="h-3 w-3 text-tealok" aria-hidden="true" />
              ) : (
                <Copy className="h-3 w-3 text-cs-dim" aria-hidden="true" />
              )}
              <span>{copied ? tr.copied : tr.copy}</span>
            </button>
          </div>
        </div>

        {/* Status banners */}
        {result?.errors && result.errors.length > 0 ? (
          <div className="flex items-center gap-2 border-b border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-400">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Step {result.errors[0].index + 1} ({result.errors[0].op_id}): {result.errors[0].message}
            </span>
          </div>
        ) : null}
        {result?.stopped_at_breakpoint !== null && result?.stopped_at_breakpoint !== undefined ? (
          <div className="flex items-center gap-2 border-b border-amberlp/40 bg-amberlp/10 px-3 py-1.5 text-xs text-amberlp">
            <OctagonAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              {tr.breakpointHit}: #{result.stopped_at_breakpoint + 1}
            </span>
          </div>
        ) : null}

        <div className="flex-1 overflow-y-auto bg-canvas">
          {activeTab === 'output' ? (
            <div className="flex h-full flex-col">
              {result?.output.is_binary ? (
                <div className="border-b border-amberlp/30 bg-amberlp/10 px-3 py-1 text-[11px] text-amberlp">
                  {tr.binaryNotice}
                </div>
              ) : null}
              <textarea
                readOnly
                name="cipher_output"
                aria-label={tr.output}
                value={outputText}
                spellCheck={false}
                placeholder="Output stream…"
                className="cipher-mono min-h-[140px] flex-1 resize-none rounded-none border-0 bg-canvas p-3 font-mono text-sm leading-relaxed text-cs-text placeholder:text-cs-dim focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-signal"
              />
            </div>
          ) : null}

          {activeTab === 'hex' ? <StructuredHexInspector hexStr={outputHex} /> : null}

          {activeTab === 'steps' ? (
            <div className="space-y-2 p-3">
              {!result || result.steps.length === 0 ? (
                <div className="text-xs text-cs-dim">No pipeline steps executed yet.</div>
              ) : null}
              {result?.steps.map((st) => (
                <div
                  key={st.index}
                  className="cs-anim-step rounded-md border border-borderline bg-surface p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-cs-text">
                      #{st.index + 1} {st.name}
                    </span>
                    <div className="flex items-center gap-2 font-mono text-[11px] tabular-nums">
                      <span
                        className={`rounded px-1.5 py-0.5 ${
                          st.status === 'ok'
                            ? 'bg-tealok/15 text-tealok'
                            : st.status === 'skipped'
                            ? 'bg-elevated text-cs-dim'
                            : 'bg-rose-500/15 text-rose-400'
                        }`}
                      >
                        {st.status}
                      </span>
                      <span className="text-cs-muted">{st.byte_length} B</span>
                      <span className="text-cs-muted">{st.elapsed_ms.toFixed(2)} ms</span>
                    </div>
                  </div>
                  {st.error ? (
                    <div className="mt-1 text-rose-400">{st.error}</div>
                  ) : (
                    <pre className="cipher-mono mt-1.5 max-h-24 overflow-auto rounded border border-borderline/60 bg-canvas p-2 font-mono text-[11px] text-cs-text whitespace-pre-wrap break-all">
                      {st.is_binary ? st.hex_preview : st.preview}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          ) : null}

          {activeTab === 'analysis' ? (
            <AnalysisDrawer
              data={analysis}
              loading={analysisLoading}
              lang={lang}
              onAddSuggested={onAddSuggested}
            />
          ) : null}

          {activeTab === 'magic' ? (
            <div className="space-y-2.5 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={onRunMagic}
                  disabled={magicLoading || !input.trim()}
                  className="flex items-center gap-1.5 rounded-md border border-borderstrong bg-elevated px-3 py-1.5 text-xs font-medium text-cs-text hover:border-signal disabled:opacity-50"
                >
                  <Radar
                    className={`h-3.5 w-3.5 text-amberlp ${magicLoading ? 'animate-spin' : ''}`}
                    aria-hidden="true"
                  />
                  <span>{magicLoading ? tr.searching : tr.runMagic}</span>
                </button>
                {magic ? (
                  <span className="tabular-nums font-mono text-[11px] text-cs-muted">
                    {magic.total_candidates} {tr.candidates} · {magic.elapsed_ms.toFixed(0)} ms
                    {magic.timed_out ? ' (time limit)' : ''}
                  </span>
                ) : null}
              </div>

              {!magic && !magicLoading ? <p className="text-xs text-cs-dim">{tr.magicEmpty}</p> : null}

              {magic?.results.map((cand, idx) => (
                <div
                  key={idx}
                  className="cs-anim-step rounded-md border border-borderline bg-surface p-2.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-cs-text">
                      {idx + 1}. {lang === 'ru' ? cand.description_ru : cand.description}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="tabular-nums rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[11px] text-cs-muted">
                        {Math.round(cand.confidence * 100)}% · {cand.language}
                      </span>
                      <button
                        type="button"
                        onClick={() => onApplyRecipe(cand.recipe)}
                        className="rounded bg-cobalt px-2.5 py-1 text-[11px] font-medium text-white hover:bg-blue-600"
                      >
                        {tr.loadRecipe}
                      </button>
                    </div>
                  </div>
                  <pre className="cipher-mono mt-1.5 max-h-24 overflow-auto rounded border border-borderline/60 bg-canvas p-2 font-mono text-[11px] text-cs-text whitespace-pre-wrap break-all">
                    {cand.output_preview}
                  </pre>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
