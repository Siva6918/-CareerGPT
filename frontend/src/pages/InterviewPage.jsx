import { useEffect, useReducer, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { io } from "socket.io-client";
import {
  AlertTriangle,
  Camera,
  Check,
  Eye,
  EyeOff,
  Mic,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  SkipForward,
  Square,
  Trash2,
  Video,
  VideoOff,
  Volume2,
  VolumeX,
} from "lucide-react";
import { searchRoles } from "../api/auth";
import { extractApiError, getToken } from "../api/client";
import {
  deleteInterviewSession,
  finishInterview,
  listInterviewSessions,
  startInterview,
  submitInterviewAnswer,
  transcribeAudio,
  warmupInterview,
} from "../api/interview";
import InterviewerAvatar from "../components/InterviewerAvatar";
import { useAuth } from "../context/AuthContext";
import { useInterviewMedia } from "../context/InterviewMediaContext";
import { useInterviewerVoice } from "../hooks/useInterviewerVoice";
import {
  EXPRESSION_ADVISORY_TOOLTIP,
  computeComposureScore,
  createSilenceDetector,
  encodeWavFromInt16Chunks,
  interviewReducer,
  smoothEmotionWindow,
  trimSilenceChunks,
} from "../utils/interviewHelpers";

import { API_BASE } from "../api/client";

const API_URL = API_BASE;
const MAX_ANSWER_SECONDS = 120;
const SILENCE_STOP_MS = 3000;

const ACKS = ["Thank you.", "Okay, got it.", "Alright, let's move on.", "Understood, thank you."];
const pickAck = (prev) => {
  const pool = ACKS.filter((a) => a !== prev);
  return pool[Math.floor(Math.random() * pool.length)] || ACKS[0];
};

function playTurnTone() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = 587.33;
    gain.gain.setValueAtTime(0.06, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.18);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.19);
    setTimeout(() => ctx.close().catch(() => {}), 250);
  } catch {
    // ignore audio tone errors
  }
}

