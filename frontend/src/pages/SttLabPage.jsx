import { useEffect, useRef, useState } from "react";
import apiClient from "../api/client";
import { encodeWavFromInt16Chunks } from "../utils/interviewHelpers";

export default function SttLabPage() {
  const [diag, setDiag] = useState({
    contextRate: null,
    trackRate: null,
    echoCancellation: null,
    noiseSuppression: null,
    autoGainControl: null,
  });
  const [recording, setRecording] = useState(false);
  const [rms, setRms] = useState(0);
  const [clipping, setClipping] = useState(false);
  const [wallSec, setWallSec] = useState(0);
  const [pcmSec, setPcmSec] = useState(0);
  const [wavBlob, setWavBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
  const [referenceText, setReferenceText] = useState(
    "Python and React are used to build full stack web applications with REST APIs."
  );
  const [running, setRunning] = useState(false);
  const [results, setResults] = useState([]);
  const [err, setErr] = useState("");

  const streamRef = useRef(null);
  const ctxRef = useRef(null);
  const chunksRef = useRef([]);
  const startedAtRef = useRef(0);

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
      if (ctxRef.current) ctxRef.current.close().catch(() => {});
    };
  }, [audioUrl]);

  async function startRec() {
    setErr("");
    setResults([]);
    setClipping(false);
    chunksRef.current = [];
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const track = stream.getAudioTracks()[0];
      const settings = track?.getSettings ? track.getSettings() : {};
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioCtx({ sampleRate: 16000 });
      ctxRef.current = ctx;
      setDiag({
        contextRate: ctx.sampleRate,
        trackRate: settings.sampleRate ?? "unknown",
        echoCancellation: String(settings.echoCancellation ?? "unknown"),
        noiseSuppression: String(settings.noiseSuppression ?? "unknown"),
        autoGainControl: String(settings.autoGainControl ?? "unknown"),
      });

      await ctx.audioWorklet.addModule("/pcm-processor.js");
      const src = ctx.createMediaStreamSource(stream);
      const node = new AudioWorkletNode(ctx, "pcm16-processor");
      node.port.onmessage = (ev) => {
        const { pcm, rms: curRms, peak } = ev.data || {};
        if (pcm) chunksRef.current.push(new Int16Array(pcm));
        if (typeof curRms === "number") setRms(curRms);
        if (typeof peak === "number" && peak >= 0.99) setClipping(true);
      };
      src.connect(node);
      node.connect(ctx.destination);
      startedAtRef.current = performance.now();
      setRecording(true);
    } catch (e) {
      setErr(e?.message || "Microphone permission failed.");
    }
  }

  function stopRec() {
    setRecording(false);
    const elapsed = (performance.now() - startedAtRef.current) / 1000;
    setWallSec(Number(elapsed.toFixed(2)));
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (ctxRef.current) {
      ctxRef.current.close().catch(() => {});
      ctxRef.current = null;
    }
    const totalSamples = chunksRef.current.reduce((acc, c) => acc + c.length, 0);
    setPcmSec(Number((totalSamples / 16000).toFixed(2)));
    const blob = encodeWavFromInt16Chunks(chunksRef.current, 16000);
    setWavBlob(blob);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl(URL.createObjectURL(blob));
  }

  async function runOnServer() {
    if (!wavBlob) return;
    setRunning(true);
    setErr("");
    try {
      const form = new FormData();
      form.append("audio", wavBlob, "stt_lab.wav");
      form.append("engines", "whisper:base.en,whisper:tiny.en,whisper:base,vosk");
      if (referenceText.trim()) form.append("reference_text", referenceText.trim());
      const { data } = await apiClient.post("/api/interview/dev/stt-lab", form, { timeout: 90000 });
      setResults(data?.results || []);
    } catch (e) {
      setErr(e?.response?.data?.error?.message || e?.message || "Server STT Lab failed.");
    } finally {
      setRunning(false);
    }
  }

  const mismatchPct =
    wallSec > 0 ? Math.round((Math.abs(wallSec - pcmSec) / wallSec) * 1000) / 10 : 0;

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6 text-slate-100">
      <div>
        <h1 className="text-2xl font-semibold">Dev STT Lab</h1>
        <p className="text-sm text-slate-400">
          Diagnose microphone sample rate, clipping, PCM vs wall-clock duration, and compare STT engines.
        </p>
      </div>

      {err && <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}

      <div className="grid gap-3 rounded-xl border border-white/10 bg-slate-900/60 p-4 text-xs font-mono sm:grid-cols-3">
        <div>AudioContext rate: {diag.contextRate ?? "—"} Hz</div>
        <div>Track rate: {diag.trackRate ?? "—"}</div>
        <div>echoCancellation: {diag.echoCancellation ?? "—"}</div>
        <div>noiseSuppression: {diag.noiseSuppression ?? "—"}</div>
        <div>autoGainControl: {diag.autoGainControl ?? "—"}</div>
        <div>Live RMS: {rms.toFixed(4)} {clipping ? "⚠️ CLIPPING" : ""}</div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {!recording ? (
          <button onClick={startRec} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white">
            Start Recording
          </button>
        ) : (
          <button onClick={stopRec} className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white">
            Stop Recording
          </button>
        )}
        <button
          onClick={runOnServer}
          disabled={!wavBlob || running}
          className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
        >
          {running ? "Running engines..." : "Run on server"}
        </button>
      </div>

      {wavBlob && (
        <div className="space-y-3 rounded-xl border border-white/10 bg-slate-900/60 p-4">
          <div className="flex flex-wrap gap-6 text-xs font-mono">
            <span>Wall-clock: {wallSec}s</span>
            <span>PCM (16 kHz): {pcmSec}s</span>
            <span className={mismatchPct > 5 ? "text-red-400" : "text-emerald-400"}>
              Diff: {mismatchPct}% {mismatchPct > 5 ? "(>5% sample-rate/chunk bug!)" : "(OK)"}
            </span>
          </div>
          <audio controls src={audioUrl} className="w-full" />
          <div>
            <label className="mb-1 block text-xs text-slate-400">Reference text (for WER)</label>
            <textarea
              value={referenceText}
              onChange={(e) => setReferenceText(e.target.value)}
              rows={2}
              className="w-full rounded-lg border border-white/10 bg-slate-950 p-2 text-sm text-slate-100"
            />
          </div>
        </div>
      )}

      {results.length > 0 && (
        <div className="space-y-2 rounded-xl border border-white/10 bg-slate-900/60 p-4">
          <h2 className="text-sm font-semibold">Server Engine Comparison</h2>
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400">
              <tr>
                <th className="py-1">Engine</th>
                <th className="py-1">Time</th>
                <th className="py-1">WER</th>
                <th className="py-1">Transcript</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.engine} className="border-t border-white/10">
                  <td className="py-2 font-mono">{r.engine}</td>
                  <td className="py-2">{r.time_ms} ms</td>
                  <td className="py-2">{r.wer ?? "—"}</td>
                  <td className="py-2 text-slate-200">{r.error ? `ERROR: ${r.error}` : r.transcript}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
