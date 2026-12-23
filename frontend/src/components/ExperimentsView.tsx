import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, Bookmark, Edit3, Search, Trash2 } from 'lucide-react';
import { api } from '../api';
import { t } from '../i18n';
import type { ExperimentRecord, Lang, SavedRecipeRecord } from '../types';

interface ExperimentsViewProps {
  lang: Lang;
  onLoadExperiment: (exp: ExperimentRecord) => void;
  onLoadRecipe: (rec: SavedRecipeRecord) => void;
}

export function ExperimentsView({ lang, onLoadExperiment, onLoadRecipe }: ExperimentsViewProps) {
  const tr = t(lang);
  const [experiments, setExperiments] = useState<ExperimentRecord[]>([]);
  const [recipes, setRecipes] = useState<SavedRecipeRecord[]>([]);
  const [search, setSearch] = useState('');
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editNotes, setEditNotes] = useState('');

  const dateFmt = useMemo(
    () =>
      new Intl.DateTimeFormat(lang === 'ru' ? 'ru-RU' : 'en-US', {
        dateStyle: 'medium',
        timeStyle: 'short',
      }),
    [lang]
  );

  const formatTimestamp = (iso: string) => {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? iso : dateFmt.format(d);
  };

  const loadAll = async (q = search) => {
    const [expRes, recRes] = await Promise.all([api.listExperiments(q), api.listRecipes()]);
    setExperiments(expRes.experiments);
    setRecipes(recRes.recipes);
  };

  useEffect(() => {
    loadAll('');
  }, []);

  const handleSearch = (val: string) => {
    setSearch(val);
    loadAll(val);
  };

  const handleDeleteExp = async (id: number) => {
    await api.deleteExperiment(id);
    setExperiments((prev) => prev.filter((e) => e.id !== id));
  };

  const handleSaveNotes = async (id: number) => {
    const updated = await api.updateExperiment(id, { notes: editNotes });
    setExperiments((prev) => prev.map((e) => (e.id === id ? updated : e)));
    setEditingId(null);
  };

  const handleDeleteRecipe = async (id: number) => {
    await api.deleteRecipe(id);
    setRecipes((prev) => prev.filter((r) => r.id !== id));
  };

  return (
    <div className="mx-auto grid max-w-7xl grid-cols-1 gap-4 p-4 lg:grid-cols-3">
      {/* Experiments log */}
      <section className="space-y-3 lg:col-span-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-sm font-semibold text-cs-text">{tr.historyTitle}</h2>
          <div className="relative w-full sm:w-64">
            <Search
              className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-cs-dim"
              aria-hidden="true"
            />
            <input
              type="search"
              name="history_search"
              autoComplete="off"
              aria-label={tr.searchHistory}
              value={search}
              onChange={(e) => handleSearch(e.target.value)}
              placeholder={tr.searchHistory}
              className="w-full py-1.5 pl-8 pr-3 text-xs"
            />
          </div>
        </div>

        {experiments.length === 0 ? (
          <div className="rounded-lg border border-dashed border-borderline bg-surface/60 px-4 py-10 text-center text-xs text-cs-dim">
            {tr.noExperiments}
          </div>
        ) : (
          <div className="space-y-2.5">
            {experiments.map((exp) => (
              <div
                key={exp.id}
                className="cs-anim-step rounded-md border border-borderline bg-surface p-3 text-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="font-medium text-cs-text">{exp.title}</div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-cs-muted">
                      <span className="font-mono tabular-nums">{formatTimestamp(exp.created_at)}</span>
                      <span className="tabular-nums">{exp.recipe.length} steps</span>
                      {exp.tags ? (
                        <span className="rounded border border-borderline bg-elevated px-1.5 py-0.5 text-cs-text">
                          {exp.tags}
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => onLoadExperiment(exp)}
                      className="flex items-center gap-1 rounded bg-cobalt px-2.5 py-1 text-[11px] font-medium text-white hover:bg-blue-600"
                    >
                      <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{tr.loadInWorkbench}</span>
                    </button>
                    <button
                      type="button"
                      aria-label="Edit notes"
                      onClick={() => {
                        setEditingId(exp.id);
                        setEditNotes(exp.notes);
                      }}
                      className="rounded border border-borderline bg-elevated p-1.5 text-cs-muted hover:text-cs-text"
                    >
                      <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label={tr.delete}
                      onClick={() => handleDeleteExp(exp.id)}
                      className="rounded border border-borderline bg-elevated p-1.5 text-cs-muted hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>

                {exp.output_preview ? (
                  <pre className="cipher-mono mt-2 max-h-20 overflow-auto rounded border border-borderline/60 bg-canvas p-2 font-mono text-[11px] text-cs-text whitespace-pre-wrap break-all">
                    {exp.output_preview}
                  </pre>
                ) : null}

                {editingId === exp.id ? (
                  <div className="mt-2 space-y-2">
                    <textarea
                      rows={2}
                      name="experiment_notes"
                      aria-label={tr.notes}
                      value={editNotes}
                      onChange={(e) => setEditNotes(e.target.value)}
                      className="w-full text-xs"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleSaveNotes(exp.id)}
                        className="rounded bg-cobalt px-2.5 py-1 text-xs font-medium text-white"
                      >
                        {tr.save}
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="rounded border border-borderline bg-elevated px-2.5 py-1 text-xs text-cs-text"
                      >
                        {tr.cancel}
                      </button>
                    </div>
                  </div>
                ) : exp.notes ? (
                  <p className="mt-2 text-[11px] text-cs-muted">{exp.notes}</p>
                ) : null}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Saved Recipes */}
      <section className="space-y-3">
        <h2 className="flex items-center gap-1.5 font-display text-sm font-semibold text-cs-text">
          <Bookmark className="h-4 w-4 text-cs-muted" aria-hidden="true" />
          <span>{tr.savedRecipesTitle}</span>
        </h2>

        {recipes.length === 0 ? (
          <div className="rounded-lg border border-dashed border-borderline bg-surface/60 px-4 py-10 text-center text-xs text-cs-dim">
            {tr.noRecipes}
          </div>
        ) : (
          <div className="space-y-2">
            {recipes.map((rec) => (
              <div
                key={rec.id}
                className="cs-anim-step rounded-md border border-borderline bg-surface p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="font-medium text-cs-text">{rec.name}</div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onLoadRecipe(rec)}
                      className="rounded bg-cobalt px-2 py-1 text-[11px] font-medium text-white hover:bg-blue-600"
                    >
                      {tr.loadRecipe}
                    </button>
                    <button
                      type="button"
                      aria-label={tr.delete}
                      onClick={() => handleDeleteRecipe(rec.id)}
                      className="rounded border border-borderline bg-elevated p-1 text-cs-muted hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
                {rec.description ? <p className="mt-1 text-[11px] text-cs-muted">{rec.description}</p> : null}
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {rec.recipe.map((s, idx) => (
                    <span
                      key={idx}
                      translate="no"
                      className="rounded border border-borderline bg-canvas px-1.5 py-0.5 font-mono text-[10px] text-cs-muted"
                    >
                      {s.op_id}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
