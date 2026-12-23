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
          <span className="h-2 w-2 rounded-full bg-tealok" />
          <span className="font-medium">{tr.statusOnline}</span>
        </span>
        <span className="text-borderstrong">│</span>
        <span className="flex items-center gap-1 font-mono tabular-nums">
          <Cpu className="h-3 w-3 text-signal" aria-hidden="true" />
          {opsCount} {tr.opsLoaded} · {pluginCount} {tr.pluginsLabel}
        </span>
        <span className="text-borderstrong">│</span>
        <span className="flex items-center gap-1">
          <Monitor className="h-3 w-3 text-cs-dim" aria-hidden="true" />
          {isDesktop ? 'Native Desktop (WebView2)' : 'Web Workbench'}
        </span>
        <span className="flex items-center gap-1 text-cs-dim">
          <Terminal className="h-3 w-3" aria-hidden="true" />
          <span>cipherscope tui / desktop</span>
        </span>
      </div>

      <div className="flex items-center gap-3 font-mono tabular-nums">
        {elapsedMs !== null && (
          <span className="text-tealok">{elapsedMs.toFixed(2)} ms</span>
        )}
        <span className="text-cs-dim">Ctrl+K Palette · Ctrl+Enter Bake</span>
      </div>
    </footer>
  );
}
