import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

const InterviewMediaContext = createContext(null);

export function InterviewMediaProvider({ children }) {
  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const [stream, setStream] = useState(null);
  const [videoDevices, setVideoDevices] = useState([]);
  const [audioDevices, setAudioDevices] = useState([]);
  const [micLevel, setMicLevel] = useState(0);
  const [mediaError, setMediaError] = useState(null);
  const [cameraStuck, setCameraStuck] = useState(false);

  const stopAllMedia = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setStream(null);
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setMicLevel(0);
    setCameraStuck(false);
  }, []);

  const requestMedia = useCallback(
    async ({ mode = "video_audio", camId = "", micId = "" } = {}) => {
      setMediaError(null);
      setCameraStuck(false);
      stopAllMedia();
      if (mode === "text_only") return null;
      if (!navigator.mediaDevices?.getUserMedia) {
        setMediaError("Browser does not support camera/microphone capture. Switch to Text only.");
        return null;
      }
      try {
        const constraints = {
          audio: {
            ...(micId ? { deviceId: { exact: micId } } : {}),
            echoCancellation: true,
            noiseSuppression: true,
          },
          video:
            mode === "video_audio"
              ? {
                  ...(camId ? { deviceId: { exact: camId } } : {}),
                  width: { ideal: 640 },
                  height: { ideal: 480 },
                }
              : false,
        };
        const mediaStream = await navigator.mediaDevices.getUserMedia(constraints);
        streamRef.current = mediaStream;
        setStream(mediaStream);

        const devs = await navigator.mediaDevices.enumerateDevices();
        setVideoDevices(devs.filter((d) => d.kind === "videoinput"));
        setAudioDevices(devs.filter((d) => d.kind === "audioinput"));

        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx && mediaStream.getAudioTracks().length > 0) {
          const ctx = new AudioCtx();
          audioCtxRef.current = ctx;
          const src = ctx.createMediaStreamSource(mediaStream);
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
        return mediaStream;
      } catch (err) {
        const name = err?.name || "";
        if (name === "NotReadableError") {
          setMediaError("Camera or microphone is already in use by another app (NotReadableError).");
        } else {
          setMediaError("Camera or microphone permission was denied. You can continue in Audio only or Text only mode.");
        }
        return null;
      }
    },
    [stopAllMedia]
  );

  const attachVideoElement = useCallback(
    (videoEl) => {
      if (!videoEl || !stream) return undefined;
      if (videoEl.srcObject !== stream) {
        videoEl.srcObject = stream;
      }
      videoEl.play().catch((err) => {
        setMediaError(`Could not start video preview: ${err?.message || "play blocked"}`);
      });
      const timer = setTimeout(() => {
        if (videoEl && videoEl.videoWidth === 0) {
          setCameraStuck(true);
        } else {
          setCameraStuck(false);
        }
      }, 3000);
      return () => clearTimeout(timer);
    },
    [stream]
  );

  useEffect(() => {
    const onUnload = () => stopAllMedia();
    window.addEventListener("beforeunload", onUnload);
    return () => {
      window.removeEventListener("beforeunload", onUnload);
      stopAllMedia();
    };
  }, [stopAllMedia]);

  return (
    <InterviewMediaContext.Provider
      value={{
        stream,
        videoDevices,
        audioDevices,
        micLevel,
        mediaError,
        cameraStuck,
        requestMedia,
        stopAllMedia,
        attachVideoElement,
      }}
    >
      {children}
    </InterviewMediaContext.Provider>
  );
}

export function useInterviewMedia() {
  return useContext(InterviewMediaContext);
}

