/* AudioWorkletProcessor: downsamples mic audio to 16 kHz mono Int16 PCM + computes RMS energy. */
class Pcm16Processor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._buffer = [];
    this._chunkSize = 2560; // ~160 ms at 16 kHz
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) return true;
    const ch0 = input[0];
    const ratio = sampleRate / 16000;
    let sumSq = 0;
    for (let i = 0; i < ch0.length; i++) sumSq += ch0[i] * ch0[i];
    const rms = Math.sqrt(sumSq / ch0.length);

    if (ratio <= 1.01) {
      for (let i = 0; i < ch0.length; i++) {
        const s = Math.max(-1, Math.min(1, ch0[i]));
        this._buffer.push(s < 0 ? s * 0x8000 : s * 0x7fff);
      }
    } else {
      const outLen = Math.floor(ch0.length / ratio);
      for (let i = 0; i < outLen; i++) {
        const idx = Math.floor(i * ratio);
        const s = Math.max(-1, Math.min(1, ch0[idx]));
        this._buffer.push(s < 0 ? s * 0x8000 : s * 0x7fff);
      }
    }

    while (this._buffer.length >= this._chunkSize) {
      const slice = this._buffer.splice(0, this._chunkSize);
      const pcm = new Int16Array(slice);
      this.port.postMessage({ pcm: pcm.buffer, rms }, [pcm.buffer]);
    }
    return true;
  }
}

registerProcessor("pcm16-processor", Pcm16Processor);

