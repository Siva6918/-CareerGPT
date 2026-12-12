import { describe, expect, it } from "vitest";
import {
  computeComposureScore,
  createSilenceDetector,
  formatExpressionLabel,
  interviewReducer,
  pickBestVoice,
  smoothEmotionWindow,
  splitIntoSentences,
  trimSilenceChunks,
} from "./interviewHelpers";

describe("splitIntoSentences", () => {
  it("splits multi-sentence interviewer prompts cleanly", () => {
    const out = splitIntoSentences("Hi! Welcome to CareerGPT. Take your time? Let's begin.");
    expect(out).toEqual([
      "Hi!",
      "Welcome to CareerGPT.",
      "Take your time?",
      "Let's begin.",
    ]);
  });
});

describe("pickBestVoice", () => {
  it("prefers English India Natural voices over UK and US", () => {
    const voices = [
      { name: "David", lang: "en-US", voiceURI: "us" },
      { name: "George", lang: "en-GB", voiceURI: "gb" },
      { name: "Neerja Online (Natural)", lang: "en-IN", voiceURI: "in_nat" },
    ];
    expect(pickBestVoice(voices)?.voiceURI).toBe("in_nat");
  });
});

describe("createSilenceDetector", () => {
  it("triggers autoStop after 3s silence only after speech started", () => {
    const det = createSilenceDetector({ calibrationMs: 1000, silenceMs: 3000 });
    // Ambient noise calibration
    expect(det.push(0.005, 0).shouldAutoStop).toBe(false);
    expect(det.push(0.005, 500).shouldAutoStop).toBe(false);
    // Noise only after calibration -> never triggers
    expect(det.push(0.008, 4500).shouldAutoStop).toBe(false);
    // Speech starts
    expect(det.push(0.08, 5000).speechStarted).toBe(true);
    // Brief pause (1.5s) -> still listening
    expect(det.push(0.005, 6500).shouldAutoStop).toBe(false);
    // Extend adds 4s
    det.extend();
    expect(det.push(0.005, 8500).shouldAutoStop).toBe(false);
    // 3s after extended speech -> autoStop
    expect(det.push(0.005, 12500).shouldAutoStop).toBe(true);
  });
});

describe("interviewReducer state machine", () => {
  it("transitions through full interview lifecycle", () => {
    let s = { phase: "setup" };
    const seq = [
      ["START_SESSION", "greeting"],
      ["ASK_QUESTION", "asking"],
      ["START_LISTENING", "listening"],
      ["FINISH_ANSWER", "finishing_answer"],
      ["START_TRANSCRIBING", "transcribing"],
      ["ENTER_REVIEW", "review"],
      ["START_JUDGING", "judging"],
      ["THINKING_NEXT", "thinking_next"],
      ["START_CLOSING", "closing"],
      ["GO_REPORT", "report"],
    ];
    for (const [type, expected] of seq) {
      s = interviewReducer(s, { type });
      expect(s.phase).toBe(expected);
    }
  });
});

describe("expression helpers", () => {
  it("maps raw emotion labels to friendly display labels", () => {
    expect(formatExpressionLabel("neutral")).toBe("Calm (neutral)");
    expect(formatExpressionLabel("fear")).toBe("Nervous (fear)");
    expect(formatExpressionLabel("happy")).toBe("Positive (happy)");
  });

  it("smooths emotion window over 2 seconds and computes advisory composure", () => {
    const now = 10000;
    const events = [
      { tsMs: 5000, probs: { fear: 0.9, neutral: 0.1 } }, // older than 2s -> ignored
      { tsMs: 8500, probs: { neutral: 0.8, happy: 0.2 } },
      { tsMs: 9500, probs: { neutral: 0.6, happy: 0.4 } },
    ];
    const smoothed = smoothEmotionWindow(events, now, 2000);
    expect(smoothed.rawLabel).toBe("neutral");
    expect(smoothed.displayLabel).toBe("Calm (neutral)");
    expect(smoothed.confidence).toBe(70);
    expect(computeComposureScore({ happy: 1.0 })).toBe(100);
    expect(computeComposureScore({ fear: 1.0 })).toBe(0);
  });

  it("trims leading and trailing near-silent PCM chunks", () => {
    const silent = new Int16Array(160).fill(5);
    const loud = new Int16Array(160).fill(1500);
    const chunks = [silent, silent, silent, silent, loud, loud, silent, silent, silent, silent];
    const trimmed = trimSilenceChunks(chunks, 180, 1);
    expect(trimmed.length).toBe(4);
  });
});

