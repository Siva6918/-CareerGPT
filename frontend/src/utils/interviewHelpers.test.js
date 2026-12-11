import { describe, expect, it } from "vitest";
import {
  createSilenceDetector,
  interviewReducer,
  pickBestVoice,
  splitIntoSentences,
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

