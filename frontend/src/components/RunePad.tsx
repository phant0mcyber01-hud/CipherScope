import { X } from 'lucide-react';
import { t } from '../i18n';
import type { Lang } from '../types';

const GEMATRIA_RUNES = [
  { r: 'ᚠ', l: 'F', p: 2 },
  { r: 'ᚢ', l: 'U', p: 3 },
  { r: 'ᚦ', l: 'TH', p: 5 },
  { r: 'ᚩ', l: 'O', p: 7 },
  { r: 'ᚱ', l: 'R', p: 11 },
  { r: 'ᚳ', l: 'C/K', p: 13 },
  { r: 'ᚷ', l: 'G', p: 17 },
  { r: 'ᚹ', l: 'W', p: 19 },
  { r: 'ᚻ', l: 'H', p: 23 },
  { r: 'ᚾ', l: 'N', p: 29 },
  { r: 'ᛁ', l: 'I', p: 31 },
  { r: 'ᛂ', l: 'J', p: 37 },
  { r: 'ᛇ', l: 'EO', p: 41 },
  { r: 'ᛈ', l: 'P', p: 43 },
  { r: 'ᛉ', l: 'X', p: 47 },
  { r: 'ᛋ', l: 'S/Z', p: 53 },
  { r: 'ᛏ', l: 'T', p: 59 },
  { r: 'ᛒ', l: 'B', p: 61 },
  { r: 'ᛖ', l: 'E', p: 67 },
  { r: 'ᛗ', l: 'M', p: 71 },
  { r: 'ᛚ', l: 'L', p: 73 },
  { r: 'ᛝ', l: 'ING', p: 79 },
  { r: 'ᛟ', l: 'OE', p: 83 },
  { r: 'ᛞ', l: 'D', p: 89 },
  { r: 'ᚪ', l: 'A', p: 97 },
  { r: 'ᚫ', l: 'AE', p: 101 },
  { r: 'ᚣ', l: 'Y', p: 103 },
  { r: 'ᛡ', l: 'IA', p: 107 },
  { r: 'ᛠ', l: 'EA', p: 109 },
] as const;

interface RunePadProps {
  lang: Lang;
  onInsert: (ch: string) => void;
  onClose: () => void;
}

export function RunePad({ lang, onInsert, onClose }: RunePadProps) {
  const tr = t(lang);

  return (
    <div className="border-b border-amberlp/30 bg-surface/95 px-3 py-2">
      <div className="mb-1.5 flex items-center justify-between">
        <span className="text-[11px] font-semibold text-amberlp">{tr.runePadTitle}</span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onInsert('•')}
            className="rounded border border-borderline bg-elevated px-2 py-0.5 font-mono text-[11px] text-cs-text hover:border-amberlp/60"
          >
            • word sep
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Rune Pad"
            className="rounded p-0.5 text-cs-muted hover:text-cs-text"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-10 gap-1 sm:grid-cols-15">
        {GEMATRIA_RUNES.map((item) => (
          <button
            key={item.r}
            type="button"
            onClick={() => onInsert(item.r)}
            title={`${item.r} = ${item.l} (prime ${item.p})`}
            className="flex flex-col items-center justify-center rounded border border-borderline bg-canvas px-1 py-1 hover:border-amberlp hover:bg-elevated"
          >
            <span className="font-mono text-sm leading-none text-cs-text">{item.r}</span>
            <span className="mt-0.5 font-mono text-[9px] leading-none text-cs-muted">
              {item.l}·{item.p}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
