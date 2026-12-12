/* AudioWorkletProcessor: linear-interpolation resampler to 16 kHz mono Int16 PCM + RMS & peak clipping detection. */
class Pcm16Processor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._buffer = [];
    this._chunkSize = 2560; // 160 ms at 16 kHz
    this._phase = 0;
    this._prevSample = 0;
    this._hasPrev = false;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) return true;
    const ch0 = input[0];
    const ratio = sampleRate / 16000;

    let sumSq = 0;
    let peak = 0;
    for (let i = 0; i < ch0.length; i++) {
      const s = ch0[i];
      sumSq += s * s;
      const a = Math.abs(s);
      if (a > peak) peak = a;
    }
    const rms = Math.sqrt(sumSq / ch0.length);

    if (Math.abs(ratio - 1.0) <= 0.005) {
      for (let i = 0; i < ch0.length; i++) {
        const s = Math.max(-1, Math.min(1, ch0[i]));
        this._buffer.push(s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7fff));
      }
    } else {
      // Continuous linear interpolation across process() boundaries so no samples are dropped.
      let pos = this._phase;
      while (pos < ch0.length) {
        let val;
        if (pos < 0) {
          const frac = pos + 1; // between _prevSample (-1) and ch0[0] (0)
          const p = this._hasPrev ? this._prevSample : ch0[0];
          val = p + (ch0[0] - p) * frac;
        } else {
          const i0 = Math.floor(pos);
          const i1 = i0 + 1;
          const frac = pos - i0;
          const s0 = ch0[i0];
          const s1 = i1 < ch0.length ? ch0[i1] : ch0[i0];
          val = s0 + (s1 - s0) * frac;
        }
        const clamped = Math.max(-1, Math.min(1, val));
        this._buffer.push(clamped < 0 ? Math.round(clamped * 0x8000) : Math.round(clamped * 0x7fff));
        pos += ratio;
      }
      this._phase = pos - ch0.length;
      this._prevSample = ch0[ch0.length - 1];
      this._hasPrev = true;
    }

    while (this._buffer.length >= this._chunkSize) {
      const slice = this._buffer.splice(0, this._chunkSize);
      const pcm = new Int16Array(slice);
      this.port.postMessage(
        { pcm: pcm.buffer, rms, peak, inputSampleRate: sampleRate },
        [pcm.buffer]
      );
    }
    return true;
  }
}

registerProcessor("pcm16-processor", Pcm16Processor);
