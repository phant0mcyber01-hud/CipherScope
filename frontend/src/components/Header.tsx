import {
  Command,
  FolderSearch,
  History,
  Languages,
  Layers,
  Moon,
  RefreshCw,
  Sparkles,
  Sun,
} from 'lucide-react';
import { t } from '../i18n';
import type { Lang } from '../types';

export type ActiveView = 'workbench' | 'files' | 'history';

interface HeaderProps {
  view: ActiveView;
  setView: (v: ActiveView) => void;
  lang: Lang;
  toggleLang: () => void;
  theme: 'dark' | 'light';
  toggleTheme: () => void;
  autoBake: boolean;
  setAutoBake: (v: boolean) => void;
  onQuickMagic: () => void;
  isMagicRunning: boolean;
  pluginCount: number;
  onReloadPlugins: () => void;
  onOpenPalette: () => void;
  isDesktop: boolean;
}

function BrandEmblem() {
  return (
    <svg
      viewBox="0 0 32 32"
      className="h-8 w-8 shrink-0"
      fill="none"
      aria-hidden="true"
    >
      <rect
        x="1.5"
        y="1.5"
        width="29"
        height="29"
        rx="7"
        className="fill-elevated stroke-borderstrong"
        strokeWidth="1.5"
      />
      <circle cx="16" cy="16" r="9.2" stroke="#38BDF8" strokeWidth="1.4" strokeDasharray="3 2" />
      <path
        d="M16 9.5L22.5 16L16 22.5L9.5 16L16 9.5Z"
        fill="rgba(56,189,248,0.16)"
        stroke="#38BDF8"
        strokeWidth="1.5"
      />
      <circle cx="16" cy="16" r="2.2" fill="#D99B26" />
    </svg>
  );
}

export function Header({
  view,
  setView,
  lang,
  toggleLang,
  theme,
  toggleTheme,
  autoBake,
  setAutoBake,
  onQuickMagic,
  isMagicRunning,
  pluginCount,
  onReloadPlugins,
  onOpenPalette,
  isDesktop,
}: HeaderProps) {
  const tr = t(lang);

  const navBtn = (id: ActiveView, label: string, Icon: typeof Layers) => {
    const active = view === id;
    return (
      <button
        type="button"
        onClick={() => setView(id)}
        className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-semibold whitespace-nowrap ${
          active
            ? 'bg-cobalt text-white shadow-xs'
            : 'text-cs-muted hover:text-cs-text hover:bg-hoverbg'
        }`}
      >
        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
        <span>{label}</span>
      </button>
    );
  };

  return (
    <header className="sticky top-0 z-30 border-b border-borderline bg-surface/95 backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 lg:px-4">
        {/* Brand + Segmented Nav */}
        <div className="flex min-w-0 flex-wrap items-center gap-2 sm:gap-3">
          <div className="flex items-center gap-2.5">
            <BrandEmblem />
            <div className="leading-none">
              <div className="flex items-center gap-1.5">
                <span className="font-display text-base font-bold tracking-tight text-cs-text">
                  CipherScope
                </span>
                {isDesktop && (
                  <span className="rounded border border-signal/40 bg-signal/10 px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase tracking-wider text-signal">
                    Desktop
                  </span>
                )}
              </div>
              <div className="mt-0.5 hidden text-[11px] text-cs-dim sm:block">
                Cryptanalysis &amp; Forensic Workbench
              </div>
            </div>
          </div>

          <nav
            className="flex w-full items-center gap-1 overflow-x-auto rounded-lg border border-borderline bg-canvas/80 p-1 sm:ml-2 sm:w-auto"
            aria-label="Main navigation"
          >
            {navBtn('workbench', tr.navWorkbench, Layers)}
            {navBtn('files', tr.navFiles, FolderSearch)}
            {navBtn('history', tr.navHistory, History)}
          </nav>
        </div>

        {/* Right Instrument Controls */}
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={onOpenPalette}
            className="flex items-center gap-1.5 rounded-md border border-borderline bg-elevated px-2.5 py-1.5 text-xs text-cs-muted hover:border-borderstrong hover:text-cs-text"
          >
            <Command className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
            <span className="hidden md:inline">{tr.quickSearch}</span>
            <kbd className="rounded border border-borderline bg-canvas px-1 py-0.5 font-mono text-[10px] text-cs-dim">
              Ctrl+K
            </kbd>
          </button>

          <label className="hidden cursor-pointer items-center gap-1.5 rounded-md border border-borderline bg-elevated px-2.5 py-1.5 text-xs font-medium text-cs-text sm:flex">
            <input
              type="checkbox"
              checked={autoBake}
              onChange={(e) => setAutoBake(e.target.checked)}
              className="h-3.5 w-3.5 accent-blue-600"
            />
            <span>{tr.autoBake}</span>
          </label>

          <button
            type="button"
            onClick={onQuickMagic}
            disabled={isMagicRunning}
            className="flex items-center gap-1.5 rounded-md border border-amberlp/50 bg-amberlp/15 px-3 py-1.5 text-xs font-semibold text-amberlp hover:bg-amberlp/25 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{tr.magic}</span>
          </button>

          <button
            type="button"
            onClick={toggleTheme}
            title={tr.toggleTheme}
            aria-label={tr.toggleTheme}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-borderline bg-elevated text-cs-muted hover:border-borderstrong hover:text-cs-text"
          >
            {theme === 'dark' ? (
              <Sun className="h-3.5 w-3.5 text-amberlp" aria-hidden="true" />
            ) : (
              <Moon className="h-3.5 w-3.5 text-cobalt" aria-hidden="true" />
            )}
          </button>

          <button
            type="button"
            onClick={onReloadPlugins}
            title={`${tr.reloadPlugins} (${pluginCount})`}
            aria-label={tr.reloadPlugins}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-borderline bg-elevated text-cs-muted hover:border-borderstrong hover:text-cs-text"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={toggleLang}
            aria-label="Toggle language"
            className="flex items-center gap-1 rounded-md border border-borderline bg-elevated px-2.5 py-1.5 text-xs font-semibold text-cs-text hover:border-borderstrong"
          >
            <Languages className="h-3.5 w-3.5 text-cs-muted" aria-hidden="true" />
            <span>{lang.toUpperCase()}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
