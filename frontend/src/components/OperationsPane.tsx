import { useEffect, useMemo, useState } from 'react';
import { ChevronDown, ChevronRight, Plus, Search, Star, X } from 'lucide-react';
import { CATEGORY_META, CATEGORY_ORDER, t } from '../i18n';
import type { Lang, OperationCategory, OperationSpec } from '../types';

interface OperationsPaneProps {
  operations: OperationSpec[];
  lang: Lang;
  onAdd: (op: OperationSpec) => void;
}

const FAV_KEY = 'cipherscope_favorites_v1';

export function OperationsPane({ operations, lang, onAdd }: OperationsPaneProps) {
  const tr = t(lang);
  const [query, setQuery] = useState('');
  const [catFilter, setCatFilter] = useState<'all' | 'fav' | OperationCategory>('all');
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [favorites, setFavorites] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem(FAV_KEY);
      return raw ? (JSON.parse(raw) as string[]) : ['base64_decode', 'caesar', 'vigenere', 'xor', 'lp_runes_to_latin'];
    } catch {
      return [];
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(FAV_KEY, JSON.stringify(favorites));
    } catch {
      // ignore storage errors
    }
  }, [favorites]);

  const toggleFav = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setFavorites((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return operations.filter((op) => {
      if (catFilter === 'fav' && !favorites.includes(op.id)) return false;
      if (catFilter !== 'all' && catFilter !== 'fav' && op.category !== catFilter) return false;
      if (!q) return true;
      return (
        op.name.toLowerCase().includes(q) ||
        op.name_ru.toLowerCase().includes(q) ||
        op.id.toLowerCase().includes(q) ||
        op.description.toLowerCase().includes(q) ||
        op.tags.some((tag) => tag.toLowerCase().includes(q))
      );
    });
  }, [operations, query, catFilter, favorites]);

  const grouped = useMemo(() => {
    const map = new Map<OperationCategory, OperationSpec[]>();
    for (const cat of CATEGORY_ORDER) map.set(cat, []);
    for (const op of filtered) {
      const list = map.get(op.category) ?? [];
      list.push(op);
      map.set(op.category, list);
    }
    return CATEGORY_ORDER.map((cat) => ({ cat, items: map.get(cat) ?? [] })).filter((g) => g.items.length > 0);
  }, [filtered]);

  const toggleGroup = (cat: string) => {
    setCollapsed((prev) => ({ ...prev, [cat]: !prev[cat] }));
  };

  return (
    <section className="flex min-h-0 flex-col overflow-hidden border-b border-borderline bg-surface lg:h-full lg:border-b-0 lg:border-r">
      <div className="border-b border-borderline px-3 py-2.5 space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-xs font-semibold tracking-wide text-cs-text">{tr.operations}</h2>
          <span className="tabular-nums rounded-full border border-borderline bg-elevated px-2 py-0.5 font-mono text-[10px] text-cs-muted">
            {filtered.length} / {operations.length}
          </span>
        </div>

        <div className="relative">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cs-dim"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={tr.searchOps}
            className="w-full pl-9 pr-8 py-1.5 text-xs placeholder:text-cs-dim"
          />
          {query && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => setQuery('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-cs-dim hover:text-cs-text"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Category Quick Pills */}
        <div className="flex items-center gap-1 overflow-x-auto pb-0.5">
          <button
            type="button"
            onClick={() => setCatFilter('all')}
            className={`rounded-md px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
              catFilter === 'all'
                ? 'bg-cobalt text-white'
                : 'bg-elevated text-cs-muted hover:text-cs-text'
            }`}
          >
            {tr.allFilter}
          </button>
          <button
            type="button"
            onClick={() => setCatFilter('fav')}
            className={`flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
              catFilter === 'fav'
                ? 'bg-amberlp/20 text-amberlp border border-amberlp/40'
                : 'bg-elevated text-cs-muted hover:text-cs-text'
            }`}
          >
            <Star className="h-2.5 w-2.5 fill-current" aria-hidden="true" />
            <span>{favorites.length}</span>
          </button>
          {(['encoder', 'cipher_classic', 'cipher_advanced', 'cipher_modern', 'liber_primus', 'plugin'] as OperationCategory[]).map(
            (cat) => {
              const meta = CATEGORY_META[cat];
              const active = catFilter === cat;
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCatFilter(active ? 'all' : cat)}
                  className={`rounded-md px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
                    active
                      ? 'bg-cobalt text-white'
                      : 'bg-elevated text-cs-muted hover:text-cs-text'
                  }`}
                >
                  {lang === 'ru' ? meta.shortRu : meta.shortEn}
                </button>
              );
            }
          )}
        </div>
      </div>

      <div className="max-h-72 overflow-y-auto px-2 py-2 lg:max-h-none lg:flex-1">
        {grouped.map(({ cat, items }) => {
          const meta = CATEGORY_META[cat];
          const isOpen = query.trim().length > 0 || catFilter !== 'all' || !collapsed[cat];
          return (
            <div key={cat} className="mb-2">
              <button
                type="button"
                onClick={() => toggleGroup(cat)}
                className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs font-semibold text-cs-text hover:bg-elevated/80"
              >
                <span className="flex items-center gap-2">
                  {isOpen ? (
                    <ChevronDown className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
                  ) : (
                    <ChevronRight className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
                  )}
                  <span className={`h-2 w-2 rounded-full ${meta.dot}`} />
                  <span>{lang === 'ru' ? meta.ru : meta.en}</span>
                </span>
                <span className="tabular-nums font-mono text-[10px] text-cs-dim">{items.length}</span>
              </button>

              {isOpen && (
                <div className="mt-1 space-y-1 pl-1">
                  {items.map((op) => {
                    const isFav = favorites.includes(op.id);
                    return (
                      <div
                        key={op.id}
                        onClick={() => onAdd(op)}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onAdd(op);
                          }
                        }}
                        title={lang === 'ru' ? op.description_ru : op.description}
                        className={`group flex cursor-pointer items-center justify-between gap-2 rounded-md border border-borderline/60 border-l-2 bg-canvas/55 px-2.5 py-1.5 text-xs hover:border-borderstrong hover:bg-elevated ${meta.accent}`}
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1.5">
                            <span className="truncate font-medium text-cs-text">
                              {lang === 'ru' ? op.name_ru : op.name}
                            </span>
                            {op.source === 'plugin' && (
                              <span className="rounded bg-violet-500/15 px-1 py-0.2 text-[9px] font-semibold text-violet-400">
                                PLG
                              </span>
                            )}
                          </div>
                          <div className="truncate text-[11px] text-cs-muted">
                            {lang === 'ru' ? op.description_ru : op.description}
                          </div>
                        </div>

                        <div className="flex shrink-0 items-center gap-1">
                          <button
                            type="button"
                            onClick={(e) => toggleFav(op.id, e)}
                            aria-label={`Star ${op.name}`}
                            className={`rounded p-1 ${
                              isFav
                                ? 'text-amberlp'
                                : 'text-cs-dim opacity-0 group-hover:opacity-100 hover:text-amberlp'
                            }`}
                          >
                            <Star className={`h-3 w-3 ${isFav ? 'fill-current' : ''}`} aria-hidden="true" />
                          </button>
                          <span className="flex h-6 w-6 items-center justify-center rounded border border-borderline bg-elevated text-cs-muted group-hover:border-signal/60 group-hover:bg-cobalt group-hover:text-white">
                            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}

        {grouped.length === 0 && (
          <div className="px-3 py-8 text-center text-xs text-cs-dim">
            No matching operations.
          </div>
        )}
      </div>
    </section>
  );
}
