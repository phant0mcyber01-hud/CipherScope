import { memo } from 'react';
import { Plus, Radar } from 'lucide-react';
import { t } from '../i18n';
import type { AnalyzeResult, Lang } from '../types';

interface AnalysisDrawerProps {
  data: AnalyzeResult | null;
  loading: boolean;
  lang: Lang;
  onAddSuggested: (opId: string, params: Record<string, string | number | boolean>) => void;
}

export const AnalysisDrawer = memo(function AnalysisDrawer({
  data,
  loading,
  lang,
  onAddSuggested,
}: AnalysisDrawerProps) {
  const tr = t(lang);

  if (loading) {
    return <div className="p-4 text-xs text-cs-muted">{tr.analyzing}</div>;
  }

  if (!data) {
    return <div className="p-4 text-xs text-cs-dim">{tr.noDetections}</div>;
  }

  const { detections, stats } = data;
  let maxPct = 1;
  for (const p of stats.freq_profile) {
    if (p.observed_pct > maxPct) maxPct = p.observed_pct;
    if (p.expected_pct > maxPct) maxPct = p.expected_pct;
  }

  return (
    <div className="space-y-4 p-3 text-xs">
      {/* Auto-detect cards */}
      <div>
        <h3 className="mb-2 flex items-center gap-1.5 font-display text-xs font-semibold text-cs-text">
          <Radar className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
          <span>{tr.detections}</span>
        </h3>
        {detections.length === 0 ? (
          <p className="text-cs-dim">{tr.noDetections}</p>
        ) : (
          <div className="space-y-2">
            {detections.map((d, idx) => (
              <div key={`${d.kind}-${idx}`} className="rounded-md border border-borderline bg-surface p-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-cs-text">{lang === 'ru' ? d.label_ru : d.label}</span>
                  <div className="flex items-center gap-2">
                    <span className="tabular-nums rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[11px] font-medium text-tealok">
                      {Math.round(d.confidence * 100)}%
                    </span>
                    {d.suggested_operation ? (
                      <button
                        type="button"
                        onClick={() =>
                          onAddSuggested(d.suggested_operation!.op_id, d.suggested_operation!.params)
                        }
                        className="flex items-center gap-1 rounded bg-cobalt px-2 py-0.5 text-[11px] font-medium text-white hover:bg-blue-600"
                      >
                        <Plus className="h-3 w-3" aria-hidden="true" />
                        <span>{tr.addSuggested}</span>
                      </button>
                    ) : null}
                  </div>
                </div>
                <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-elevated">
                  <div
                    className="h-full bg-signal transition-transform duration-200 origin-left"
                    style={{ transform: `scaleX(${d.confidence})` }}
                  />
                </div>
                <p className="mt-1.5 text-[11px] text-cs-muted">{lang === 'ru' ? d.reason_ru : d.reason}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Metrics grid */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="text-[11px] text-cs-muted">{tr.entropy} (b/B)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-cs-text">
            {stats.entropy_bytes.toFixed(3)}
          </div>
        </div>
        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="text-[11px] text-cs-muted">
            {tr.icLabel} ({stats.language})
          </div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-cs-text">
            {(stats.language === 'RU' ? stats.ic_ru : stats.ic_en).toFixed(4)}
          </div>
        </div>
        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="text-[11px] text-cs-muted">{tr.chiSq} (EN)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-cs-text">
            {stats.chi_sq_en !== null ? stats.chi_sq_en.toFixed(1) : '—'}
          </div>
        </div>
        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="text-[11px] text-cs-muted">{tr.chiSq} (RU)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-cs-text">
            {stats.chi_sq_ru !== null ? stats.chi_sq_ru.toFixed(1) : '—'}
          </div>
        </div>
      </div>

      {/* SVG Frequency Comparison Chart */}
      {stats.freq_profile.length > 0 ? (
        <div className="rounded-md border border-borderline bg-surface p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="font-display font-semibold text-cs-text">
              {tr.freqTitle} ({stats.language})
            </span>
            <span className="flex items-center gap-3 text-[11px] text-cs-muted">
              <span className="flex items-center gap-1">
                <span className="inline-block h-2 w-2 rounded-xs bg-signal" /> obs
              </span>
              <span className="flex items-center gap-1">
                <span className="inline-block h-2 w-2 rounded-xs bg-slate-500/50" /> ref
              </span>
            </span>
          </div>
          <div className="overflow-x-auto">
            <svg
              viewBox={`0 0 ${stats.freq_profile.length * 22} 112`}
              className="h-28 w-full min-w-[460px]"
              role="img"
              aria-label="Letter frequency chart"
            >
              {stats.freq_profile.map((pt, i) => {
                const x = i * 22;
                const expH = Math.round((pt.expected_pct / maxPct) * 80 * 10) / 10;
                const obsH = Math.round((pt.observed_pct / maxPct) * 80 * 10) / 10;
                return (
                  <g key={pt.char}>
                    <rect x={x + 2} y={88 - expH} width={8} height={expH} fill="#64748B" rx={1} opacity={0.4} />
                    <rect x={x + 11} y={88 - obsH} width={8} height={obsH} fill="var(--cs-signal)" rx={1} />
                    <text
                      x={x + 11}
                      y={104}
                      textAnchor="middle"
                      fontSize="9"
                      fill="currentColor"
                      className="text-cs-muted"
                      fontFamily="monospace"
                    >
                      {pt.char}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </div>
      ) : null}

      {/* Kasiski + Bigrams/Trigrams */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="mb-1.5 font-display font-semibold text-cs-text">{tr.kasiskiTitle}</div>
          {stats.kasiski.key_length_candidates.length === 0 ? (
            <div className="text-[11px] text-cs-dim">Insufficient length</div>
          ) : (
            <div className="space-y-1">
              {stats.kasiski.key_length_candidates.map((c) => (
                <div
                  key={c.length}
                  className="flex items-center justify-between font-mono text-[11px] tabular-nums"
                >
                  <span className="font-medium text-cs-text">L={c.length}</span>
                  <span className="text-cs-muted">IC {c.avg_ic.toFixed(3)}</span>
                  <span className="text-cs-dim">hits {c.kasiski_hits}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="mb-1.5 font-display font-semibold text-cs-text">{tr.bigrams}</div>
          <div className="flex flex-wrap gap-1">
            {stats.bigrams.slice(0, 12).map((b) => (
              <span
                key={b.gram}
                translate="no"
                className="rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-cs-text"
              >
                {b.gram} <span className="text-cs-dim">{b.count}</span>
              </span>
            ))}
          </div>
        </div>

        <div className="rounded-md border border-borderline bg-surface p-2.5">
          <div className="mb-1.5 font-display font-semibold text-cs-text">{tr.trigrams}</div>
          <div className="flex flex-wrap gap-1">
            {stats.trigrams.slice(0, 12).map((b) => (
              <span
                key={b.gram}
                translate="no"
                className="rounded border border-borderline bg-elevated px-1.5 py-0.5 font-mono text-[11px] tabular-nums text-cs-text"
              >
                {b.gram} <span className="text-cs-dim">{b.count}</span>
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
});
