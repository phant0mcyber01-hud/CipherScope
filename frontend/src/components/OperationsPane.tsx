import { memo, useDeferredValue, useEffect, useMemo, useState } from 'react';
import { ChevronRight, Plus, Search, Star, X } from 'lucide-react';
import { CATEGORY_META, CATEGORY_ORDER, t } from '../i18n';
import type { Lang, OperationCategory, OperationSpec } from '../types';

interface OperationsPaneProps {
  operations: OperationSpec[];
  lang: Lang;
  onAdd: (op: OperationSpec) => void;
}

const FAV_KEY = 'cipherscope_favorites_v1';

export const OperationsPane = memo(function OperationsPane({
  operations,
  lang,
  onAdd,
}: OperationsPaneProps) {
  const tr = t(lang);
  const [query, setQuery] = useState('');
  const deferredQuery = useDeferredValue(query);
  const [catFilter, setCatFilter] = useState<'all' | 'fav' | OperationCategory>('all');
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [favorites, setFavorites] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem(FAV_KEY);
      return raw
        ? (JSON.parse(raw) as string[])
        : ['base64_decode', 'caesar', 'vigenere', 'xor', 'lp_runes_to_latin'];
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

  const favSet = useMemo(() => new Set(favorites), [favorites]);

  const toggleFav = (id: string) => {
    setFavorites((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const filtered = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase();
    return operations.filter((op) => {
      if (catFilter === 'fav' && !favSet.has(op.id)) return false;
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
  }, [operations, deferredQuery, catFilter, favSet]);

  const grouped = useMemo(() => {
    const map = new Map<OperationCategory, OperationSpec[]>();
    for (const cat of CATEGORY_ORDER) map.set(cat, []);
    for (const op of filtered) {
      const list = map.get(op.category);
      if (list) list.push(op);
    }
    return CATEGORY_ORDER.map((cat) => ({ cat, items: map.get(cat) ?? [] })).filter(
      (g) => g.items.length > 0
    );
  }, [filtered]);

  const toggleGroup = (cat: string) => {
    setCollapsed((prev) => ({ ...prev, [cat]: !prev[cat] }));
  };

  return (
    <section
      aria-label={tr.operations}
      className="flex min-h-0 flex-col overflow-hidden border-b border-borderline bg-surface lg:h-full lg:border-b-0 lg:border-r"
    >
      <div className="space-y-2 border-b border-borderline px-3 py-2.5">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-xs font-semibold tracking-tight text-cs-text">{tr.operations}</h2>
          <span className="tabular-nums font-mono text-[11px] text-cs-dim">
            {filtered.length}/{operations.length}
          </span>
        </div>

        <div className="relative">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-cs-dim"
            aria-hidden="true"
          />
          <input
            type="search"
            name="operations_filter"
            autoComplete="off"
            spellCheck={false}
            aria-label={tr.searchOps}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={tr.searchOps}
            className="w-full py-1.5 pl-8 pr-8 text-xs placeholder:text-cs-dim"
          />
          {query ? (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => setQuery('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-cs-dim hover:text-cs-text"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          ) : null}
        </div>

        {/* Category Filter Bar */}
        <div className="flex items-center gap-1 overflow-x-auto pb-0.5">
          <button
            type="button"
            onClick={() => setCatFilter('all')}
            className={`rounded px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
              catFilter === 'all'
                ? 'bg-elevated text-cs-text ring-1 ring-borderstrong'
                : 'text-cs-muted hover:bg-elevated/60 hover:text-cs-text'
            }`}
          >
            {tr.allFilter}
          </button>
          <button
            type="button"
            onClick={() => setCatFilter(catFilter === 'fav' ? 'all' : 'fav')}
            aria-label={tr.favFilter}
            className={`flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
              catFilter === 'fav'
                ? 'bg-elevated text-amberlp ring-1 ring-amberlp/50'
                : 'text-cs-muted hover:bg-elevated/60 hover:text-cs-text'
            }`}
          >
            <Star className="h-2.5 w-2.5 fill-current" aria-hidden="true" />
            <span className="tabular-nums">{favorites.length}</span>
          </button>
          {(
            [
              'encoder',
              'cipher_classic',
              'cipher_advanced',
              'cipher_modern',
              'liber_primus',
              'plugin',
            ] as OperationCategory[]
          ).map((cat) => {
            const meta = CATEGORY_META[cat];
            const active = catFilter === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCatFilter(active ? 'all' : cat)}
                className={`rounded px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${
                  active
                    ? 'bg-elevated text-cs-text ring-1 ring-borderstrong'
                    : 'text-cs-muted hover:bg-elevated/60 hover:text-cs-text'
                }`}
              >
                {lang === 'ru' ? meta.shortRu : meta.shortEn}
              </button>
            );
          })}
        </div>
      </div>

      <div className="max-h-72 overflow-y-auto px-2 py-2 lg:max-h-none lg:flex-1">
        {grouped.map(({ cat, items }) => {
          const meta = CATEGORY_META[cat];
          const isOpen = deferredQuery.trim().length > 0 || catFilter !== 'all' || !collapsed[cat];
          return (
            <div key={cat} className="mb-1.5">
              <button
                type="button"
                aria-expanded={isOpen}
                onClick={() => toggleGroup(cat)}
                className="flex w-full items-center justify-between rounded px-2 py-1.5 text-left text-xs font-medium text-cs-muted hover:bg-elevated/70 hover:text-cs-text"
              >
                <span className="flex items-center gap-1.5">
                  <ChevronRight
                    className={`h-3.5 w-3.5 text-cs-dim transition-transform duration-150 ${
                      isOpen ? 'rotate-90' : ''
                    }`}
                    aria-hidden="true"
                  />
                  <span>{lang === 'ru' ? meta.ru : meta.en}</span>
                </span>
                <span className="tabular-nums font-mono text-[10px] text-cs-dim">{items.length}</span>
              </button>

              {isOpen ? (
                <div className="mt-0.5 space-y-1 pl-1">
                  {items.map((op) => {
                    const isFav = favSet.has(op.id);
                    return (
                      <div
                        key={op.id}
                        className={`cs-virtual-item group flex items-stretch rounded border border-borderline/70 border-l-2 bg-canvas/50 hover:border-borderstrong hover:bg-elevated ${meta.accent}`}
                      >
                        <button
                          type="button"
                          onClick={() => onAdd(op)}
                          title={lang === 'ru' ? op.description_ru : op.description}
                          className="flex min-w-0 flex-1 items-center justify-between gap-2 px-2.5 py-1.5 text-left text-xs"
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-1.5">
                              <span className="truncate font-medium text-cs-text">
                                {lang === 'ru' ? op.name_ru : op.name}
                              </span>
                              {op.source === 'plugin' ? (
                                <span
                                  translate="no"
                                  className="rounded border border-borderstrong px-1 font-mono text-[9px] text-cs-muted"
                                >
                                  plugin
                                </span>
                              ) : null}
                            </div>
                            <div className="truncate text-[11px] text-cs-dim">
                              {lang === 'ru' ? op.description_ru : op.description}
                            </div>
                          </div>
                          <Plus
                            className="h-3.5 w-3.5 shrink-0 text-cs-dim group-hover:text-signal"
                            aria-hidden="true"
                          />
                        </button>

                        <button
                          type="button"
                          onClick={() => toggleFav(op.id)}
                          aria-label={isFav ? `Unstar ${op.name}` : `Star ${op.name}`}
                          className={`flex w-7 shrink-0 items-center justify-center border-l border-borderline/50 ${
                            isFav
                              ? 'text-amberlp'
                              : 'text-cs-dim opacity-0 group-hover:opacity-100 focus-visible:opacity-100 hover:text-amberlp'
                          }`}
                        >
                          <Star className={`h-3 w-3 ${isFav ? 'fill-current' : ''}`} aria-hidden="true" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              ) : null}
            </div>
          );
        })}

        {grouped.length === 0 ? (
          <div className="px-3 py-8 text-center text-xs text-cs-dim">No matching operations.</div>
        ) : null}
      </div>
    </section>
  );
});
