/* 知弦实时基频检测 AudioWorklet：YIN（CMNDF）实现
 * 只在音频线程做轻量计算，结果通过 port 回传主线程。
 * 参考音由主线程振荡器播放，进入检测窗口前会显式关闭检测，避免把参考音当成用户声音。
 */
class ZhiXianPitchProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const opts = (options && options.processorOptions) || {};
    this.frameSize = opts.frameSize || 2048;
    this.hop = opts.hop || 2;          // 每 N 帧分析一次
    this.buffer = new Float32Array(this.frameSize);
    this.pos = 0;
    this.count = 0;
    this.enabled = true;
    this.port.onmessage = (event) => {
      const data = event.data || {};
      if (data.type === 'enable') this.enabled = !!data.value;
      if (data.type === 'config') {
        if (data.fmin) this.fmin = data.fmin;
        if (data.fmax) this.fmax = data.fmax;
      }
    };
    this.fmin = 65;
    this.fmax = 1100;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel) return true;
    for (let i = 0; i < channel.length; i++) {
      this.buffer[this.pos++] = channel[i];
      if (this.pos >= this.frameSize) {
        this.count += 1;
        if (this.count % this.hop === 0) this.analyze();
        this.pos = 0;
      }
    }
    return true;
  }

  analyze() {
    if (!this.enabled) return;
    const sr = sampleRate;
    const frame = this.buffer;
    let sum = 0;
    let peak = 0;
    for (let i = 0; i < frame.length; i++) {
      const v = frame[i];
      sum += v * v;
      const a = v < 0 ? -v : v;
      if (a > peak) peak = a;
    }
    const rms = Math.sqrt(sum / frame.length);
    if (rms < 0.006 || peak < 0.008) {
      this.port.postMessage({ hz: null, confidence: 0, rms, frameSeconds: frame.length / sr });
      return;
    }

    // 2:1 降采样，降低音频线程计算量
    const n = Math.floor(frame.length / 2);
    const x = new Float32Array(n);
    for (let i = 0; i < n; i++) x[i] = (frame[2 * i] + frame[2 * i + 1]) / 2;
    const sr2 = sr / 2;

    const tauMin = Math.max(2, Math.floor(sr2 / this.fmax));
    const tauMax = Math.min(Math.floor(sr2 / this.fmin), Math.floor(n / 2) - 1);
    const w = n - tauMax;
    if (tauMax <= tauMin + 2 || w < 32) {
      this.port.postMessage({ hz: null, confidence: 0, rms, frameSeconds: frame.length / sr });
      return;
    }

    const d = new Float32Array(tauMax + 1);
    for (let tau = 1; tau <= tauMax; tau++) {
      let acc = 0;
      for (let j = 0; j < w; j++) {
        const diff = x[j] - x[j + tau];
        acc += diff * diff;
      }
      d[tau] = acc;
    }

    let running = 0;
    let tau = -1;
    let best = 1;
    const cmnd = new Float32Array(tauMax + 1);
    cmnd[0] = 1;
    for (let t = 1; t <= tauMax; t++) {
      running += d[t];
      const v = running > 1e-12 ? (d[t] * t) / running : 1;
      cmnd[t] = v;
      if (t >= tauMin && tau < 0 && v < 0.15) tau = t;
      if (t >= tauMin && v < best) best = v;
    }
    if (tau < 0) {
      if (best > 0.6) {
        this.port.postMessage({ hz: null, confidence: Math.max(0, 1 - best), rms,
          frameSeconds: frame.length / sr });
        return;
      }
      tau = tauMin;
      for (let t = tauMin; t <= tauMax; t++) if (cmnd[t] === best) { tau = t; break; }
    }
    while (tau + 1 <= tauMax && cmnd[tau + 1] < cmnd[tau]) tau += 1;
    const a = cmnd[tau - 1] !== undefined ? cmnd[tau - 1] : cmnd[tau];
    const b = cmnd[tau];
    const c = cmnd[tau + 1] !== undefined ? cmnd[tau + 1] : cmnd[tau];
    const den = a - 2 * b + c;
    const shift = Math.abs(den) > 1e-12 ? Math.max(-0.5, Math.min(0.5, (0.5 * (a - c)) / den)) : 0;
    const hz = sr2 / (tau + shift);
    const confidence = Math.max(0, Math.min(1, 1 - b));
    if (!(hz >= this.fmin && hz <= this.fmax)) {
      this.port.postMessage({ hz: null, confidence, rms, frameSeconds: frame.length / sr });
      return;
    }
    this.port.postMessage({
      hz,
      confidence,
      rms,
      midi: 69 + 12 * Math.log2(hz / 440),
      frameSeconds: frame.length / sr,
    });
  }
}

registerProcessor('zx-pitch', ZhiXianPitchProcessor);
