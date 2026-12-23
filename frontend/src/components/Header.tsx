import {
  Command,
  FolderSearch,
  History,
  Languages,
  Layers,
  Moon,
  Radar,
  RefreshCw,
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
    <svg viewBox="0 0 28 28" className="h-7 w-7 shrink-0" fill="none" aria-hidden="true">
      <rect
        x="1"
        y="1"
        width="26"
        height="26"
        rx="6"
        className="fill-elevated stroke-borderstrong"
        strokeWidth="1.25"
      />
      <circle cx="14" cy="14" r="8" className="stroke-cs-muted" strokeWidth="1.1" strokeOpacity="0.55" />
      <path
        d="M14 8.2L19.8 14L14 19.8L8.2 14L14 8.2Z"
        className="stroke-signal"
        strokeWidth="1.4"
      />
      <circle cx="14" cy="14" r="1.75" className="fill-signal" />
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
        aria-current={active ? 'page' : undefined}
        className={`relative flex items-center gap-1.5 rounded-[5px] px-2.5 py-1 text-xs font-medium whitespace-nowrap ${
          active
            ? 'bg-elevated text-cs-text shadow-2xs ring-1 ring-borderstrong/70'
            : 'text-cs-muted hover:text-cs-text hover:bg-hoverbg/60'
        }`}
      >
        <Icon className={`h-3.5 w-3.5 ${active ? 'text-signal' : 'text-cs-dim'}`} aria-hidden="true" />
        <span>{label}</span>
      </button>
    );
  };

  return (
    <header className="sticky top-0 z-30 border-b border-borderline bg-surface/95 backdrop-blur-xs">
      <a
        href="#cs-main-workbench"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-2 focus:z-50 focus:rounded focus:bg-cobalt focus:px-3 focus:py-1 focus:text-xs focus:text-white"
      >
        {tr.skipToMain}
      </a>

      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 lg:px-4">
        {/* Brand + Segmented Navigation */}
        <div className="flex min-w-0 flex-wrap items-center gap-2 sm:gap-3">
          <div className="flex items-center gap-2">
            <BrandEmblem />
            <div className="leading-none">
              <div className="flex items-center gap-1.5">
                <h1
                  translate="no"
                  className="font-display text-[15px] font-semibold tracking-tight text-cs-text"
                >
                  CipherScope
                </h1>
                {isDesktop ? (
                  <span
                    translate="no"
                    className="rounded border border-borderstrong bg-elevated px-1.5 py-0.5 font-mono text-[10px] font-medium text-cs-muted"
                  >
                    Desktop
                  </span>
                ) : null}
              </div>
            </div>
          </div>

          <nav
            className="flex w-full items-center gap-0.5 overflow-x-auto rounded-md border border-borderline bg-canvas p-0.5 sm:ml-1 sm:w-auto"
            aria-label="Primary"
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
            <Command className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
            <span className="hidden md:inline">{tr.quickSearch}</span>
            <kbd
              translate="no"
              className="rounded border border-borderline bg-canvas px-1 py-0.5 font-mono text-[10px] text-cs-dim"
            >
              Ctrl+K
            </kbd>
          </button>

          <label className="hidden cursor-pointer items-center gap-1.5 rounded-md border border-borderline bg-elevated px-2.5 py-1.5 text-xs font-medium text-cs-text hover:border-borderstrong sm:flex">
            <input
              type="checkbox"
              name="auto_bake"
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
            className="flex items-center gap-1.5 rounded-md border border-borderstrong bg-elevated px-2.5 py-1.5 text-xs font-medium text-cs-text hover:border-signal hover:bg-hoverbg disabled:opacity-50"
          >
            <Radar
              className={`h-3.5 w-3.5 text-amberlp ${isMagicRunning ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            <span>{isMagicRunning ? tr.searching : tr.magic}</span>
          </button>

          <button
            type="button"
            onClick={toggleTheme}
            title={tr.toggleTheme}
            aria-label={tr.toggleTheme}
            className="flex h-8 w-8 items-center justify-center rounded-md border border-borderline bg-elevated text-cs-muted hover:border-borderstrong hover:text-cs-text"
          >
            {theme === 'dark' ? (
              <Sun className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Moon className="h-3.5 w-3.5" aria-hidden="true" />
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
            className="flex items-center gap-1 rounded-md border border-borderline bg-elevated px-2.5 py-1.5 text-xs font-medium text-cs-text hover:border-borderstrong"
          >
            <Languages className="h-3.5 w-3.5 text-cs-dim" aria-hidden="true" />
            <span translate="no">{lang.toUpperCase()}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
