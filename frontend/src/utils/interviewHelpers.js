/** Pure helpers for Mock Interview: sentence splitting, voice picking, WAV encoding, VAD, state machine. */

export function splitIntoSentences(text) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return [];
  const parts = clean.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [clean];
  return parts.map((s) => s.trim()).filter(Boolean);
}

export function pickBestVoice(voices) {
  if (!Array.isArray(voices) || voices.length === 0) return null;
  const scoreVoice = (v) => {
    const lang = (v.lang || "").toLowerCase();
    const name = (v.name || "").toLowerCase();
    let score = 0;
    if (lang.startsWith("en-in")) score += 40;
    else if (lang.startsWith("en-gb")) score += 30;
    else if (lang.startsWith("en-us")) score += 20;
    else if (lang.startsWith("en")) score += 10;
    else return -1;

    if (name.includes("natural") || name.includes("online") || name.includes("neural")) {
      score += 15;
    }
    if (v.localService) score += 2;
    return score;
  };

  let best = null;
  let bestScore = -1;
  for (const v of voices) {
    const s = scoreVoice(v);
    if (s > bestScore) {
      bestScore = s;
      best = v;
    }
  }
  return best || voices[0];
}

export function encodeWavFromInt16Chunks(chunks, sampleRate = 16000) {
  let totalSamples = 0;
  for (const c of chunks) totalSamples += c.length;
  const buffer = new ArrayBuffer(44 + totalSamples * 2);
  const view = new DataView(buffer);

  const writeStr = (offset, str) => {
    for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + totalSamples * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // byte rate
  view.setUint16(32, 2, true); // block align
  view.setUint16(34, 16, true); // bits per sample
  writeStr(36, "data");
  view.setUint32(40, totalSamples * 2, true);

  let offset = 44;
  for (const c of chunks) {
    for (let i = 0; i < c.length; i++) {
      view.setInt16(offset, c[i], true);
      offset += 2;
    }
  }
  return new Blob([buffer], { type: "audio/wav" });
}

/**
 * Energy-based silence detector:
 * - Calibrates ambient noise floor during the first `calibrationMs` (default 1000ms)
 * - Marks speechStarted once rms exceeds max(0.015, noiseFloor * 2.5)
 * - Returns { shouldAutoStop: true } after `silenceMs` of silence following speech
 */
export function createSilenceDetector({ calibrationMs = 1000, silenceMs = 3000 } = {}) {
  let startTs = null;
  let noiseSamples = [];
  let noiseFloor = 0.01;
  let speechStarted = false;
  let lastSpeechTs = null;

  return {
    push(rms, nowMs) {
      if (startTs === null) startTs = nowMs;
      if (nowMs - startTs <= calibrationMs) {
        noiseSamples.push(rms);
        const avg = noiseSamples.reduce((a, b) => a + b, 0) / noiseSamples.length;
        noiseFloor = Math.max(0.006, avg);
        return { speechStarted: false, shouldAutoStop: false, noiseFloor };
      }
      const threshold = Math.max(0.015, noiseFloor * 2.5);
      if (rms >= threshold) {
        speechStarted = true;
        lastSpeechTs = nowMs;
      }
      const silentFor = speechStarted && lastSpeechTs !== null ? nowMs - lastSpeechTs : 0;
      return {
        speechStarted,
        shouldAutoStop: speechStarted && silentFor >= silenceMs,
        silentForMs: silentFor,
        noiseFloor,
      };
    },
    extend() {
      if (lastSpeechTs !== null) lastSpeechTs += 4000;
    },
  };
}

export const INTERVIEW_STATES = new Set([
  "setup",
  "greeting",
  "asking",
  "listening",
  "finishing_answer",
  "transcribing",
  "review",
  "judging",
  "thinking_next",
  "closing",
  "report",
]);

export const FRIENDLY_EXPRESSION_MAP = {
  happy: "Positive",
  neutral: "Calm",
  surprise: "Surprised",
  sad: "Low",
  fear: "Nervous",
  angry: "Tense",
  disgust: "Uncomfortable",
};

const COMPOSURE_WEIGHTS = {
  happy: 1.0,
  neutral: 0.9,
  surprise: 0.5,
  sad: 0.25,
  angry: 0.1,
  disgust: 0.1,
  fear: 0.0,
};

export const EXPRESSION_ADVISORY_TOOLTIP =
  "Estimated by a model trained on a public dataset; accuracy is about 68% overall and lower for nervous faces. It is advisory only.";

export function formatExpressionLabel(rawLabel) {
  const key = String(rawLabel || "neutral").toLowerCase();
  const friendly = FRIENDLY_EXPRESSION_MAP[key] || "Calm";
  return `${friendly} (${key})`;
}

export function smoothEmotionWindow(events, nowMs = Date.now(), windowMs = 2000) {
  const recent = (events || []).filter((e) => e && e.probs && nowMs - (e.tsMs || 0) <= windowMs);
  const pool = recent.length > 0 ? recent : (events || []).slice(-1);
  if (pool.length === 0) {
    return { rawLabel: "neutral", friendlyLabel: "Calm", displayLabel: "Calm (neutral)", confidence: 0 };
  }
  const avg = {};
  for (const item of pool) {
    for (const [k, v] of Object.entries(item.probs || {})) {
      avg[k] = (avg[k] || 0) + Number(v || 0) / pool.length;
    }
  }
  const top = Object.entries(avg).sort((a, b) => b[1] - a[1])[0] || ["neutral", 0];
  const rawLabel = top[0];
  const friendlyLabel = FRIENDLY_EXPRESSION_MAP[rawLabel] || "Calm";
  return {
    rawLabel,
    friendlyLabel,
    displayLabel: `${friendlyLabel} (${rawLabel})`,
    confidence: Math.round(top[1] * 100),
  };
}

export function computeComposureScore(probs) {
  if (!probs || typeof probs !== "object") return null;
  let score = 0;
  for (const [k, w] of Object.entries(COMPOSURE_WEIGHTS)) {
    score += w * Number(probs[k] || 0);
  }
  return Math.max(0, Math.min(100, Math.round(score * 100)));
}

export function trimSilenceChunks(chunks, rmsThreshold = 180, padChunks = 2) {
  if (!Array.isArray(chunks) || chunks.length <= padChunks * 2 + 1) return chunks || [];
  const isLoud = (int16Arr) => {
    if (!int16Arr || !int16Arr.length) return false;
    let sumSq = 0;
    for (let i = 0; i < int16Arr.length; i++) sumSq += int16Arr[i] * int16Arr[i];
    return Math.sqrt(sumSq / int16Arr.length) >= rmsThreshold;
  };
  let first = 0;
  while (first < chunks.length && !isLoud(chunks[first])) first++;
  if (first >= chunks.length) return chunks;
  let last = chunks.length - 1;
  while (last > first && !isLoud(chunks[last])) last--;
  const start = Math.max(0, first - padChunks);
  const end = Math.min(chunks.length, last + padChunks + 1);
  return chunks.slice(start, end);
}

export function interviewReducer(state, action) {
  switch (action.type) {
    case "START_SESSION":
      return { ...state, phase: "greeting" };
    case "ASK_QUESTION":
      return { ...state, phase: "asking" };
    case "START_LISTENING":
      return { ...state, phase: "listening" };
    case "FINISH_ANSWER":
      return { ...state, phase: "finishing_answer" };
    case "START_TRANSCRIBING":
      return { ...state, phase: "transcribing" };
    case "ENTER_REVIEW":
      return { ...state, phase: "review" };
    case "START_JUDGING":
      return { ...state, phase: "judging" };
    case "THINKING_NEXT":
      return { ...state, phase: "thinking_next" };
    case "START_CLOSING":
      return { ...state, phase: "closing" };
    case "GO_REPORT":
      return { ...state, phase: "report" };
    case "RESET_SETUP":
      return { ...state, phase: "setup" };
    default:
      return state;
  }
}