export default function InterviewPage() {
  const { profile } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const focusParam = searchParams.get("focus") || "";

  const media = useInterviewMedia();
  const voice = useInterviewerVoice();
  const [{ phase }, dispatch] = useReducer(interviewReducer, { phase: "setup" });

  // Setup state
  const [tracks, setTracks] = useState([]);
  const [target, setTarget] = useState(profile?.target_role_soc || "track:full-stack");
  const [interviewType, setInterviewType] = useState("mixed");
  const [numQuestions, setNumQuestions] = useState(5);
  const [difficultyStart, setDifficultyStart] = useState(1);
  const [mode, setMode] = useState("video_audio");
  const [practiceMode, setPracticeMode] = useState(false);
  const [selectedCam, setSelectedCam] = useState("");
  const [selectedMic, setSelectedMic] = useState("");
  const [sessions, setSessions] = useState([]);
  const [warmup, setWarmup] = useState({ status: "loading", whisper: "loading", vosk: "loading", error: null });

  // Active state
  const [sessionId, setSessionId] = useState(null);
  const [questionSource, setQuestionSource] = useState("llm");
  const [question, setQuestion] = useState(null);
  const [qIndex, setQIndex] = useState(1);
  const [totalQ, setTotalQ] = useState(5);
  const [paused, setPaused] = useState(false);
  const [hideSelfView, setHideSelfView] = useState(false);
  const [confirmEnd, setConfirmEnd] = useState(false);

  const [elapsedSec, setElapsedSec] = useState(0);
  const [liveCaption, setLiveCaption] = useState({ finalText: "", partialText: "" });
  const [transcript, setTranscript] = useState("");
  const [sttNotice, setSttNotice] = useState("");
  const [sttEngineLabel, setSttEngineLabel] = useState("");
  const [lowConfidenceTranscript, setLowConfidenceTranscript] = useState(false);
  const [autoSendSec, setAutoSendSec] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [liveEmotion, setLiveEmotion] = useState({
    displayLabel: "Analysing...",
    confidence: 0,
    face: false,
    analysed: false,
    composure: null,
  });
  const [showExpressionChip, setShowExpressionChip] = useState(() => {
    try {
      return localStorage.getItem("careergpt_show_expression_chip") !== "0";
    } catch {
      return true;
    }
  });
  const [error, setError] = useState(null);

  const videoRef = useRef(null);
  const socketRef = useRef(null);
  const pcmChunksRef = useRef([]);
  const workletCtxRef = useRef(null);
  const workletNodeRef = useRef(null);
  const frameTimerRef = useRef(null);
  const ansTimerRef = useRef(null);
  const nudgeTimerRef = useRef(null);
  const autoSendTimerRef = useRef(null);
  const silenceDetRef = useRef(null);
  const emotionWindowRef = useRef([]);
  const lastAckRef = useRef("");
  const liveTextRef = useRef("");

  // Attach single shared MediaStream whenever stream or <video> element updates
  useEffect(() => {
    if (mode !== "video_audio") return undefined;
    return media.attachVideoElement(videoRef.current);
  }, [media, media.stream, phase, mode, hideSelfView]);

  // Warmup Whisper + Vosk on setup mount
  const triggerWarmup = () => {
    setWarmup((w) => ({ ...w, status: "loading", error: null }));
    warmupInterview()
      .then((st) => setWarmup(st))
      .catch((err) => setWarmup({ status: "error", error: extractApiError(err).message }));
  };

  useEffect(() => {
    searchRoles("")
      .then((list) => setTracks((list || []).filter((r) => r.kind === "track")))
      .catch(() => {});
    listInterviewSessions().then(setSessions).catch(() => {});
    triggerWarmup();
    return () => {
      if (frameTimerRef.current) clearInterval(frameTimerRef.current);
      if (ansTimerRef.current) clearInterval(ansTimerRef.current);
      if (nudgeTimerRef.current) clearTimeout(nudgeTimerRef.current);
      if (autoSendTimerRef.current) clearInterval(autoSendTimerRef.current);
      workletCtxRef.current?.close().catch(() => {});
      socketRef.current?.disconnect();
    };
  }, []);

  useEffect(() => {
    if (warmup.status !== "loading") return undefined;
    const t = setInterval(() => {
      warmupInterview()
        .then((st) => setWarmup(st))
        .catch(() => {});
    }, 1500);
    return () => clearInterval(t);
  }, [warmup.status]);

  useEffect(() => {
    if (phase === "setup" && mode !== "text_only" && !media.stream) {
      media.requestMedia({ mode, camId: selectedCam, micId: selectedMic });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, phase]);

  const stopAudioCapture = async () => {
    if (ansTimerRef.current) clearInterval(ansTimerRef.current);
    if (nudgeTimerRef.current) clearTimeout(nudgeTimerRef.current);
    try {
      workletNodeRef.current?.disconnect();
      await workletCtxRef.current?.close();
    } catch {
      // ignore
    }
    workletNodeRef.current = null;
    workletCtxRef.current = null;
    socketRef.current?.emit("audio_end", {});
  };

  const beginListening = async (qObj, sid) => {
    setError(null);
    setLiveCaption({ finalText: "", partialText: "" });
    liveTextRef.current = "";
    setSttNotice("");
    setTranscript("");
    setElapsedSec(0);
    dispatch({ type: "START_LISTENING" });

    if (mode === "text_only" || !media.stream) return;

    playTurnTone();
    pcmChunksRef.current = [];
    silenceDetRef.current = createSilenceDetector({ calibrationMs: 1000, silenceMs: SILENCE_STOP_MS });

    socketRef.current?.emit("audio_start", { session_id: sid, question_id: qObj.id, sample_rate: 16000 });

    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioCtx();
      workletCtxRef.current = ctx;
      await ctx.audioWorklet.addModule("/pcm-processor.js");
      const audioOnly = new MediaStream(media.stream.getAudioTracks());
      const src = ctx.createMediaStreamSource(audioOnly);
      const node = new AudioWorkletNode(ctx, "pcm16-processor");
      workletNodeRef.current = node;

      let heardSpeech = false;
      node.port.onmessage = (ev) => {
        const { pcm, rms } = ev.data || {};
        if (!pcm) return;
        const int16 = new Int16Array(pcm);
        pcmChunksRef.current.push(int16);
        socketRef.current?.emit("audio_chunk", { pcm });

        const vad = silenceDetRef.current?.push(rms, Date.now());
        if (vad?.speechStarted) {
          heardSpeech = true;
          if (nudgeTimerRef.current) {
            clearTimeout(nudgeTimerRef.current);
            nudgeTimerRef.current = null;
          }
        }
        if (vad?.shouldAutoStop) {
          handleStopListening(qObj, sid);
        }
      };

      src.connect(node);
      node.connect(ctx.destination);

      nudgeTimerRef.current = setTimeout(() => {
        if (!heardSpeech) {
          voice.speak("Take your time, whenever you're ready.");
        }
      }, 15000);

      ansTimerRef.current = setInterval(() => {
        setElapsedSec((prev) => {
          if (prev + 1 >= MAX_ANSWER_SECONDS) {
            handleStopListening(qObj, sid);
            return MAX_ANSWER_SECONDS;
          }
          return prev + 1;
        });
      }, 1000);
    } catch (err) {
      setError({ code: "AUDIO_CAPTURE_ERROR", message: `AudioWorklet failed: ${err?.message}. You can type your answer below.` });
    }
  };

  const askAndListen = (qObj, sid) => {
    setQuestion(qObj);
    setFeedback(null);
    dispatch({ type: "ASK_QUESTION" });
    voice.speak(qObj.text, () => {
      beginListening(qObj, sid);
    });
  };

  const handleStopListening = async (qObj = question, sid = sessionId) => {
    dispatch({ type: "FINISH_ANSWER" });
    await stopAudioCapture();

    const chunks = pcmChunksRef.current;
    if (!chunks.length) {
      dispatch({ type: "ENTER_REVIEW" });
      return;
    }

    dispatch({ type: "START_TRANSCRIBING" });
    const trimmedChunks = trimSilenceChunks(chunks);
    const wavBlob = encodeWavFromInt16Chunks(trimmedChunks, 16000);
    voice.speak("Got it, let me review that.");
    let provisionalShown = false;
    let isLowConf = false;
    setLowConfidenceTranscript(false);
    setSttEngineLabel("");
    const slowTimer = setTimeout(() => {
      provisionalShown = true;
      setSttNotice("Still transcribing...");
      if (liveTextRef.current) {
        setTranscript(liveTextRef.current);
      }
    }, 6000);
    try {
      const res = await transcribeAudio(sid, qObj.id, wavBlob, liveTextRef.current);
      clearTimeout(slowTimer);
      setTranscript(res.transcript || liveTextRef.current);
      setSttEngineLabel(res.stt_engine_label || (res.stt_engine === "vosk" ? "Vosk (backup, less accurate)" : "Whisper base.en"));
      isLowConf = Boolean(res.low_confidence_transcript || res.stt_engine === "vosk");
      setLowConfidenceTranscript(isLowConf);
      if (isLowConf) {
        setSttNotice(res.notice || "Low-confidence transcript (backup engine used). Please review, edit, or record again.");
      } else if (provisionalShown) {
        setSttNotice("");
      }
    } catch (err) {
      clearTimeout(slowTimer);
      const apiErr = extractApiError(err);
      if (liveTextRef.current) {
        isLowConf = true;
        setLowConfidenceTranscript(true);
        setSttEngineLabel("Vosk (backup, less accurate)");
        setTranscript(liveTextRef.current);
        setSttNotice(`Whisper unavailable (${apiErr.code}); kept live Vosk caption. Please review or record again.`);
      } else {
        setError(apiErr);
      }
    } finally {
      clearTimeout(slowTimer);
      dispatch({ type: "ENTER_REVIEW" });
      setAutoSendSec(isLowConf ? null : 8);
    }
  };

  // 8-second auto-send countdown in review phase (cancels on edit or pause)
  useEffect(() => {
    if (phase !== "review" || autoSendSec === null || paused || !transcript.trim()) return undefined;
    if (autoSendSec <= 0) {
      setAutoSendSec(null);
      handleSendAnswer();
      return undefined;
    }
    const t = setTimeout(() => setAutoSendSec((s) => (s === null ? null : s - 1)), 1000);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, autoSendSec, paused]);

  const handleStart = async () => {
    setError(null);
    try {
      const data = await startInterview({
        track: target,
        type: interviewType,
        num_questions: numQuestions,
        difficulty_start: difficultyStart,
        mode,
        focus_area: focusParam || undefined,
      });
      setSessionId(data.session_id);
      setTotalQ(data.total);
      setQIndex(1);
      setQuestionSource(data.question_source || "llm");
      dispatch({ type: "START_SESSION" });

      if (mode !== "text_only") {
        const token = getToken();
        const sock = io(`${API_URL}/interview`, { auth: { token }, transports: ["websocket", "polling"] });
        socketRef.current = sock;
        sock.on("caption", (ev) => {
          if (!ev?.text) return;
          liveTextRef.current = ev.text;
          setLiveCaption({
            finalText: ev.is_final ? ev.text : liveCaption.finalText,
            partialText: ev.is_final ? "" : ev.text,
          });
        });
        sock.on("emotion", (ev) => {
          if (!ev?.face) {
            setLiveEmotion((prev) => ({ ...prev, face: false, analysed: true }));
            return;
          }
          const nowMs = Date.now();
          const win = emotionWindowRef.current;
          win.push({ tsMs: nowMs, probs: ev.probs || {} });
          while (win.length > 0 && nowMs - win[0].tsMs > 2500) win.shift();
          const smoothed = smoothEmotionWindow(win, nowMs, 2000);
          const comp = computeComposureScore(ev.probs || {});
          setLiveEmotion({
            displayLabel: smoothed.displayLabel,
            confidence: smoothed.confidence,
            face: true,
            analysed: true,
            composure: comp,
          });
        });

        if (mode === "video_audio") {
          const canvas = document.createElement("canvas");
          canvas.width = 320;
          canvas.height = 240;
          const cctx = canvas.getContext("2d");
          const startTs = Date.now();
          frameTimerRef.current = setInterval(() => {
            if (document.hidden || !videoRef.current || videoRef.current.videoWidth === 0 || !socketRef.current?.connected) return;
            cctx.drawImage(videoRef.current, 0, 0, 320, 240);
            canvas.toBlob(
              (blob) => {
                blob?.arrayBuffer().then((buf) => {
                  socketRef.current?.emit("frame", { session_id: data.session_id, ts: (Date.now() - startTs) / 1000, jpeg: buf });
                });
              },
              "image/jpeg",
              0.7
            );
          }, 1000);
        }
      }

      const roleTitle = tracks.find((t) => t.soc_code === target)?.title || "Software Developer";
      const greeting = `Hi, welcome to your mock interview for ${roleTitle}. I will ask you ${data.total} questions. Take your time. Let's begin.`;
      voice.speak(greeting, () => askAndListen(data.question, data.session_id));
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleSendAnswer = async (isSkip = false) => {
    setAutoSendSec(null);
    if (!isSkip && !transcript.trim()) return;
    dispatch({ type: "START_JUDGING" });
    setError(null);
    const ack = pickAck(lastAckRef.current);
    lastAckRef.current = ack;

    if (!practiceMode && !isSkip) {
      voice.speak(ack);
    }

    try {
      const res = await submitInterviewAnswer({
        session_id: sessionId,
        question_id: question.id,
        transcript: isSkip ? "" : transcript,
        skipped: isSkip,
      });

      if (practiceMode) {
        setFeedback(res);
        dispatch({ type: "ENTER_REVIEW" });
        return;
      }

      dispatch({ type: "THINKING_NEXT" });
      if (res.next_question) {
        if (!res.next_question.follow_up_of) setQIndex((i) => i + 1);
        setTimeout(() => askAndListen(res.next_question, sessionId), 700);
      } else {
        await finalizeSession();
      }
    } catch (err) {
      setError(extractApiError(err));
      dispatch({ type: "ENTER_REVIEW" });
    }
  };

  const finalizeSession = async () => {
    dispatch({ type: "START_CLOSING" });
    await stopAudioCapture();
    if (frameTimerRef.current) clearInterval(frameTimerRef.current);
    socketRef.current?.disconnect();
    voice.speak("That's the end of the interview. Thank you. I'm preparing your report.");
    try {
      const rep = await finishInterview(sessionId);
      media.stopAllMedia();
      dispatch({ type: "GO_REPORT" });
      navigate(`/app/interview/report/${rep.report_id}`);
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  if (phase === "setup") {
    return (
      <div className="space-y-6">
        <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">Module 2 · AI Mock Interview</p>
              <h2 className="mt-1 text-2xl text-text">Configure &amp; Check Devices</h2>
            </div>
            <button
              type="button"
              onClick={() => voice.setMuted((m) => !m)}
              className="inline-flex items-center gap-1.5 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-text"
            >
              {voice.muted ? <VolumeX className="h-3.5 w-3.5 text-warn" /> : <Volume2 className="h-3.5 w-3.5 text-primary-bright" />}
              {voice.muted ? "Voice muted" : "Voice on"}
            </button>
          </div>

          {/* Speech engine warm-up banner */}
          {warmup.status === "loading" && (
            <div className="mt-4 flex items-center gap-2 rounded-[10px] border border-primary-bright/30 bg-primary-bright/10 px-4 py-2.5 font-mono text-xs text-primary-bright">
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              Preparing speech engine (Whisper + offline Vosk)...
            </div>
          )}
          {warmup.status === "error" && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-danger/40 bg-danger/10 px-4 py-2.5 text-xs text-danger">
              <span>Speech engine error: {warmup.error}</span>
              <button type="button" onClick={triggerWarmup} className="rounded border border-danger/50 px-2.5 py-1 font-mono">
                Retry
              </button>
            </div>
          )}

          {!profile?.consent_camera_mic && mode !== "text_only" && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-warn/40 bg-warn/10 p-3 text-xs text-text">
              <span>Camera/mic consent is off in your profile. Enable it or use Text only mode.</span>
              <Link to="/app/profile" className="font-mono text-warn underline">Profile Settings</Link>
            </div>
          )}

          {error && (
            <div className="mt-4 rounded-[10px] border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
              <span className="font-mono text-xs">[{error.code}]</span> {error.message}
            </div>
          )}

          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-mono text-xs text-muted">Target Track</label>
                  <select value={target} onChange={(e) => setTarget(e.target.value)} className="w-full rounded-[10px] px-3 py-2 text-sm">
                    {tracks.map((t) => <option key={t.soc_code} value={t.soc_code}>{t.title}</option>)}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-mono text-xs text-muted">Interview Type</label>
                  <select value={interviewType} onChange={(e) => setInterviewType(e.target.value)} className="w-full rounded-[10px] px-3 py-2 text-sm">
                    <option value="mixed">Mixed (Technical + HR)</option>
                    <option value="technical">Technical only</option>
                    <option value="hr">HR / Behavioral only</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-mono text-xs text-muted">Questions ({numQuestions})</label>
                  <select value={numQuestions} onChange={(e) => setNumQuestions(Number(e.target.value))} className="w-full rounded-[10px] px-3 py-2 text-sm">
                    {[3, 4, 5, 6, 8, 10].map((n) => <option key={n} value={n}>{n} questions</option>)}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-mono text-xs text-muted">Starting Difficulty</label>
                  <select value={difficultyStart} onChange={(e) => setDifficultyStart(Number(e.target.value))} className="w-full rounded-[10px] px-3 py-2 text-sm">
                    <option value={1}>1 · Foundational</option>
                    <option value={2}>2 · Intermediate</option>
                    <option value={3}>3 · Challenging</option>
                  </select>
                </div>
              </div>

              {/* Voice picker & Practice Mode */}
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-mono text-xs text-muted">Interviewer Voice</label>
                  {voice.supported ? (
                    <div className="flex gap-2">
                      <select
                        value={voice.selectedURI}
                        onChange={(e) => voice.setSelectedURI(e.target.value)}
                        className="w-full rounded-[10px] px-2.5 py-2 text-xs"
                      >
                        {voice.voices.map((v) => (
                          <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>
                        ))}
                      </select>
                      <button type="button" onClick={voice.testVoice} className="shrink-0 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-2 font-mono text-xs text-primary-bright">
                        Test
                      </button>
                    </div>
                  ) : (
                    <p className="text-xs text-muted">Speech synthesis unsupported in this browser; text-only questions will be shown.</p>
                  )}
                </div>

                <label className="flex cursor-pointer items-center justify-between rounded-[10px] border border-[var(--border)] bg-surface-2 px-3.5 py-2.5 text-xs">
                  <div>
                    <span className="block text-text">Practice mode</span>
                    <span className="text-[11px] text-muted">Show rubric feedback after each answer</span>
                  </div>
                  <input type="checkbox" checked={practiceMode} onChange={(e) => setPracticeMode(e.target.checked)} className="h-4 w-4 accent-primary-bright" />
                </label>
              </div>

              <div>
                <label className="mb-1.5 block font-mono text-xs text-muted">Session Mode</label>
                <div className="flex flex-wrap gap-2">
                  {[
                    { id: "video_audio", label: "Video + Audio", icon: Video },
                    { id: "audio_only", label: "Audio only", icon: Mic },
                    { id: "text_only", label: "Text only", icon: VideoOff },
                  ].map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setMode(m.id)}
                      className={`inline-flex items-center gap-1.5 rounded-[10px] border px-3.5 py-2 font-mono text-xs ${
                        mode === m.id ? "border-primary-bright bg-primary-bright/15 text-primary-bright" : "border-[var(--border)] bg-surface-2 text-muted hover:text-text"
                      }`}
                    >
                      <m.icon className="h-3.5 w-3.5" /> {m.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="rounded-[10px] border border-[var(--border)] bg-bg/70 p-4 text-xs text-muted">
                <p className="mb-1 flex items-center gap-1.5 font-mono text-primary-bright">
                  <ShieldCheck className="h-4 w-4" /> Privacy guarantee
                </p>
                Video frames are analyzed in memory for advisory composure and never saved. Live captions are made by an offline model on the server without saving audio, and the final audio file is deleted right after transcription. Only question and transcript text go to the AI judge.
              </div>

              <button
                type="button"
                disabled={mode !== "text_only" && warmup.status === "loading"}
                onClick={handleStart}
                className="inline-flex items-center gap-2 rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-5 py-2.5 font-mono text-xs text-bg transition hover:opacity-90 disabled:opacity-50"
              >
                <Play className="h-4 w-4" /> Start Mock Interview
              </button>
            </div>

            {/* Device Preview */}
            <div className="space-y-3 rounded-[18px] border border-[var(--border)] bg-bg/80 p-4 lg:col-span-5">
              <p className="font-mono text-xs uppercase tracking-wider text-muted">Device Check</p>
              {mode === "video_audio" ? (
                <video ref={videoRef} autoPlay muted playsInline className="aspect-video w-full -scale-x-100 rounded-[10px] bg-surface object-cover" />
              ) : (
                <div className="flex aspect-video w-full items-center justify-center rounded-[10px] border border-dashed border-[var(--border)] text-xs text-muted">
                  {mode === "audio_only" ? "Audio-only mode selected" : "Text-only mode selected"}
                </div>
              )}

              {media.cameraStuck && mode === "video_audio" && (
                <div className="space-y-2 rounded-[10px] border border-warn/40 bg-warn/10 p-3 text-xs text-text">
                  <p className="font-mono text-warn">We can&apos;t see your camera (videoWidth = 0)</p>
                  <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-muted">
                    <li>Close other apps using the camera (Zoom, Teams, Camera app).</li>
                    <li>Check Windows Settings &gt; Privacy &gt; Camera access.</li>
                    <li>Pick another camera below or reload the page.</li>
                  </ul>
                  <button type="button" onClick={() => setMode("audio_only")} className="rounded border border-warn/50 px-2.5 py-1 font-mono text-[11px] text-warn">
                    Continue audio-only
                  </button>
                </div>
              )}

              {mode !== "text_only" && (
                <>
                  <div>
                    <div className="mb-1 flex justify-between font-mono text-[11px] text-muted">
                      <span>Mic level</span><span>{media.micLevel}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-surface">
                      <div className="h-full bg-primary-bright transition-all" style={{ width: `${media.micLevel}%` }} />
                    </div>
                  </div>
                  {media.videoDevices.length > 0 && mode === "video_audio" && (
                    <select
                      value={selectedCam}
                      onChange={(e) => {
                        setSelectedCam(e.target.value);
                        media.requestMedia({ mode, camId: e.target.value, micId: selectedMic });
                      }}
                      className="w-full rounded-[10px] px-2.5 py-1.5 text-xs"
                    >
                      {media.videoDevices.map((d, i) => <option key={d.deviceId} value={d.deviceId}>{d.label || `Camera ${i + 1}`}</option>)}
                    </select>
                  )}
                  {media.audioDevices.length > 0 && (
                    <select
                      value={selectedMic}
                      onChange={(e) => {
                        setSelectedMic(e.target.value);
                        media.requestMedia({ mode, camId: selectedCam, micId: e.target.value });
                      }}
                      className="w-full rounded-[10px] px-2.5 py-1.5 text-xs"
                    >
                      {media.audioDevices.map((d, i) => <option key={d.deviceId} value={d.deviceId}>{d.label || `Microphone ${i + 1}`}</option>)}
                    </select>
                  )}
                </>
              )}
              {media.mediaError && <p className="text-xs text-warn">{media.mediaError}</p>}
            </div>
          </div>
        </div>

        {sessions.length > 0 && (
          <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6">
            <h3 className="mb-3 font-mono text-xs uppercase tracking-widest text-muted">Recent Sessions</h3>
            <div className="space-y-2">
              {sessions.map((s) => (
                <div key={s.session_id} className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[var(--border)] bg-surface-2/60 p-3 text-sm">
                  <div>
                    <span className="text-text">{s.role_title}</span>
                    <span className="ml-2 font-mono text-xs text-muted">
                      {s.interview_type} · {s.questions_answered}/{s.num_questions} answered
                      {s.answer_quality != null ? ` · ${s.answer_quality}/100` : ""}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {s.report_id && (
                      <Link to={`/app/interview/report/${s.report_id}`} className="rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-3 py-1 font-mono text-xs text-primary-bright">
                        Report
                      </Link>
                    )}
                    <button
                      type="button"
                      onClick={() => deleteInterviewSession(s.session_id).then(() => setSessions((p) => p.filter((x) => x.session_id !== s.session_id)))}
                      className="rounded-[10px] border border-danger/30 p-1.5 text-danger hover:bg-danger/10"
                      aria-label="Delete session"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="relative space-y-6">
      {questionSource === "emergency" && (
        <div className="flex items-center gap-2 rounded-[10px] border border-warn/40 bg-warn/10 px-4 py-2 text-xs text-warn">
          <AlertTriangle className="h-4 w-4 shrink-0" /> Using offline question bank because the live LLM provider is unavailable.
        </div>
      )}

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[10px] border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          <span><span className="font-mono text-xs">[{error.code}]</span> {error.message}</span>
          {mode !== "text_only" && (
            <button type="button" onClick={() => setMode("text_only")} className="rounded border border-danger/40 px-2.5 py-1 font-mono text-xs">
              Switch to Text only
            </button>
          )}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Interviewer Persona + Controls */}
        <div className="space-y-4 lg:col-span-4">
          <InterviewerAvatar
            speaking={voice.speaking}
            thinking={phase === "judging" || phase === "thinking_next"}
          />

          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => voice.speak(question?.text)} className="inline-flex items-center gap-1 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-text">
              <RotateCcw className="h-3.5 w-3.5" /> Repeat
            </button>
            <button type="button" onClick={() => handleSendAnswer(true)} className="inline-flex items-center gap-1 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-muted hover:text-text">
              <SkipForward className="h-3.5 w-3.5" /> Skip
            </button>
            <button type="button" onClick={() => setPaused((p) => !p)} className="inline-flex items-center gap-1 rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-1.5 font-mono text-xs text-muted hover:text-text">
              <Pause className="h-3.5 w-3.5" /> {paused ? "Resume" : "Pause"}
            </button>
            <button type="button" onClick={() => setConfirmEnd(true)} className="inline-flex items-center gap-1 rounded-[10px] border border-danger/40 bg-danger/10 px-3 py-1.5 font-mono text-xs text-danger">
              End
            </button>
          </div>

          {confirmEnd && (
            <div className="rounded-[10px] border border-warn/40 bg-warn/10 p-3 text-xs">
              <p className="text-text">End the interview now and generate your report?</p>
              <div className="mt-2 flex gap-2">
                <button type="button" onClick={finalizeSession} className="rounded bg-danger px-3 py-1 font-mono text-white">Yes, finish</button>
                <button type="button" onClick={() => setConfirmEnd(false)} className="rounded border border-[var(--border)] px-3 py-1 font-mono text-text">Cancel</button>
              </div>
            </div>
          )}

          {/* Small Self-view card */}
          {mode === "video_audio" && (
            <div className="rounded-[18px] border border-[var(--border)] bg-surface p-3">
              <div className="mb-2 flex items-center justify-between font-mono text-[11px] text-muted">
                <span className="flex items-center gap-1.5">
                  <span className={`h-2 w-2 rounded-full ${phase === "listening" ? "bg-danger animate-pulse" : "bg-primary-bright"}`} />
                  Self-view
                </span>
                <button type="button" onClick={() => setHideSelfView((h) => !h)} className="text-primary-bright hover:underline">
                  {hideSelfView ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                </button>
              </div>
              <video
                ref={videoRef}
                autoPlay
                muted
                playsInline
                className={`aspect-video w-full -scale-x-100 rounded-[10px] bg-bg object-cover ${hideSelfView ? "opacity-0 h-1" : ""}`}
              />
              <div className="mt-2 space-y-1.5 font-mono text-[11px]">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-muted" title={EXPRESSION_ADVISORY_TOOLTIP}>
                    Expression chip
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      const next = !showExpressionChip;
                      setShowExpressionChip(next);
                      try { localStorage.setItem("careergpt_show_expression_chip", next ? "1" : "0"); } catch {}
                    }}
                    className="text-[10px] text-primary-bright underline"
                  >
                    {showExpressionChip ? "Hide" : "Show"}
                  </button>
                </div>
                {showExpressionChip && (
                  <div
                    data-testid="live-expression-chip"
                    title={EXPRESSION_ADVISORY_TOOLTIP}
                    className="rounded-lg border border-[var(--border)] bg-bg/70 px-2.5 py-1.5 text-[11px]"
                  >
                    <div className="text-primary-bright">
                      {!media.stream || mode !== "video_audio"
                        ? "Camera off"
                        : !liveEmotion.analysed
                        ? "Analysing..."
                        : liveEmotion.face
                        ? `Expression now: ${liveEmotion.displayLabel} · ${liveEmotion.confidence}%`
                        : "No face detected"}
                    </div>
                    {liveEmotion.composure !== null && liveEmotion.face && (
                      <div className="text-[10px] text-muted">
                        Composure so far: {liveEmotion.composure}/100 (advisory)
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right: Question, Live Captions, Editable Transcript, Feedback */}
        <div className="space-y-4 lg:col-span-8">
          <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6">
            {questionSource === "emergency" && (
              <div className="mb-3 rounded-lg border border-warn/40 bg-warn/10 px-3 py-2 font-mono text-xs text-warn">
                AI question generator is unavailable, using practice questions.
              </div>
            )}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-xs uppercase tracking-widest text-primary-bright">
                {question?.follow_up_of ? "Follow-up" : `Question ${qIndex} of ${totalQ}`} · {question?.category}
                {question?.skill_tag ? ` · ${question.skill_tag}` : ""}
              </span>
              <span className="font-mono text-xs text-muted">
                State: <span className="text-text">{phase}</span> · {elapsedSec}s / {MAX_ANSWER_SECONDS}s
              </span>
            </div>
            <h2 className="mt-3 text-xl leading-snug text-text">{question?.text}</h2>
            {practiceMode && question?.reason && (
              <p className="mt-2 font-mono text-[11px] text-muted">Why this question: {question.reason}</p>
            )}

            {/* Live Captions Box */}
            {mode !== "text_only" && (
              <div className="mt-4 max-h-28 overflow-y-auto rounded-[10px] border border-[var(--border)] bg-bg/80 p-3 text-sm">
                <p className="mb-1 font-mono text-[10px] uppercase tracking-wider text-muted">
                  {phase === "transcribing" ? "Polishing transcript with Whisper..." : "Live Captions (offline Vosk)"}
                </p>
                {liveCaption.finalText || liveCaption.partialText ? (
                  <p>
                    <span className="text-text">{liveCaption.finalText} </span>
                    <span className="text-muted">{liveCaption.partialText}</span>
                  </p>
                ) : (
                  <p className="text-xs text-muted">
                    {phase === "listening" ? "Listening... speak naturally." : "Captions appear while you speak."}
                  </p>
                )}
              </div>
            )}

            {phase === "listening" && mode !== "text_only" && (
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={() => handleStopListening()}
                  className="inline-flex items-center gap-2 rounded-[10px] bg-danger px-4 py-2 font-mono text-xs text-white"
                >
                  <Square className="h-3.5 w-3.5" /> Stop Answering
                </button>
                <button
                  type="button"
                  onClick={() => silenceDetRef.current?.extend()}
                  className="rounded-[10px] border border-[var(--border)] bg-surface-2 px-3 py-2 font-mono text-xs text-muted hover:text-text"
                >
                  I&apos;m still thinking (+4s)
                </button>
              </div>
            )}

            {(phase === "review" || mode === "text_only") && !feedback && (
              <div className="mt-5">
                {sttNotice && <p className="mb-2 font-mono text-xs text-warn">{sttNotice}</p>}
                <label className="mb-1.5 flex flex-wrap items-center justify-between gap-2 font-mono text-xs text-muted">
                  <span>
                    Final Transcript{" "}
                    {sttEngineLabel && (
                      <span className="ml-2 rounded border border-[var(--border)] bg-bg px-2 py-0.5 text-[10px] text-primary-bright">
                        {sttEngineLabel}
                      </span>
                    )}
                  </span>
                  <span>Fix any words the speech recognition got wrong</span>
                </label>
                <textarea
                  rows={4}
                  value={transcript}
                  onChange={(e) => {
                    setAutoSendSec(null);
                    setTranscript(e.target.value);
                  }}
                  placeholder="Edit your transcript or type your answer..."
                  className="w-full rounded-[10px] p-3 text-sm"
                />
                <div className="mt-3 flex flex-wrap items-center justify-end gap-3">
                  {lowConfidenceTranscript && mode !== "text_only" && (
                    <button
                      type="button"
                      onClick={() => beginListening(question, sessionId)}
                      className="rounded-[10px] border border-warn/50 bg-warn/10 px-4 py-2 font-mono text-xs text-warn"
                    >
                      Record again
                    </button>
                  )}
                  {autoSendSec !== null && !lowConfidenceTranscript && (
                    <span className="font-mono text-xs text-muted">Auto-sending in {autoSendSec}s (type to cancel)</span>
                  )}
                  <button
                    type="button"
                    disabled={!transcript.trim()}
                    onClick={() => handleSendAnswer(false)}
                    className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-5 py-2 font-mono text-xs text-bg disabled:opacity-50"
                  >
                    Send answer
                  </button>
                </div>
              </div>
            )}
          </div>

          {practiceMode && feedback && (
            <div className="space-y-4 rounded-[18px] border border-primary-bright/30 bg-surface p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-mono text-xs uppercase tracking-widest text-primary-bright">Practice Mode Feedback</h3>
                {feedback.scoring_mode === "fallback" && (
                  <span className="rounded bg-warn/15 px-2.5 py-0.5 font-mono text-[11px] text-warn">
                    Estimated score (AI judge unavailable)
                  </span>
                )}
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {Object.entries(feedback.rubric || {}).map(([k, v]) => (
                  <div key={k} className="rounded-[10px] border border-[var(--border)] bg-surface-2 p-3">
                    <div className="mb-1 flex justify-between font-mono text-xs">
                      <span className="capitalize text-text">{k}</span>
                      <span className="text-primary-bright">{v}/10</span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-bg">
                      <div className="h-full bg-primary-bright" style={{ width: `${v * 10}%` }} />
                    </div>
                  </div>
                ))}
              </div>
              <p className="text-sm text-text">{feedback.feedback}</p>
              <div className="grid gap-3 text-xs sm:grid-cols-2">
                <div>
                  <p className="mb-1 font-mono text-success">Covered points</p>
                  <ul className="space-y-1 text-muted">
                    {(feedback.covered_points || []).map((p) => (
                      <li key={p} className="flex items-start gap-1.5"><Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />{p}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="mb-1 font-mono text-warn">Missing points</p>
                  <ul className="space-y-1 text-muted">
                    {(feedback.missing_points || []).map((p) => <li key={p}>• {p}</li>)}
                  </ul>
                </div>
              </div>
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => {
                    if (feedback.next_question) {
                      if (!feedback.next_question.follow_up_of) setQIndex((i) => i + 1);
                      askAndListen(feedback.next_question, sessionId);
                    } else {
                      finalizeSession();
                    }
                  }}
                  className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-5 py-2 font-mono text-xs text-bg"
                >
                  {feedback.next_question ? "Next Question" : "Finish & View Report"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
