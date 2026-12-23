import { Cpu, Monitor, Terminal } from 'lucide-react';
import { t } from '../i18n';
import type { Lang } from '../types';

interface StatusBarProps {
  lang: Lang;
  opsCount: number;
  pluginCount: number;
  elapsedMs: number | null;
  isDesktop: boolean;
}

export function StatusBar({ lang, opsCount, pluginCount, elapsedMs, isDesktop }: StatusBarProps) {
  const tr = t(lang);

  return (
    <footer className="hidden items-center justify-between border-t border-borderline bg-surface px-3 py-1 text-[11px] text-cs-muted lg:flex">
      <div className="flex items-center gap-3">
        <span className="flex items-center gap-1.5 text-cs-text">
          <span className="h-1.5 w-1.5 rounded-full bg-tealok" />
          <span className="font-medium">{tr.statusOnline}</span>
        </span>
        <span className="text-borderline" aria-hidden="true">
          |
        </span>
        <span translate="no" className="flex items-center gap-1 font-mono text-[10.5px] text-cs-muted">
          <Cpu className="h-3 w-3 text-cs-dim" aria-hidden="true" />
          {tr.workerReady}
        </span>
        <span className="text-borderline" aria-hidden="true">
          |
        </span>
        <span className="font-mono text-[10.5px] tabular-nums">
          {opsCount} {tr.opsLoaded} · {pluginCount} {tr.pluginsLabel}
        </span>
        <span className="text-borderline" aria-hidden="true">
          |
        </span>
        <span translate="no" className="flex items-center gap-1 text-[10.5px]">
          <Monitor className="h-3 w-3 text-cs-dim" aria-hidden="true" />
          {isDesktop ? 'Native Desktop (WebView2)' : 'Web Workbench'}
        </span>
        <span translate="no" className="flex items-center gap-1 text-[10.5px] text-cs-dim">
          <Terminal className="h-3 w-3" aria-hidden="true" />
          <span>cipherscope tui / desktop</span>
        </span>
      </div>

      <div translate="no" className="flex items-center gap-3 font-mono text-[10.5px] tabular-nums">
        {elapsedMs !== null ? <span className="text-cs-text">{elapsedMs.toFixed(2)} ms</span> : null}
        <span className="text-cs-dim">Ctrl+K · Ctrl+Enter</span>
      </div>
    </footer>
  );
}
