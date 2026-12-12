// Live captions + transcript using the browser's built-in speech recognition.
// No audio is uploaded to the server. Works in Chrome and Edge; check `supported`.
import { useCallback, useEffect, useRef, useState } from "react";

const SR =
  typeof window !== "undefined" &&
  (window.SpeechRecognition || window.webkitSpeechRecognition);
const join = (...parts) => parts.map((p) => String(p || "").trim()).filter(Boolean).join(" ");

export default function useSpeechAnswer({ lang = "en-IN" } = {}) {
  const [finalText, setFinalText] = useState("");
  const [interimText, setInterimText] = useState("");
  const [listening, setListening] = useState(false);
  const [error, setError] = useState("");

  const rec = useRef(null);
  const wanted = useRef(false); // true while the user should be heard
  const saved = useRef(""); // text from earlier recognition sessions
  const current = useRef(""); // final text of the running session
  const pending = useRef(""); // words heard but not yet finalised

  const begin = useCallback(() => {
    if (!SR) return;
    const r = new SR();
    r.lang = lang;
    r.continuous = true;
    r.interimResults = true;

    r.onresult = (e) => {
      if (rec.current !== r) return;
      let done = "";
      let live = "";
      // Rebuild from the full list each time, which avoids repeated words.
      for (let i = 0; i < e.results.length; i++) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) done = join(done, t);
        else live = join(live, t);
      }
      current.current = done;
      pending.current = live;
      setFinalText(join(saved.current, done));
      setInterimText(live);
    };

    r.onerror = (e) => {
      if (e.error === "no-speech" || e.error === "aborted") return; // restarts below
      wanted.current = false;
      setListening(false);
      setError(
        e.error === "not-allowed" || e.error === "service-not-allowed"
          ? "Please allow microphone access, then try again."
          : e.error === "audio-capture"
            ? "No microphone was found. You can type your answer below."
            : "Voice input is unavailable right now. You can type your answer below."
      );
    };

    // Browsers end a session after silence, so keep the words and restart.
    r.onend = () => {
      if (rec.current !== r) return;
      saved.current = join(saved.current, current.current, pending.current);
      current.current = "";
      pending.current = "";
      setFinalText(saved.current);
      setInterimText("");
      if (wanted.current) {
        setTimeout(() => wanted.current && rec.current === r && begin(), 150);
      } else {
        setListening(false);
      }
    };

    rec.current = r;
    try {
      r.start();
    } catch {
      wanted.current = false;
      setListening(false);
    }
  }, [lang]);

  const start = useCallback(() => {
    if (!SR || wanted.current) return;
    wanted.current = true;
    setError("");
    setListening(true);
    begin();
  }, [begin]);

  const stop = useCallback(() => {
    wanted.current = false;
    setListening(false);
    try {
      rec.current?.stop();
    } catch {
      // ignore
    }
  }, []);

  // Call when moving to the next question.
  const reset = useCallback(() => {
    wanted.current = false;
    const old = rec.current;
    rec.current = null;
    try {
      old?.abort();
    } catch {
      // ignore
    }
    saved.current = "";
    current.current = "";
    pending.current = "";
    setFinalText("");
    setInterimText("");
    setError("");
    setListening(false);
  }, []);

  useEffect(() => reset, [reset]);

  return { supported: !!SR, listening, finalText, interimText, error, start, stop, reset };
}
