import { useEffect, useMemo, useRef, useState } from 'react';
import { CornerDownLeft, FileCode2, Radar, Search, Trash2, X } from 'lucide-react';
import { CATEGORY_META, t } from '../i18n';
import { SAMPLE_PRESETS, type SamplePreset } from '../samples';
import type { Lang, OperationSpec } from '../types';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  operations: OperationSpec[];
  lang: Lang;
  onAddOp: (op: OperationSpec) => void;
  onLoadSample: (sample: SamplePreset) => void;
  onRunMagic: () => void;
  onClearRecipe: () => void;
}

type PaletteItem =
  | { kind: 'action'; id: string; icon: 'magic' | 'clear'; title: string; subtitle: string; run: () => void }
  | { kind: 'sample'; id: string; title: string; subtitle: string; sample: SamplePreset }
  | { kind: 'op'; id: string; op: OperationSpec };

export function CommandPalette({
  open,
  onClose,
  operations,
  lang,
  onAddOp,
  onLoadSample,
  onRunMagic,
  onClearRecipe,
}: CommandPaletteProps) {
  const tr = t(lang);
  const [query, setQuery] = useState('');
  const [activeIdx, setActiveIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setActiveIdx(0);
      const timer = window.setTimeout(() => inputRef.current?.focus(), 15);
      return () => window.clearTimeout(timer);
    }
  }, [open]);

  const items = useMemo<PaletteItem[]>(() => {
    const q = query.trim().toLowerCase();
    const actions: PaletteItem[] = [
      {
        kind: 'action',
        id: 'act-magic',
        icon: 'magic',
        title: lang === 'ru' ? 'Запустить автоподбор гипотез' : 'Run Hypothesis Auto-Crack',
        subtitle:
          lang === 'ru'
            ? 'Многослойные кодировки, сдвиги, XOR, Виженер и руны'
            : 'Probe encodings, shifts, XOR, Vigenère, and runes',
        run: onRunMagic,
      },
      {
        kind: 'action',
        id: 'act-clear',
        icon: 'clear',
        title: lang === 'ru' ? 'Очистить активный конвейер' : 'Clear active pipeline',
        subtitle: lang === 'ru' ? 'Сбросить все шаги с возможностью отмены' : 'Remove all steps (with Undo)',
        run: onClearRecipe,
      },
    ];

    const samples: PaletteItem[] = SAMPLE_PRESETS.map((s) => ({
      kind: 'sample',
      id: `sample-${s.id}`,
      title: `${lang === 'ru' ? 'Пример' : 'Sample'}: ${lang === 'ru' ? s.label_ru : s.label}`,
      subtitle: s.input.slice(0, 68),
      sample: s,
    }));

    const ops: PaletteItem[] = operations.map((op) => ({
      kind: 'op',
      id: `op-${op.id}`,
      op,
    }));

    const all = [...actions, ...ops, ...samples];
    if (!q) return all.slice(0, 24);
    return all
      .filter((item) => {
        if (item.kind === 'op') {
          const o = item.op;
          return (
            o.name.toLowerCase().includes(q) ||
            o.name_ru.toLowerCase().includes(q) ||
            o.id.toLowerCase().includes(q) ||
            o.tags.some((tg) => tg.toLowerCase().includes(q))
          );
        }
        return item.title.toLowerCase().includes(q) || item.subtitle.toLowerCase().includes(q);
      })
      .slice(0, 30);
  }, [query, operations, lang, onRunMagic, onClearRecipe]);

  useEffect(() => {
    setActiveIdx(0);
  }, [query]);

  if (!open) return null;

  const executeItem = (item: PaletteItem | undefined) => {
    if (!item) return;
    if (item.kind === 'op') onAddOp(item.op);
    else if (item.kind === 'sample') onLoadSample(item.sample);
    else item.run();
    onClose();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={tr.quickSearch}
      className="cs-anim-backdrop fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-4 pt-16 overscroll-contain"
      onClick={onClose}
    >
      <div
        className="cs-anim-modal w-full max-w-xl overflow-hidden rounded-lg border border-borderstrong bg-surface shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            e.preventDefault();
            onClose();
          } else if (e.key === 'ArrowDown') {
            e.preventDefault();
            setActiveIdx((i) => (items.length ? (i + 1) % items.length : 0));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setActiveIdx((i) => (items.length ? (i - 1 + items.length) % items.length : 0));
          } else if (e.key === 'Enter') {
            e.preventDefault();
            executeItem(items[activeIdx]);
          }
        }}
      >
        <div className="relative border-b border-borderline px-3 py-2">
          <Search
            className="pointer-events-none absolute left-5 top-1/2 h-4 w-4 -translate-y-1/2 text-cs-dim"
            aria-hidden="true"
          />
          <input
            ref={inputRef}
            type="search"
            name="palette_query"
            autoComplete="off"
            spellCheck={false}
            aria-label={tr.palettePlaceholder}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={tr.palettePlaceholder}
            className="w-full border-0 bg-transparent pl-9 pr-8 py-1.5 text-sm text-cs-text focus-visible:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close palette"
            className="absolute right-4 top-1/2 -translate-y-1/2 rounded p-1 text-cs-dim hover:text-cs-text"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto overscroll-contain p-1.5">
          {items.map((item, idx) => {
            const active = idx === activeIdx;
            if (item.kind === 'op') {
              const meta = CATEGORY_META[item.op.category];
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setActiveIdx(idx)}
                  onClick={() => executeItem(item)}
                  className={`flex w-full items-center justify-between gap-3 rounded-md px-3 py-2 text-left text-xs ${
                    active ? 'bg-elevated text-cs-text' : 'text-cs-muted hover:bg-elevated/60'
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${meta.dot}`} />
                      <span className="truncate font-medium text-cs-text">
                        {lang === 'ru' ? item.op.name_ru : item.op.name}
                      </span>
                      <span translate="no" className="font-mono text-[10px] text-cs-dim">
                        {item.op.id}
                      </span>
                    </div>
                    <div className="mt-0.5 truncate pl-3.5 text-[11px] text-cs-muted">
                      {lang === 'ru' ? item.op.description_ru : item.op.description}
                    </div>
                  </div>
                  <CornerDownLeft className="h-3.5 w-3.5 shrink-0 text-cs-dim" aria-hidden="true" />
                </button>
              );
            }

            return (
              <button
                key={item.id}
                type="button"
                onMouseEnter={() => setActiveIdx(idx)}
                onClick={() => executeItem(item)}
                className={`flex w-full items-center justify-between gap-3 rounded-md px-3 py-2 text-left text-xs ${
                  active ? 'bg-elevated text-cs-text' : 'text-cs-muted hover:bg-elevated/60'
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 font-medium text-cs-text">
                    {item.kind === 'action' && item.icon === 'magic' ? (
                      <Radar className="h-3.5 w-3.5 text-amberlp" aria-hidden="true" />
                    ) : item.kind === 'action' ? (
                      <Trash2 className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
                    ) : (
                      <FileCode2 className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
                    )}
                    <span className="truncate">{item.title}</span>
                  </div>
                  <div className="mt-0.5 truncate pl-5 font-mono text-[11px] text-cs-muted">{item.subtitle}</div>
                </div>
                <CornerDownLeft className="h-3.5 w-3.5 shrink-0 text-cs-dim" aria-hidden="true" />
              </button>
            );
          })}
        </div>

        <div className="flex items-center justify-between border-t border-borderline bg-canvas/60 px-3 py-1.5 text-[11px] text-cs-dim">
          <span>{tr.paletteHint}</span>
          <span translate="no" className="font-mono">
            Ctrl+K
          </span>
        </div>
      </div>
    </div>
  );
}
