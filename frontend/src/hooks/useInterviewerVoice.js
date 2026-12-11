import { useCallback, useEffect, useRef, useState } from "react";
import { pickBestVoice, splitIntoSentences } from "../utils/interviewHelpers";

export function useInterviewerVoice() {
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  const [voices, setVoices] = useState([]);
  const [selectedURI, setSelectedURI] = useState("");
  const [muted, setMuted] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const cancelTokenRef = useRef(0);

  useEffect(() => {
    if (!supported) return undefined;
    const load = () => {
      const list = window.speechSynthesis.getVoices() || [];
      setVoices(list);
      if (list.length > 0 && !selectedURI) {
        const best = pickBestVoice(list);
        if (best) setSelectedURI(best.voiceURI);
      }
    };
    load();
    window.speechSynthesis.addEventListener?.("voiceschanged", load);
    return () => {
      window.speechSynthesis.removeEventListener?.("voiceschanged", load);
      window.speechSynthesis.cancel();
    };
  }, [supported, selectedURI]);

  const cancel = useCallback(() => {
    cancelTokenRef.current += 1;
    if (supported) window.speechSynthesis.cancel();
    setSpeaking(false);
  }, [supported]);

  const speak = useCallback(
    (text, onDone) => {
      if (!supported || muted || !text) {
        setSpeaking(false);
        onDone?.();
        return;
      }
      cancel();
      const myToken = cancelTokenRef.current;
      const sentences = splitIntoSentences(text);
      if (!sentences.length) {
        onDone?.();
        return;
      }
      const voice = voices.find((v) => v.voiceURI === selectedURI) || pickBestVoice(voices);
      setSpeaking(true);

      let idx = 0;
      const next = () => {
        if (cancelTokenRef.current !== myToken) return;
        if (idx >= sentences.length) {
          setSpeaking(false);
          onDone?.();
          return;
        }
        const utt = new SpeechSynthesisUtterance(sentences[idx]);
        if (voice) utt.voice = voice;
        utt.rate = 0.95;
        utt.onend = () => {
          idx += 1;
          next();
        };
        utt.onerror = () => {
          setSpeaking(false);
          onDone?.();
        };
        window.speechSynthesis.speak(utt);
      };
      next();
    },
    [supported, muted, voices, selectedURI, cancel]
  );

  const testVoice = useCallback(() => {
    speak("Hi, I am your CareerGPT interviewer. Whenever you are ready, we can begin.");
  }, [speak]);

  return {
    supported,
    voices,
    selectedURI,
    setSelectedURI,
    muted,
    setMuted,
    speaking,
    speak,
    cancel,
    testVoice,
  };
}

