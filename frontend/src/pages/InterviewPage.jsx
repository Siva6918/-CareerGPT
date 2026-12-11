import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { io } from "socket.io-client";
import {
  AlertTriangle,
  Camera,
  Check,
  Mic,
  MicOff,
  Play,
  ShieldCheck,
  Square,
  Trash2,
  Video,
  VideoOff,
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
} from "../api/interview";
import { useAuth } from "../context/AuthContext";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5000";
const MAX_ANSWER_SECONDS = 120;

export default function InterviewPage() {
  const { profile } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const focusParam = searchParams.get("focus") || "";

  const [phase, setPhase] = useState("setup"); // setup | active
  const [tracks, setTracks] = useState([]);
  const [target, setTarget] = useState(profile?.target_role_soc || "track:full-stack");
  const [interviewType, setInterviewType] = useState("mixed");
  const [numQuestions, setNumQuestions] = useState(5);
  const [difficultyStart, setDifficultyStart] = useState(1);
  const [mode, setMode] = useState("video_audio");
  const [sessions, setSessions] = useState([]);

  // Devices & preview
  const [videoDevices, setVideoDevices] = useState([]);
  const [audioDevices, setAudioDevices] = useState([]);
  const [selectedCam, setSelectedCam] = useState("");
  const [selectedMic, setSelectedMic] = useState("");
  const [micLevel, setMicLevel] = useState(0);
  const [deviceError, setDeviceError] = useState(null);

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const socketRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const frameTimerRef = useRef(null);
  const ansTimerRef = useRef(null);
  const emotionWindowRef = useRef([]);

  // Session state
  const [sessionId, setSessionId] = useState(null);
  const [questionSource, setQuestionSource] = useState("llm");
  const [question, setQuestion] = useState(null);
  const [qIndex, setQIndex] = useState(1);
  const [totalQ, setTotalQ] = useState(5);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [judging, setJudging] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [transcript, setTranscript] = useState("");
  const [feedback, setFeedback] = useState(null);
  const [liveEmotion, setLiveEmotion] = useState({ label: "neutral", confidence: 0, face: false });
  const [error, setError] = useState(null);

  const stopMedia = () => {
    if (frameTimerRef.current) clearInterval(frameTimerRef.current);
    if (ansTimerRef.current) clearInterval(ansTimerRef.current);
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      try {
        recorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (socketRef.current) {
      socketRef.current.disconnect();
      socketRef.current = null;
    }
  };

  useEffect(() => {
    searchRoles("")
      .then((list) => setTracks((list || []).filter((r) => r.kind === "track")))
      .catch(() => {});
    listInterviewSessions().then(setSessions).catch(() => {});
    return () => stopMedia();
  }, []);

  const startDeviceCheck = async (targetMode = mode, camId = selectedCam, micId = selectedMic) => {
    setDeviceError(null);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (targetMode === "text_only") return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setDeviceError("Your browser does not support camera/microphone capture. Use Text only mode.");
      return;
    }
    try {
      const constraints = {
        audio: micId ? { deviceId: { exact: micId } } : true,
        video:
          targetMode === "video_audio"
            ? camId
              ? { deviceId: { exact: camId }, width: 640, height: 480 }
              : { width: 640, height: 480 }
            : false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      if (videoRef.current && targetMode === "video_audio") {
        videoRef.current.srcObject = stream;
      }

      const devs = await navigator.mediaDevices.enumerateDevices();
      setVideoDevices(devs.filter((d) => d.kind === "videoinput"));
      setAudioDevices(devs.filter((d) => d.kind === "audioinput"));

      // Audio level meter
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        const ctx = new AudioCtx();
        audioCtxRef.current = ctx;
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        src.connect(analyser);
        const buf = new Uint8Array(analyser.frequencyBinCount);
        const tick = () => {
          if (!audioCtxRef.current) return;
          analyser.getByteFrequencyData(buf);
          const avg = buf.reduce((a, b) => a + b, 0) / buf.length;
          setMicLevel(Math.min(100, Math.round((avg / 128) * 100)));
          requestAnimationFrame(tick);
        };
        tick();
      }
    } catch {
      setDeviceError("Camera or microphone permission was denied. You can switch to Audio only or Text only mode.");
    }
  };

  useEffect(() => {
    if (phase === "setup" && mode !== "text_only") {
      startDeviceCheck(mode);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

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
      setQuestion(data.question);
      setQIndex(1);
      setTotalQ(data.total);
      setQuestionSource(data.question_source || "llm");
      setTranscript("");
      setFeedback(null);
      setPhase("active");

      if (mode === "video_audio") {
        if (!streamRef.current) await startDeviceCheck("video_audio");
        if (videoRef.current && streamRef.current) {
          videoRef.current.srcObject = streamRef.current;
        }
        const token = getToken();
        const sock = io(`${API_URL}/interview`, { auth: { token }, transports: ["websocket", "polling"] });
        socketRef.current = sock;
        sock.on("emotion", (ev) => {
          if (!ev?.face) {
            setLiveEmotion((prev) => ({ ...prev, face: false }));
            return;
          }
          const win = emotionWindowRef.current;
          win.push(ev.probs || {});
          if (win.length > 3) win.shift();
          const avg = {};
          for (const f of win) {
            for (const [k, v] of Object.entries(f)) {
              avg[k] = (avg[k] || 0) + v / win.length;
            }
          }
          const top = Object.entries(avg).sort((a, b) => b[1] - a[1])[0] || ["neutral", 0];
          setLiveEmotion({ label: top[0], confidence: Math.round(top[1] * 100), face: true });
        });

        // 1 frame/sec capture onto 320x240 canvas (stops when tab hidden)
        const canvas = document.createElement("canvas");
        canvas.width = 320;
        canvas.height = 240;
        const cctx = canvas.getContext("2d");
        const startTime = Date.now();
        frameTimerRef.current = setInterval(() => {
          if (document.hidden || !videoRef.current || !socketRef.current?.connected) return;
          cctx.drawImage(videoRef.current, 0, 0, 320, 240);
          canvas.toBlob(
            (blob) => {
              if (!blob) return;
              blob.arrayBuffer().then((buf) => {
                socketRef.current?.emit("frame", {
                  session_id: data.session_id,
                  ts: (Date.now() - startTime) / 1000,
                  jpeg: buf,
                });
              });
            },
            "image/jpeg",
            0.7
          );
        }, 1000);
      }
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleToggleRecord = () => {
    if (recording) {
      if (ansTimerRef.current) clearInterval(ansTimerRef.current);
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    if (!streamRef.current) {
      setError({ message: "Microphone stream unavailable. Switch to Text only or allow mic access." });
      return;
    }
    setError(null);
    chunksRef.current = [];
    const audioOnlyStream = new MediaStream(streamRef.current.getAudioTracks());
    const mr = new MediaRecorder(audioOnlyStream);
    recorderRef.current = mr;
    mr.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
    };
    mr.onstop = async () => {
      const blob = new Blob(chunksRef.current, { type: mr.mimeType || "audio/webm" });
      setTranscribing(true);
      try {
        const res = await transcribeAudio(sessionId, question.id, blob);
        setTranscript(res.transcript || "");
      } catch (err) {
        setError(extractApiError(err));
      } finally {
        setTranscribing(false);
      }
    };
    mr.start();
    setRecording(true);
    setElapsedSec(0);
    ansTimerRef.current = setInterval(() => {
      setElapsedSec((prev) => {
        if (prev + 1 >= MAX_ANSWER_SECONDS) {
          clearInterval(ansTimerRef.current);
          recorderRef.current?.stop();
          setRecording(false);
          return MAX_ANSWER_SECONDS;
        }
        return prev + 1;
      });
    }, 1000);
  };

  const handleSubmitAnswer = async () => {
    if (!transcript.trim()) return;
    setJudging(true);
    setError(null);
    try {
      const res = await submitInterviewAnswer({
        session_id: sessionId,
        question_id: question.id,
        transcript,
      });
      setFeedback(res);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setJudging(false);
    }
  };

  const handleNextOrFinish = async () => {
    if (feedback?.next_question) {
      setQuestion(feedback.next_question);
      setQIndex((i) => i + 1);
      setTranscript("");
      setFeedback(null);
      setElapsedSec(0);
      return;
    }
    try {
      const rep = await finishInterview(sessionId);
      stopMedia();
      navigate(`/app/interview/report/${rep.report_id}`);
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleDeleteSession = async (sid) => {
    try {
      await deleteInterviewSession(sid);
      setSessions((prev) => prev.filter((s) => s.session_id !== sid));
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  if (phase === "setup") {
    return (
      <div className="space-y-6">
        <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6">
          <p className="font-mono text-xs uppercase tracking-widest text-primary-bright">
            Module 2 · AI Mock Interview
          </p>
          <h2 className="mt-1 text-2xl text-text">Configure &amp; Check Devices</h2>
          {focusParam && (
            <p className="mt-1 font-mono text-xs text-gold">
              Focused practice mode: targeting {focusParam}
            </p>
          )}

          {!profile?.consent_camera_mic && mode !== "text_only" && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-warn/40 bg-warn/10 p-3 text-xs text-text">
              <span>Camera/microphone consent is off in your profile. Enable it or choose Text only mode.</span>
              <Link to="/app/profile" className="font-mono text-warn underline">
                Open Profile Settings
              </Link>
            </div>
          )}

          {error && (
            <div className="mt-4 rounded-[10px] border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
              {error.message}
            </div>
          )}

          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-mono text-xs text-muted">Target Track</label>
                  <select value={target} onChange={(e) => setTarget(e.target.value)} className="w-full rounded-[10px] px-3 py-2 text-sm">
                    {tracks.map((t) => (
                      <option key={t.soc_code} value={t.soc_code}>{t.title}</option>
                    ))}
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
                    {[3, 4, 5, 6, 8, 10].map((n) => (
                      <option key={n} value={n}>{n} questions</option>
                    ))}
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
                        mode === m.id
                          ? "border-primary-bright bg-primary-bright/15 text-primary-bright"
                          : "border-[var(--border)] bg-surface-2 text-muted hover:text-text"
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
                Video frames are analyzed in memory for advisory composure and never saved. Audio is deleted immediately after server-side transcription. Only the question and transcript text are sent to the AI judge.
              </div>

              <button
                type="button"
                onClick={handleStart}
                className="inline-flex items-center gap-2 rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-5 py-2.5 font-mono text-xs text-bg transition hover:opacity-90"
              >
                <Play className="h-4 w-4" /> Start Mock Interview
              </button>
            </div>

            {/* Device Preview */}
            <div className="space-y-3 rounded-[18px] border border-[var(--border)] bg-bg/80 p-4 lg:col-span-5">
              <p className="font-mono text-xs uppercase tracking-wider text-muted">Device Check</p>
              {mode === "video_audio" ? (
                <video
                  ref={videoRef}
                  autoPlay
                  muted
                  playsInline
                  className="aspect-video w-full -scale-x-100 rounded-[10px] bg-surface object-cover"
                />
              ) : (
                <div className="flex aspect-video w-full items-center justify-center rounded-[10px] border border-dashed border-[var(--border)] text-xs text-muted">
                  {mode === "audio_only" ? "Audio-only mode selected" : "Text-only mode selected"}
                </div>
              )}

              {mode !== "text_only" && (
                <>
                  <div>
                    <div className="mb-1 flex justify-between font-mono text-[11px] text-muted">
                      <span>Mic level</span>
                      <span>{micLevel}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-surface">
                      <div className="h-full bg-primary-bright transition-all" style={{ width: `${micLevel}%` }} />
                    </div>
                  </div>
                  {videoDevices.length > 0 && mode === "video_audio" && (
                    <select
                      value={selectedCam}
                      onChange={(e) => {
                        setSelectedCam(e.target.value);
                        startDeviceCheck(mode, e.target.value, selectedMic);
                      }}
                      className="w-full rounded-[10px] px-2.5 py-1.5 text-xs"
                    >
                      {videoDevices.map((d, i) => (
                        <option key={d.deviceId} value={d.deviceId}>{d.label || `Camera ${i + 1}`}</option>
                      ))}
                    </select>
                  )}
                  {audioDevices.length > 0 && (
                    <select
                      value={selectedMic}
                      onChange={(e) => {
                        setSelectedMic(e.target.value);
                        startDeviceCheck(mode, selectedCam, e.target.value);
                      }}
                      className="w-full rounded-[10px] px-2.5 py-1.5 text-xs"
                    >
                      {audioDevices.map((d, i) => (
                        <option key={d.deviceId} value={d.deviceId}>{d.label || `Microphone ${i + 1}`}</option>
                      ))}
                    </select>
                  )}
                </>
              )}
              {deviceError && <p className="text-xs text-warn">{deviceError}</p>}
              <p className="text-[11px] text-muted">Tip: Sit in a quiet room with front lighting so the face detector can track your composure.</p>
            </div>
          </div>
        </div>

        {/* Past sessions */}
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
                      <Link
                        to={`/app/interview/report/${s.report_id}`}
                        className="rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-3 py-1 font-mono text-xs text-primary-bright"
                      >
                        Report
                      </Link>
                    )}
                    <button
                      type="button"
                      onClick={() => handleDeleteSession(s.session_id)}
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
    <div className="space-y-6">
      {questionSource === "emergency" && (
        <div className="flex items-center gap-2 rounded-[10px] border border-warn/40 bg-warn/10 px-4 py-2 text-xs text-warn">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          Using offline question bank because the live LLM provider is unavailable.
        </div>
      )}

      {error && (
        <div className="rounded-[10px] border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          {error.message}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Question + Transcript + Feedback */}
        <div className="space-y-4 lg:col-span-8">
          <div className="rounded-[18px] border border-[var(--border)] bg-surface p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-xs uppercase tracking-widest text-primary-bright">
                Question {qIndex} of {totalQ} · {question?.category}
              </span>
              <span className="font-mono text-xs text-muted">
                Difficulty: {"●".repeat(question?.difficulty || 1)}{"○".repeat(3 - (question?.difficulty || 1))}
              </span>
            </div>
            <h2 className="mt-3 text-xl leading-snug text-text">{question?.text}</h2>

            {/* Controls */}
            {mode !== "text_only" && (
              <div className="mt-5 flex flex-wrap items-center gap-4">
                <button
                  type="button"
                  onClick={handleToggleRecord}
                  disabled={transcribing || judging || Boolean(feedback)}
                  className={`inline-flex items-center gap-2 rounded-[10px] px-5 py-2.5 font-mono text-xs transition ${
                    recording
                      ? "bg-danger text-white"
                      : "bg-gradient-to-r from-primary to-primary-bright text-bg"
                  } disabled:opacity-50`}
                >
                  {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  {recording ? "Stop Recording" : "Record Answer"}
                </button>
                <span className="font-mono text-xs text-muted">
                  {elapsedSec}s / {MAX_ANSWER_SECONDS}s
                </span>
                {transcribing && <span className="font-mono text-xs text-primary-bright">Transcribing with Whisper...</span>}
              </div>
            )}

            <div className="mt-5">
              <label className="mb-1.5 flex items-center justify-between font-mono text-xs text-muted">
                <span>Transcript</span>
                <span className="text-[11px]">Fix any words the speech recognition got wrong</span>
              </label>
              <textarea
                rows={5}
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                disabled={Boolean(feedback)}
                placeholder="Your spoken transcript appears here (or type directly in Text only mode)..."
                className="w-full rounded-[10px] p-3 text-sm"
              />
              {!feedback && (
                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    disabled={judging || transcribing || !transcript.trim()}
                    onClick={handleSubmitAnswer}
                    className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-5 py-2 font-mono text-xs text-bg disabled:opacity-50"
                  >
                    {judging ? "Evaluating..." : "Submit Answer"}
                  </button>
                </div>
              )}
            </div>
          </div>

          {feedback && (
            <div className="space-y-4 rounded-[18px] border border-primary-bright/30 bg-surface p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-mono text-xs uppercase tracking-widest text-primary-bright">Rubric Feedback</h3>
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

              <div className="grid gap-3 sm:grid-cols-2 text-xs">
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
                    {(feedback.missing_points || []).map((p) => (
                      <li key={p}>• {p}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={handleNextOrFinish}
                  className="rounded-[10px] bg-gradient-to-r from-primary to-primary-bright px-5 py-2 font-mono text-xs text-bg"
                >
                  {feedback.next_question ? "Next Question" : "Finish & View Report"}
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Right: Camera + Live Emotion */}
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-[18px] border border-[var(--border)] bg-surface p-4">
            <p className="mb-2 flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-muted">
              <Camera className="h-3.5 w-3.5 text-primary-bright" /> Live Composure (Advisory)
            </p>
            {mode === "video_audio" ? (
              <video
                ref={videoRef}
                autoPlay
                muted
                playsInline
                className="aspect-video w-full -scale-x-100 rounded-[10px] bg-bg object-cover"
              />
            ) : (
              <div className="flex aspect-video w-full items-center justify-center rounded-[10px] border border-dashed border-[var(--border)] text-xs text-muted">
                Camera off ({mode.replace("_", " ")})
              </div>
            )}
            <div className="mt-3 flex items-center justify-between font-mono text-xs">
              <span className="text-muted">Smoothed expression:</span>
              <span className="rounded-[10px] border border-primary-bright/40 bg-primary-bright/10 px-2.5 py-1 capitalize text-primary-bright">
                {liveEmotion.face ? `${liveEmotion.label} (${liveEmotion.confidence}%)` : "No face"}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
