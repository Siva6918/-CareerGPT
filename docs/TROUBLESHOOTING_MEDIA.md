# CareerGPT — Camera & Microphone Troubleshooting

## Browser & Origin Requirements
- Use **Chrome** or **Microsoft Edge** on **`http://localhost:5173`** (or **HTTPS** in deployment).
- `AudioWorklet` (used for 16 kHz PCM audio capture) and `getUserMedia` are disabled by browsers on insecure `http://<ip>` origins other than `localhost` / `127.0.0.1`.

## "We can't see your camera" (`videoWidth === 0`)
1. **Close other apps** that hold the webcam (Zoom, Microsoft Teams, OBS, Windows Camera app).
2. **Check Windows Privacy**: `Settings > Privacy & security > Camera` -> ensure *Camera access* and *Let desktop apps/browser access your camera* are **On**.
3. **Switch camera**: Use the camera dropdown in the Interview setup Device Check.
4. **Reload the tab** (`Ctrl+R`) after closing conflicting apps, or click **Continue audio-only** to run the interview without video.

