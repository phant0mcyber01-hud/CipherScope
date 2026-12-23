import { useRef, useState } from 'react';
import { AlertTriangle, FileSearch, Layers, Search, Upload } from 'lucide-react';
import { api } from '../api';
import { t } from '../i18n';
import type { FileInspectResult, Lang, StegoResult } from '../types';

interface FileStegoViewProps {
  lang: Lang;
  onSendToWorkbench: (text: string) => void;
}

export function FileStegoView({ lang, onSendToWorkbench }: FileStegoViewProps) {
  const tr = t(lang);
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [inspectData, setInspectData] = useState<FileInspectResult | null>(null);
  const [stegoData, setStegoData] = useState<StegoResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [stringFilter, setStringFilter] = useState('');
  const [channels, setChannels] = useState('RGB');
  const [bitPlane, setBitPlane] = useState(0);
  const [planeChannel, setPlaneChannel] = useState('R');

  const isStegoCandidate = (ft: string) =>
    ['PNG', 'JPEG', 'GIF87a', 'GIF89a', 'BMP', 'WEBP', 'WAV'].includes(ft);

  const handleFileSelected = async (selected: File) => {
    setFile(selected);
    setError('');
    setLoading(true);
    setStegoData(null);
    try {
      const info = await api.inspectFile(selected);
      setInspectData(info);
      if (isStegoCandidate(info.file_type)) {
        const st = await api.stegoFile(selected, channels, bitPlane, planeChannel);
        setStegoData(st);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const refreshStego = async () => {
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const st = await api.stegoFile(file, channels, bitPlane, planeChannel);
      setStegoData(st);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const filteredStrings = (inspectData?.strings ?? []).filter((s) =>
    !stringFilter.trim() ? true : s.value.toLowerCase().includes(stringFilter.trim().toLowerCase())
  );

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4">
      {/* Dropzone */}
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const f = e.dataTransfer.files?.[0];
          if (f) handleFileSelected(f);
        }}
        onClick={() => inputRef.current?.click()}
        className="bench-grid-bg flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-borderstrong bg-surface/80 px-6 py-9 text-center hover:border-signal hover:bg-surface"
      >
        <div className="mb-2.5 flex h-11 w-11 items-center justify-center rounded-lg border border-borderline bg-elevated text-signal">
          <Upload className="h-5 w-5" aria-hidden="true" />
        </div>
        <div className="font-display text-sm font-semibold text-cs-text">
          {file ? file.name : tr.uploadPrompt}
        </div>
        <div className="mt-1 text-xs text-cs-muted">{tr.uploadHint}</div>
        <input
          ref={inputRef}
          type="file"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleFileSelected(f);
            e.target.value = '';
          }}
        />
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/12 px-3 py-2 text-xs text-rose-400">
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading && <div className="text-xs text-cs-muted">Analyzing binary structure...</div>}

      {inspectData && (
        <div className="space-y-4">
          {/* Summary cards */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div className="rounded-lg border border-borderline bg-surface p-3">
              <div className="text-[11px] text-cs-muted">Type / MIME</div>
              <div className="mt-1 font-display text-sm font-semibold text-cs-text">{inspectData.file_type}</div>
              <div className="text-[11px] text-cs-dim">{inspectData.mime_type}</div>
            </div>
            <div className="rounded-lg border border-borderline bg-surface p-3">
              <div className="text-[11px] text-cs-muted">Size</div>
              <div className="mt-1 font-mono text-sm font-semibold tabular-nums text-cs-text">
                {inspectData.size_bytes.toLocaleString()} bytes
              </div>
              <div className="truncate text-[11px] text-cs-dim">{inspectData.filename}</div>
            </div>
            <div className="rounded-lg border border-borderline bg-surface p-3">
              <div className="text-[11px] text-cs-muted">Shannon Entropy</div>
              <div className="mt-1 font-mono text-sm font-semibold tabular-nums text-cs-text">
                {inspectData.entropy.toFixed(4)} / 8.0000
              </div>
              <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-elevated">
                <div
                  className={`h-full ${inspectData.entropy > 7.2 ? 'bg-amberlp' : 'bg-tealok'}`}
                  style={{ width: `${Math.min(100, (inspectData.entropy / 8) * 100)}%` }}
                />
              </div>
            </div>
            <div className="rounded-lg border border-borderline bg-surface p-3">
              <div className="text-[11px] text-cs-muted">{tr.embeddedFound}</div>
              <div className="mt-1 font-mono text-sm font-semibold tabular-nums text-cs-text">
                {inspectData.embedded_signatures.length}
              </div>
              <div className="text-[11px] text-cs-dim">
                {inspectData.embedded_signatures.length > 0 ? 'Inspect offsets below' : tr.noEmbedded}
              </div>
            </div>
          </div>

          {/* Hashes & Entropy Profile */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-borderline bg-surface p-3 text-xs">
              <h3 className="mb-2 flex items-center gap-1.5 font-display font-semibold text-cs-text">
                <FileSearch className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
                <span>Cryptographic Hashes</span>
              </h3>
              <dl className="space-y-1.5 font-mono text-[11px]">
                <div>
                  <dt className="text-cs-dim">MD5</dt>
                  <dd className="break-all text-cs-text">{inspectData.hashes.md5}</dd>
                </div>
                <div>
                  <dt className="text-cs-dim">SHA-1</dt>
                  <dd className="break-all text-cs-text">{inspectData.hashes.sha1}</dd>
                </div>
                <div>
                  <dt className="text-cs-dim">SHA-256</dt>
                  <dd className="break-all text-cs-text">{inspectData.hashes.sha256}</dd>
                </div>
              </dl>
            </div>

            <div className="rounded-lg border border-borderline bg-surface p-3 text-xs">
              <h3 className="mb-2 font-display font-semibold text-cs-text">{tr.entropyProfile}</h3>
              {inspectData.entropy_profile.length > 0 ? (
                <svg
                  viewBox={`0 0 ${inspectData.entropy_profile.length * 14} 90`}
                  className="h-24 w-full"
                  role="img"
                  aria-label="Block entropy profile"
                >
                  {inspectData.entropy_profile.map((b, i) => {
                    const h = (b.entropy / 8) * 76;
                    return (
                      <rect
                        key={b.offset}
                        x={i * 14 + 1}
                        y={82 - h}
                        width={11}
                        height={h}
                        rx={1.5}
                        fill={b.entropy > 7.2 ? '#D99B26' : '#38BDF8'}
                      />
                    );
                  })}
                </svg>
              ) : (
                <div className="text-cs-dim">File too small for block profile.</div>
              )}
            </div>
          </div>

          {/* Embedded signatures & Metadata */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-borderline bg-surface p-3 text-xs">
              <h3 className="mb-2 font-display font-semibold text-cs-text">{tr.embeddedFound}</h3>
              {inspectData.embedded_signatures.length === 0 ? (
                <div className="text-cs-dim">{tr.noEmbedded}</div>
              ) : (
                <div className="space-y-1 font-mono text-[11px]">
                  {inspectData.embedded_signatures.map((sig, i) => (
                    <div key={i} className="flex items-center justify-between rounded border border-borderline/60 bg-canvas px-2 py-1">
                      <span className="text-amberlp">{sig.offset_hex}</span>
                      <span className="text-cs-text">{sig.signature}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-lg border border-borderline bg-surface p-3 text-xs">
              <h3 className="mb-2 font-display font-semibold text-cs-text">Metadata</h3>
              {Object.keys(inspectData.metadata).length === 0 ? (
                <div className="text-cs-dim">No structured metadata found.</div>
              ) : (
                <div className="max-h-48 overflow-y-auto space-y-1 font-mono text-[11px]">
                  {Object.entries(inspectData.metadata).map(([k, v]) => (
                    <div key={k} className="flex gap-2 rounded border border-borderline/60 bg-canvas px-2 py-1">
                      <span className="shrink-0 text-cs-muted">{k}:</span>
                      <span className="break-all text-cs-text">{v}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Steganography Section */}
          {stegoData && (
            <div className="rounded-lg border border-borderline bg-surface p-3 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-1.5 font-display font-semibold text-cs-text">
                  <Layers className="h-4 w-4 text-amberlp" aria-hidden="true" />
                  <span>{tr.stegoTitle}</span>
                </h3>
                <div className="flex flex-wrap items-center gap-2">
                  {stegoData.file_type !== 'WAV' && (
                    <>
                      <label className="flex items-center gap-1 text-[11px] text-cs-muted">
                        <span>{tr.channel}</span>
                        <select value={channels} onChange={(e) => setChannels(e.target.value)} className="py-1 px-2 text-xs">
                          <option value="RGB">RGB</option>
                          <option value="RGBA">RGBA</option>
                          <option value="R">R</option>
                          <option value="G">G</option>
                          <option value="B">B</option>
                          <option value="A">A</option>
                        </select>
                      </label>
                      <label className="flex items-center gap-1 text-[11px] text-cs-muted">
                        <span>{tr.plane}</span>
                        <select value={bitPlane} onChange={(e) => setBitPlane(Number(e.target.value))} className="py-1 px-2 text-xs">
                          {[0, 1, 2, 3, 4, 5, 6, 7].map((b) => (
                            <option key={b} value={b}>
                              {b}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="flex items-center gap-1 text-[11px] text-cs-muted">
                        <span>View</span>
                        <select value={planeChannel} onChange={(e) => setPlaneChannel(e.target.value)} className="py-1 px-2 text-xs">
                          <option value="R">R</option>
                          <option value="G">G</option>
                          <option value="B">B</option>
                          <option value="ALL">RGB</option>
                        </select>
                      </label>
                    </>
                  )}
                  <button
                    type="button"
                    onClick={refreshStego}
                    className="rounded bg-cobalt px-2.5 py-1 text-xs font-semibold text-white hover:bg-blue-600"
                  >
                    {tr.analyzeStego}
                  </button>
                </div>
              </div>

              <div className="rounded border border-borderline bg-canvas p-2.5 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-cs-muted">
                  <span>
                    {tr.lsbOutput} ({stegoData.lsb.byte_length} B · printable {Math.round(stegoData.lsb.printable_ratio * 100)}%)
                  </span>
                  {stegoData.lsb.ascii_head && (
                    <button
                      type="button"
                      onClick={() => onSendToWorkbench(stegoData.lsb.ascii_head)}
                      className="font-semibold text-signal hover:underline"
                    >
                      Send ASCII to Workbench →
                    </button>
                  )}
                </div>
                {stegoData.lsb.ascii_head && (
                  <div className="rounded border border-tealok/30 bg-tealok/10 px-2 py-1 font-mono text-xs text-tealok break-all">
                    {stegoData.lsb.ascii_head}
                  </div>
                )}
                <pre className="cipher-mono max-h-28 overflow-auto font-mono text-[11px] text-cs-text whitespace-pre-wrap break-all">
                  {stegoData.lsb.text_preview}
                </pre>
              </div>

              {stegoData.bit_planes.length > 0 && (
                <div>
                  <div className="mb-2 text-[11px] font-medium text-cs-muted">{tr.bitPlanes}</div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {stegoData.bit_planes.map((bp) => (
                      <figure key={bp.plane} className="overflow-hidden rounded-lg border border-borderline bg-canvas">
                        <img
                          src={bp.data_url}
                          alt={`Bit plane ${bp.plane} (${bp.channel})`}
                          className="h-32 w-full object-contain bg-black"
                        />
                        <figcaption className="border-t border-borderline px-2 py-1 text-center font-mono text-[10px] text-cs-muted">
                          {bp.channel} · bit {bp.plane}
                        </figcaption>
                      </figure>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Strings & Hex dump */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-borderline bg-surface p-3 text-xs">
              <div className="mb-2 flex items-center justify-between gap-2">
                <h3 className="font-display font-semibold text-cs-text">
                  {tr.stringsTitle} ({filteredStrings.length})
                </h3>
                <div className="relative w-44">
                  <Search
                    className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-cs-dim"
                    aria-hidden="true"
                  />
                  <input
                    type="search"
                    value={stringFilter}
                    onChange={(e) => setStringFilter(e.target.value)}
                    placeholder="Filter..."
                    className="w-full py-1 pl-7 pr-2 text-xs"
                  />
                </div>
              </div>
              <div className="max-h-64 overflow-y-auto space-y-1 font-mono text-[11px]">
                {filteredStrings.map((s, i) => (
                  <div key={i} className="flex gap-2 rounded border border-borderline/60 bg-canvas px-2 py-0.5">
                    <span className="shrink-0 text-cs-dim">{s.offset_hex}</span>
                    <span className="break-all text-cs-text">{s.value}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-borderline bg-surface p-3 text-xs">
              <h3 className="mb-2 font-display font-semibold text-cs-text">{tr.hexDumpTitle}</h3>
              <pre className="cipher-mono max-h-64 overflow-auto rounded border border-borderline/60 bg-canvas p-2 font-mono text-[10.5px] leading-relaxed text-cs-text">
                {inspectData.hex_dump}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
