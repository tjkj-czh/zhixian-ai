/* 知弦 · 声音实验室（阶段三）
 * 真实上传 / 实时 YIN 基频检测 / 人工自评与智能检测分离 / 会话隔离 / 参数交接
 * 依赖：voice-core.js（ZXCore）、app.js 暴露的 zxApi / zxUser / render / B / panel 等
 */
(function () {
  'use strict';
  const Core = window.ZXCore;
  const guard = Core.createSessionGuard();
  const L = {};
  window.ZXVoiceLab = L;

  // ------------------------------------------------------------------ 状态
  const S = {
    profiles: [], activeId: '', loaded: false, loading: false,
    error: '', notice: '',
    upload: { phase: 'idle', progress: 0, error: '', file: null, abort: null },
    manual: { low: 60, high: 67 },
    testMode: 'smart',
    smart: {
      active: false, phase: 'idle', note: 60, failStreak: 0, lastPassed: null,
      attempts: 0, results: [], message: '', live: null, startedAt: 0,
    },
    reco: null, recoTopic: '思乡', recoFor: '', recoError: '',
    compose: { busy: false, error: '', result: null },
  };
  let cfg = Object.assign({}, Core.DEFAULT_THRESHOLDS);
  let cfgLoaded = false;
  let audio = null;           // {ctx, stream, node, source, worklet}
  let rec = null;             // {state, stream, recorder, chunks, timer, seconds, cancelled}
  let lastUploadFile = null;
  let liveTimer = null;
  let recoSeq = 0;

  // ------------------------------------------------------------------ 工具
  const activeProfile = () => S.profiles.find((p) => p.id === S.activeId) || S.profiles[0] || null;
  const isMeasured = (p) => p && (p.measurement_source === 'uploaded_audio' || p.measurement_source === 'live_pitch_test');
  const sourceLabel = (p) => ({
    manual_assessment: '人工自评（非声学检测）',
    uploaded_audio: '上传音频分析',
    live_pitch_test: '实时音高检测',
  }[p && p.measurement_source] || '未知来源');
  const rerender = () => { if (typeof render === 'function') render(); };
  const needLogin = () => (typeof zxGuardNeedLogin === 'function' ? zxGuardNeedLogin() : !zxUser);

  function setError(msg) { S.error = msg || ''; }
  function staleCheck(epoch) { return epoch !== guard.epoch; }

  function loadCfg() {
    if (cfgLoaded) return;
    cfgLoaded = true;
    fetch('/api/v1/voice/config').then((r) => r.json()).then((d) => {
      cfg = Object.assign({}, cfg, {
        min_confidence: d.thresholds?.min_confidence ?? cfg.min_confidence,
        min_duration_seconds: d.thresholds?.min_duration_seconds ?? cfg.min_duration_seconds,
        deviation_tolerance_cents: d.thresholds?.deviation_tolerance_cents ?? cfg.deviation_tolerance_cents,
        max_deviation_cents: d.thresholds?.max_deviation_cents ?? cfg.max_deviation_cents,
        max_seconds: d.max_seconds ?? cfg.max_seconds,
        min_seconds: d.min_seconds ?? cfg.min_seconds,
        max_upload_mb: d.max_upload_mb ?? cfg.max_upload_mb,
        max_profiles: d.max_profiles ?? cfg.max_profiles,
      });
    }).catch(() => { /* 使用内置默认值，后端仍会二次校验 */ });
  }

  // ------------------------------------------------------------------ 会话
  L.epoch = () => guard.epoch;
  L.isStale = (e) => e && e.status === 499;

  L.onSessionChange = function (user) {
    guard.begin(user || null);
    disposeAudio();
    S.profiles = [];
    S.activeId = '';
    S.loaded = false;
    S.loading = false;
    S.error = '';
    S.upload = { phase: 'idle', progress: 0, error: '', file: null, abort: null };
    S.reco = null;
    S.recoFor = '';
    S.recoError = '';
    recoSeq += 1;
    S.smart = { active: false, phase: 'idle', note: 60, failStreak: 0, lastPassed: null,
      attempts: 0, results: [], message: '', live: null, startedAt: 0 };
    S.manual = { low: 60, high: 67 };
    try { localStorage.removeItem(Core.PROFILE_KEY); } catch (e) { /* ignore */ }
    if (!user) {
      Core.clearHandoff();
      try { if (localAudio && localAudio.url) URL.revokeObjectURL(localAudio.url); } catch (e) { /* ignore */ }
    }
    if (user) loadProfiles(true);
    rerender();
  };

  L.dispose = function () { disposeAudio(); stopRecording(true); };

  // ------------------------------------------------------------------ 画像读取
  async function loadProfiles(force) {
    if (!zxUser) return;
    if (S.loading) return;
    if (S.loaded && !force) return;
    const epoch = guard.epoch;
    S.loading = true;
    S.error = '';
    rerender();
    try {
      const d = await zxApi('/voice/profiles');
      if (staleCheck(epoch)) return;
      S.profiles = Array.isArray(d && d.profiles) ? d.profiles : [];
      let saved = '';
      try { saved = localStorage.getItem(Core.PROFILE_KEY) || ''; } catch (e) { /* ignore */ }
      S.activeId = S.profiles.find((p) => p.id === saved)?.id
        || S.profiles[0]?.id || '';
      S.loaded = true;
      if (S.activeId) { try { localStorage.setItem(Core.PROFILE_KEY, S.activeId); } catch (e) { /* ignore */ } }
    } catch (e) {
      if (staleCheck(epoch) || e.status === 499) return;
      S.error = e.message || '读取声音画像失败';
    } finally {
      if (!staleCheck(epoch)) { S.loading = false; rerender(); }
    }
  }

  function pickProfile(id) {
    S.activeId = id;
    try { localStorage.setItem(Core.PROFILE_KEY, id); } catch (e) { /* ignore */ }
    S.reco = null; S.recoFor = '';
    rerender();
  }

  async function deleteProfile(id) {
    const p = S.profiles.find((x) => x.id === id);
    dialog('删除声音画像', `<p>将删除「${esc(p ? p.name : '该画像')}」及其样本记录，删除后无法恢复。</p>
      <p><small>已生成的作品不受影响。</small></p><br>
      ${B('确认删除', 'lab-profile-delete-confirm:' + id, 'x', 'primary')} ${B('取消', 'close', 'x')}`);
  }

  async function deleteProfileConfirmed(id) {
    const epoch = guard.epoch;
    try {
      const d = await zxApi('/voice/profiles/' + encodeURIComponent(id), { method: 'DELETE' });
      if (staleCheck(epoch)) return;
      S.profiles = S.profiles.filter((x) => x.id !== id);
      if (S.activeId === id || !S.profiles.some((x) => x.id === S.activeId)) {
        S.activeId = S.profiles[0]?.id || '';
        try {
          if (S.activeId) localStorage.setItem(Core.PROFILE_KEY, S.activeId);
          else localStorage.removeItem(Core.PROFILE_KEY);
        } catch (e) { /* ignore */ }
      }
      S.reco = null; S.recoFor = '';
      try { const dlg = document.querySelector('#dialog'); if (dlg && dlg.open) dlg.close(); } catch (e) { /* ignore */ }
      const pending = d && d.files && d.files.pending_cleanup;
      toast(pending ? `画像已删除；${pending} 个文件已登记待清理` : '声音画像已删除');
      rerender();
    } catch (e) {
      if (e.status === 499) return;
      toast(e.message || '删除失败');
    }
  }

  // ------------------------------------------------------------------ 上传
  async function fileDuration(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const a = new Audio();
      a.preload = 'metadata';
      a.onloadedmetadata = () => { const d = a.duration; URL.revokeObjectURL(url); resolve(Number.isFinite(d) ? d : 0); };
      a.onerror = () => { URL.revokeObjectURL(url); reject(new Error('浏览器无法解码该音频')); };
      a.src = url;
    });
  }

  L.uploadVoice = async function (file) {
    if (!file || needLogin()) return;
    if (S.upload.phase === 'uploading' || S.upload.phase === 'analyzing') {
      toast('已有上传任务在进行中');
      return;
    }
    setError('');
    S.upload = { phase: 'validating', progress: 0, error: '', file, abort: null };
    rerender();

    const name = String(file.name || '');
    if (!/\.wav$/i.test(name)) {
      S.upload = { phase: 'error', progress: 0, error: '目前仅支持 WAV。可在音域测试里直接用网页录音，系统会自动转 WAV。', file, abort: null };
      rerender(); return;
    }
    if (file.size > cfg.max_upload_mb * 1024 * 1024) {
      S.upload = { phase: 'error', progress: 0, error: `文件超过 ${cfg.max_upload_mb}MB 上限，请截取 ${cfg.min_seconds}–${cfg.max_seconds} 秒片段。`, file, abort: null };
      rerender(); return;
    }
    let dur = 0;
    try { dur = await fileDuration(file); } catch (e) {
      S.upload = { phase: 'error', progress: 0, error: '浏览器无法解码该 WAV，请确认文件未损坏。', file, abort: null };
      rerender(); return;
    }
    if (dur && dur < cfg.min_seconds) {
      S.upload = { phase: 'error', progress: 0, error: `音频仅 ${dur.toFixed(1)} 秒，至少需要 ${cfg.min_seconds} 秒。`, file, abort: null };
      rerender(); return;
    }
    if (dur && dur > cfg.max_seconds) {
      S.upload = { phase: 'error', progress: 0, error: `音频 ${dur.toFixed(0)} 秒，超过 ${cfg.max_seconds} 秒上限。`, file, abort: null };
      rerender(); return;
    }

    lastUploadFile = file;
    const epoch = guard.epoch;
    const token = typeof zxToken === 'function' ? zxToken() : '';
    const fd = new FormData();
    fd.append('audio', file, file.name || 'voice.wav');
    fd.append('name', (file.name || '我的声色').replace(/\.[^.]+$/, ''));
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/v1/voice/upload', true);
    if (token) xhr.setRequestHeader('Authorization', 'Bearer ' + token);
    S.upload.phase = 'uploading';
    S.upload.abort = () => xhr.abort();
    xhr.upload.onprogress = (e) => {
      if (!staleCheck(epoch) && e.lengthComputable) {
        S.upload.progress = Math.round((e.loaded / e.total) * 100);
        const bar = document.querySelector('#labUploadProg');
        if (bar) bar.value = S.upload.progress; else rerender();
        if (S.upload.progress >= 100) { S.upload.phase = 'analyzing'; rerender(); }
      }
    };
    xhr.onerror = () => {
      if (staleCheck(epoch)) return;
      S.upload = { phase: 'error', progress: 0, error: '网络异常，上传未完成，可重试。', file, abort: null };
      rerender();
    };
    xhr.onabort = () => {
      if (staleCheck(epoch)) return;
      S.upload = { phase: 'idle', progress: 0, error: '', file: null, abort: null };
      toast('已取消上传');
      rerender();
    };
    xhr.onload = () => {
      if (staleCheck(epoch)) return;
      let d = null;
      try { d = JSON.parse(xhr.responseText); } catch (e) { /* ignore */ }
      if (xhr.status === 401) {
        S.upload = { phase: 'error', progress: 0, error: '登录已失效，请重新登录。', file, abort: null };
        if (typeof zxClearSession === 'function') zxClearSession();
        rerender(); return;
      }
      if (xhr.status >= 200 && xhr.status < 300 && d && d.profile) {
        S.profiles = [d.profile, ...S.profiles.filter((p) => p.id !== d.profile.id)];
        S.activeId = d.profile.id;
        try { localStorage.setItem(Core.PROFILE_KEY, d.profile.id); } catch (e) { /* ignore */ }
        S.upload = { phase: 'done', progress: 100, error: '', file: null, abort: null };
        S.loaded = true;
        toast('声音画像已建立：' + (d.profile.voice_type || '分析完成'));
        if (typeof setAudio === 'function') {
          try { setAudio(file); } catch (e) { /* ignore */ }
        }
        location.hash = 'report';
        rerender();
        return;
      }
      let msg = d && (d.detail || d.message);
      if (Array.isArray(msg)) msg = msg[0] && (msg[0].msg || msg[0].detail);
      S.upload = { phase: 'error', progress: 0, error: (typeof msg === 'string' && msg) || ('上传失败（' + xhr.status + '）'), file, abort: null };
      rerender();
    };
    xhr.send(fd);
    rerender();
  };

  function pickFile() {
    let f = document.querySelector('#labVoiceFile');
    if (!f) {
      f = document.createElement('input');
      f.type = 'file'; f.id = 'labVoiceFile'; f.accept = '.wav,audio/wav,audio/x-wav'; f.hidden = true;
      document.body.append(f);
      f.addEventListener('change', () => {
        const file = f.files && f.files[0];
        f.value = '';
        if (file) L.uploadVoice(file);
      });
    }
    f.click();
  }

  // ------------------------------------------------------------------ 录音
  function recSeconds() { return rec ? rec.seconds : 0; }

  async function startRecording() {
    if (needLogin()) return;
    if (rec && rec.state !== 'idle') { toast('录音正在进行'); return; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
      toast('当前浏览器不支持网页录音，请改用上传 WAV');
      return;
    }
    const epoch = guard.epoch;
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch (e) {
      toast('无法访问麦克风，请检查浏览器权限或改用上传');
      return;
    }
    if (staleCheck(epoch)) { stream.getTracks().forEach((t) => t.stop()); return; }

    const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : '';
    const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
    rec = { state: 'recording', stream, recorder, chunks: [], timer: null, seconds: 0, cancelled: false, epoch, mime };
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) rec.chunks.push(e.data); };
    recorder.onstop = onRecorderStop;
    recorder.start();
    rec.timer = setInterval(() => {
      if (!rec || rec.state !== 'recording') return;
      rec.seconds += 1;
      const el = document.querySelector('#labRecTime');
      if (el) el.textContent = rec.seconds + ' / ' + cfg.max_seconds + ' 秒';
      const bar = document.querySelector('#labRecBar');
      if (bar) bar.value = rec.seconds;
      if (rec.seconds >= cfg.max_seconds) {
        stopRecording(false, '已达到 ' + cfg.max_seconds + ' 秒上限，自动结束');
      }
    }, 1000);
    dialog('正在录音', `<p>请用舒适音量清唱或哼唱，不需要喊到极限音高。</p>
      <p><small>最长 ${cfg.max_seconds} 秒；录音仅用于本次声音分析，不用于训练或克隆。</small></p>
      <p><b id="labRecTime">0 / ${cfg.max_seconds} 秒</b></p>
      <progress id="labRecBar" max="${cfg.max_seconds}" value="0" style="width:100%"></progress><br><br>
      ${B('结束并分析', 'lab-rec-stop', 'check', 'primary')} ${B('取消录音', 'lab-rec-cancel', 'x')}`);
    rerender();
  }

  function stopRecording(cancel, message) {
    if (!rec || rec.state !== 'recording') return;
    rec.cancelled = !!cancel;
    rec.state = 'stopping';
    if (rec.timer) clearInterval(rec.timer);
    try { rec.recorder.stop(); } catch (e) { releaseRecStream(); }
    if (message) toast(message);
    try { const dlg = document.querySelector('#dialog'); if (dlg && dlg.open) dlg.close(); } catch (e) { /* ignore */ }
  }

  function releaseRecStream() {
    if (rec && rec.stream) rec.stream.getTracks().forEach((t) => { try { t.stop(); } catch (e) { /* ignore */ } });
  }

  async function onRecorderStop() {
    if (!rec) return;
    const finished = rec;
    releaseRecStream();
    const epoch = finished.epoch;
    const cancelled = finished.cancelled;
    const seconds = finished.seconds;
    const blob = new Blob(finished.chunks, { type: finished.mime || 'audio/webm' });
    rec = null;
    if (cancelled) { toast('已取消录音，未上传'); rerender(); return; }
    if (staleCheck(epoch)) return;
    if (seconds < cfg.min_seconds || blob.size < 2048) {
      toast(`录音仅 ${seconds} 秒，至少需要 ${cfg.min_seconds} 秒`);
      rerender(); return;
    }
    S.upload = { phase: 'analyzing', progress: 0, error: '', file: null, abort: null };
    rerender();
    let wav;
    try { wav = await zxToWav(blob); } catch (e) {
      S.upload = { phase: 'error', progress: 0, error: '录音转码失败，请改用上传 WAV 文件。', file: null, abort: null };
      rerender(); return;
    }
    if (staleCheck(epoch)) return;
    const stamp = new Date().toTimeString().slice(0, 8).replace(/:/g, '');
    L.uploadVoice(new File([wav], '录音-' + stamp + '.wav', { type: 'audio/wav' }));
  }

  // ------------------------------------------------------------------ 实时基频
  function disposeAudio() {
    if (liveTimer) { clearTimeout(liveTimer); liveTimer = null; }
    if (audio) {
      try { audio.worklet && audio.worklet.disconnect(); } catch (e) { /* ignore */ }
      try { audio.source && audio.source.disconnect(); } catch (e) { /* ignore */ }
      try { audio.stream && audio.stream.getTracks().forEach((t) => t.stop()); } catch (e) { /* ignore */ }
      try { audio.ctx && audio.ctx.close(); } catch (e) { /* ignore */ }
    }
    audio = null;
    if (S.smart.active) S.smart.active = false;
  }

  async function ensureMic() {
    if (audio && audio.ctx && audio.ctx.state !== 'closed') return audio;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) throw new Error('当前浏览器不支持 Web Audio');
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error('当前浏览器不支持麦克风');
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
    const ctx = new Ctx();
    await ctx.resume();
    const source = ctx.createMediaStreamSource(stream);
    let node = null;
    let usingWorklet = false;
    if (ctx.audioWorklet && window.AudioWorkletNode) {
      try {
        await ctx.audioWorklet.addModule('/worklets/pitch-processor.js');
        node = new AudioWorkletNode(ctx, 'zx-pitch', {
          numberOfInputs: 1, numberOfOutputs: 0,
          processorOptions: { frameSize: 2048, hop: 2 },
        });
        node.port.onmessage = (e) => onPitchFrame(e.data, ctx.sampleRate);
        source.connect(node);
        usingWorklet = true;
      } catch (e) { node = null; }
    }
    if (!node) {
      node = ctx.createScriptProcessor(2048, 1, 1);
      const analyser = createJsPitchAnalyser(node, ctx.sampleRate);
      node.onaudioprocess = (ev) => analyser(ev.inputBuffer.getChannelData(0));
      const mute = ctx.createGain();
      mute.gain.value = 0;
      source.connect(node);
      node.connect(mute);
      mute.connect(ctx.destination);
    }
    audio = { ctx, stream, source, node, usingWorklet };
    return audio;
  }

  function createJsPitchAnalyser(node, sampleRate) {
    let buf = new Float32Array(2048);
    let pos = 0;
    return function (chunk) {
      for (let i = 0; i < chunk.length; i++) {
        buf[pos++] = chunk[i];
        if (pos >= buf.length) {
          const copy = buf.slice(0);
          buf = new Float32Array(2048); pos = 0;
          const f = yinFrame(copy, sampleRate);
          if (S.smart.listening) onPitchFrame({
            hz: f.hz, confidence: f.confidence, rms: f.rms,
            midi: f.hz ? 69 + 12 * Math.log2(f.hz / 440) : null,
            frameSeconds: 2048 / sampleRate,
          }, sampleRate);
        }
      }
    };
  }

  function yinFrame(frame, sampleRate) {
    let peak = 0;
    for (let i = 0; i < frame.length; i++) peak = Math.max(peak, Math.abs(frame[i]));
    let sum = 0;
    for (let i = 0; i < frame.length; i++) sum += frame[i] * frame[i];
    const rms = Math.sqrt(sum / frame.length);
    if (rms < 0.006) return { hz: null, confidence: 0, rms };
    const n = frame.length;
    const fmin = 65, fmax = 1100;
    const tauMin = Math.max(2, Math.floor(sampleRate / fmax));
    const tauMax = Math.min(Math.floor(sampleRate / fmin), Math.floor(n / 2) - 1);
    const w = n - tauMax;
    const d = new Float32Array(tauMax + 1);
    for (let tau = 1; tau <= tauMax; tau++) {
      let acc = 0;
      for (let j = 0; j < w; j++) {
        const diff = frame[j] - frame[j + tau];
        acc += diff * diff;
      }
      d[tau] = acc;
    }
    let running = 0;
    const cmnd = new Float32Array(tauMax + 1);
    cmnd[0] = 1;
    let bestTau = -1;
    for (let tau = 1; tau <= tauMax; tau++) {
      running += d[tau];
      cmnd[tau] = running > 1e-12 ? d[tau] * tau / running : 1;
      if (tau >= tauMin && bestTau < 0 && cmnd[tau] < 0.15) bestTau = tau;
    }
    if (bestTau < 0) {
      let min = 1;
      for (let tau = tauMin; tau <= tauMax; tau++) if (cmnd[tau] < min) { min = cmnd[tau]; bestTau = tau; }
      if (bestTau < 0 || min > 0.6) return { hz: null, confidence: 0, rms };
    }
    while (bestTau + 1 <= tauMax && cmnd[bestTau + 1] < cmnd[bestTau]) bestTau += 1;
    const a = cmnd[bestTau - 1] ?? cmnd[bestTau];
    const b = cmnd[bestTau];
    const c = cmnd[bestTau + 1] ?? cmnd[bestTau];
    const den = a - 2 * b + c;
    const shift = Math.abs(den) > 1e-12 ? Math.max(-0.5, Math.min(0.5, 0.5 * (a - c) / den)) : 0;
    const hz = sampleRate / (bestTau + shift);
    const confidence = Math.max(0, Math.min(1, 1 - b));
    if (!(hz >= fmin && hz <= fmax)) return { hz: null, confidence, rms };
    return { hz, confidence, rms };
  }

  function onPitchFrame(f, sampleRate) {
    if (!S.smart.active) return;
    const s = S.smart;
    if (!s.listening) return;
    const conf = Number(f.confidence) || 0;
    const midi = Number.isFinite(f.midi) ? f.midi : (f.hz ? Core.hzToMidi(f.hz) : null);
    s.live = { hz: f.hz, midi, confidence: conf, rms: f.rms };
    if (midi && conf >= cfg.min_confidence) {
      s.frames.push({ midi, confidence: conf, frameSeconds: f.frameSeconds || 0.04 });
    }
    updateLiveUI();
  }

  function updateLiveUI() {
    const s = S.smart;
    const el = document.querySelector('#labLive');
    if (!el) return;
    if (!s.live) { el.innerHTML = '<span class="muted">等待发声…</span>'; return; }
    const target = s.note;
    const cents = s.live.midi ? Core.centsOff(s.live.midi, target) : null;
    el.innerHTML = `<div class="grid3">
      <div class="metric-card"><small>实时音高</small><div class="metric">${s.live.midi ? Core.noteName(s.live.midi) : '—'}</div></div>
      <div class="metric-card"><small>频率</small><div class="metric">${s.live.hz ? s.live.hz.toFixed(1) + ' Hz' : '—'}</div></div>
      <div class="metric-card"><small>音准偏差</small><div class="metric">${cents === null ? '—' : (cents > 0 ? '+' : '') + cents.toFixed(0) + ' 音分'}</div></div>
    </div>`;
  }

  function playReference(midi, ms) {
    return new Promise((resolve) => {
      const ctx = audio.ctx;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = Core.midiToHz(midi);
      const now = ctx.currentTime;
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.12, now + 0.04);
      gain.gain.setValueAtTime(0.12, now + ms / 1000 - 0.08);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + ms / 1000);
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(now); osc.stop(now + ms / 1000 + 0.02);
      osc.onended = () => { try { gain.disconnect(); } catch (e) { /* ignore */ } resolve(); };
    });
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function startSmart() {
    if (needLogin()) return;
    if (S.smart.active) return;
    setError('');
    try { await ensureMic(); } catch (e) {
      setError(e.message || '无法访问麦克风'); rerender(); return;
    }
    const s = S.smart;
    s.active = true; s.phase = 'reference'; s.note = 60; s.failStreak = 0;
    s.lastPassed = null; s.attempts = 0; s.results = []; s.frames = [];
    s.message = '先听参考音，再跟唱；系统只在你发声时检测。';
    s.startedAt = Date.now();
    rerender();
    runAttempt();
  }

  async function runAttempt() {
    const s = S.smart;
    if (!s.active) return;
    const epoch = guard.epoch;
    s.phase = 'reference'; s.listening = false; s.live = null; s.frames = [];
    s.message = '正在播放参考音 ' + Core.noteName(s.note) + '，请先听';
    rerender();
    try { await playReference(s.note, 1100); } catch (e) { /* ignore */ }
    if (!s.active || staleCheck(epoch)) return;
    s.phase = 'listening'; s.listening = true;
    s.message = '请跟唱 ' + Core.noteName(s.note) + '，保持约 ' + Math.max(2, Math.ceil(cfg.min_duration_seconds) + 1) + ' 秒';
    rerender();
    const windowMs = 3000;
    liveTimer = setTimeout(() => finishAttempt(epoch), windowMs);
  }

  function finishAttempt(epoch) {
    const s = S.smart;
    if (!s.active || staleCheck(epoch)) return;
    s.listening = false;
    const summary = Core.summarizeAttempt(s.frames, s.note, cfg);
    const result = Object.assign({ target: s.note, target_note: Core.noteName(s.note) }, summary);
    s.results.push(result);
    s.attempts += 1;
    const next = Core.nextTarget({
      phase: s.dir || 'up', note: s.note, pass: summary.pass, failStreak: s.failStreak,
      lastPassed: s.lastPassed, attempts: s.attempts - 1, maxAttempts: 24,
    });
    s.failStreak = next.failStreak ?? 0;
    s.lastPassed = next.lastPassed ?? s.lastPassed;
    if (next.done) {
      s.phase = 'done'; s.active = false;
      disposeAudio();
      s.message = next.reason === 'attempts'
        ? '已达到本次测试的最大次数，可提交结果。'
        : '测试结束。若感到不适请立即停止，不要勉强挑战极限音区。';
      rerender();
      return;
    }
    if (next.phase === 'down' && (s.dir || 'up') === 'up' && next.reason === 'switch-down') {
      s.message = '高音区已到当前能力边界，转为向下探索低音区。';
    }
    s.dir = next.phase;
    s.phase = next.phase;
    s.note = next.note;
    rerender();
    setTimeout(() => { if (s.active) runAttempt(); }, 500);
  }

  function stopSmart(cancel) {
    const s = S.smart;
    s.active = false; s.listening = false; s.phase = cancel ? 'idle' : 'done';
    if (liveTimer) { clearTimeout(liveTimer); liveTimer = null; }
    disposeAudio();
    s.message = cancel ? '已停止检测，未提交任何结果。' : s.message;
    rerender();
  }

  async function submitSmart() {
    const s = S.smart;
    const hits = s.results
      .filter((r) => Number.isFinite(r.midi) && r.confidence > 0)
      .map((r) => ({
        midi: r.midi,
        confidence: r.confidence,
        duration: Math.max(0, Math.min(30, r.duration)),
        deviation_cents: Number.isFinite(r.deviation_cents) ? Math.max(-400, Math.min(400, r.deviation_cents)) : null,
      }));
    if (hits.length < 2) { setError('至少完成 2 个有效音高的检测再提交。'); rerender(); return; }
    await submitRange({ mode: 'live_pitch_test', hits, engine_version: 'zx-worklet-yin-1.0.0',
      name: '智能音域检测' });
  }

  async function submitManual() {
    const lo = Math.min(S.manual.low, S.manual.high);
    const hi = Math.max(S.manual.low, S.manual.high);
    await submitRange({ mode: 'manual_assessment', notes: [lo, hi], name: '人工自播音域' });
  }

  async function submitRange(payload) {
    if (needLogin()) return;
    if (S.upload.phase === 'uploading' || S.upload.phase === 'analyzing') {
      setError('已有音频任务进行中，请稍候'); rerender(); return;
    }
    const epoch = guard.epoch;
    setError('');
    S.upload = { phase: 'analyzing', progress: 0, error: '', file: null, abort: null };
    rerender();
    try {
      const d = await zxApi('/voice/range-test', { method: 'POST', body: payload });
      if (staleCheck(epoch)) return;
      const p = d && d.profile;
      if (!p) throw new Error('后端未返回声音画像');
      S.profiles = [p, ...S.profiles.filter((x) => x.id !== p.id)];
      S.activeId = p.id;
      try { localStorage.setItem(Core.PROFILE_KEY, p.id); } catch (e) { /* ignore */ }
      S.loaded = true;
      S.upload = { phase: 'idle', progress: 0, error: '', file: null, abort: null };
      toast('声音画像已保存（' + sourceLabel(p) + '）');
      location.hash = 'report';
      rerender();
    } catch (e) {
      if (e.status === 499) return;
      S.upload = { phase: 'error', progress: 0, error: e.message || '提交失败', file: null, abort: null };
      rerender();
    }
  }

  // ------------------------------------------------------------------ 推荐
  async function loadReco(force) {
    const p = activeProfile();
    if (!p || !zxUser) return;
    if (!force && S.reco && S.recoFor === p.id + ':' + S.recoTopic) return;
    const epoch = guard.epoch;
    const seq = ++recoSeq;
    const key = p.id + ':' + S.recoTopic;
    S.recoError = '';
    // 占位：renderRecommend 在 S.reco 为空时会重新排程 loadReco；若不占位，
    // 本次请求前的 rerender 会触发无限重排，recoSeq 互相作废，页面永久停在
    // 「正在计算推荐」。失败分支必须清空，否则错误状态无法恢复。
    S.recoFor = key;
    rerender();
    try {
      const q = '/voice/profiles/' + encodeURIComponent(p.id) + '/recommend?topic='
        + encodeURIComponent(S.recoTopic || '思乡');
      const d = await zxApi(q);
      if (staleCheck(epoch) || seq !== recoSeq) { S.recoFor = ''; return; }
      S.reco = d;
      S.recoFor = key;
    } catch (e) {
      if (e.status === 499 || seq !== recoSeq) { S.recoFor = ''; return; }
      S.recoError = e.message || '推荐计算失败';
      S.reco = null;
      S.recoFor = '';
    }
    rerender();
  }

  async function goCreate() {
    const p = activeProfile();
    if (!p || !S.reco) { toast('请先获取推荐结果'); return; }
    try {
      const h = Core.buildHandoff(S.reco, p, S.recoTopic);
      Core.saveHandoff(h);
      location.hash = 'create';
      toast('已带上声音参数，创作页将按你的音域约束');
    } catch (e) { toast(e.message); }
  }

  async function composeWithHandoff() {
    if (!zxUser) return;
    const h = Core.loadHandoff();
    if (!h) { setError('尚未从推荐页带入声音参数'); return; }
    if (S.compose.busy) return;
    S.compose = { busy: true, error: '', result: null };
    rerender();
    try {
      const body = {
        topic: (state && state.theme) || h.topic,
        clues: (state && state.story) || '',
        style: h.recommended_style, bpm: h.bpm, key: h.key, mode: h.mode,
        voice_profile_id: h.voice_profile_id, profile_version: h.profile_version,
        min_midi: h.min_midi, max_midi: h.max_midi, comfortable_range: h.comfortable_range,
      };
      const d = await zxApi('/projects/compose', { method: 'POST', body });
      S.compose = { busy: false, error: '', result: d };
      toast('已按声音画像生成创作方案');
      location.hash = 'plan';
      rerender();
    } catch (e) {
      if (e.status === 499) return;
      S.compose = { busy: false, error: e.message || '生成失败', result: null };
      rerender();
    }
  }

  // ------------------------------------------------------------------ 渲染：声音页
  function profileRows() {
    const p = activeProfile();
    if (!p) return '';
    return S.profiles.map((x) => {
      const active = x.id === p.id;
      const span = Math.round((Number(x.max_midi) - Number(x.min_midi)) * 10) / 10;
      return `<div class="row between lab-profile-row">
        <span><b>${esc(x.name || '未命名')}</b> · ${esc(x.voice_type || '—')} · ${Core.noteName(x.min_midi)}–${Core.noteName(x.max_midi)}（${span} 半音）· ${esc(sourceLabel(x))}</span>
        <span>${active ? '<b>当前使用</b>' : B('设为当前', 'lab-profile-pick:' + x.id, 'check')}
        ${B('删除', 'lab-profile-delete:' + x.id, 'x')}</span></div>`;
    }).join('');
  }

  L.renderVoice = function () {
    loadCfg();
    if (zxUser && !S.loaded && !S.loading) setTimeout(() => loadProfiles(), 0);
    const p = activeProfile();
    const up = S.upload;
    const status = up.phase === 'uploading'
      ? `<div class="notice">正在上传 ${up.progress}%<progress id="labUploadProg" max="100" value="${up.progress}" style="width:100%"></progress></div>`
      : up.phase === 'analyzing'
        ? '<div class="notice">正在解析音频并做真实基频分析，请稍候…</div>'
        : up.error ? `<div class="notice">${esc(up.error)} ${B('重试', 'lab-upload-retry', 'check')} ${B('取消', 'lab-upload-cancel', 'x')}</div>`
          : S.error ? `<div class="notice">${esc(S.error)}</div>` : '';

    const opts = [
      ['test', 'wave', '在线音域测试', '人工自评或开启实时检测；系统只在你发声时判断，不会把参考音当成你的声音。', '开始测试', 'go:test'],
      ['upload', 'upload', '上传声音样本', `WAV · ${cfg.min_seconds}–${cfg.max_seconds} 秒 · 不超过 ${cfg.max_upload_mb}MB。上传后由后端做真实声学分析。`, '选择音频', 'lab-upload'],
      ['record', 'mic', '实时录音', `浏览器内录一段清唱，自动转 WAV 后分析；最长 ${cfg.max_seconds} 秒，可随时取消。`, '开始录音', 'lab-record'],
    ];
    return `<section class="zx-voice-intro"><div class="zx-voice-copy"><span class="zx-kicker">听音阁 · VOICE LAB</span>
      <h1>声音测评</h1><p>听见你的声音，找到属于你的旋律。</p>
      <small>从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。</small></div>
      <div class="zx-voice-orbit">${I('mic')}<div>${v2wave(64, 4)}</div></div></section>
      <div class="zx-voice-options">${opts.map(([a, i, t, d, b, act], n) => `<section class="panel zx-voice-option">
        <span class="zx-voice-index">0${n + 1}</span><div class="zx-voice-icon">${I(i)}</div>
        <h2>${t}</h2><p>${d}</p>${B(b, act, i, 'primary')}</section>`).join('')}</div>
      ${status}
      <div class="zx-voice-bottom"><section class="panel zx-sample">
        <div class="row between"><h2>我的声音画像</h2><small>${S.profiles.length ? '共 ' + S.profiles.length + ' / ' + cfg.max_profiles + ' 份' : '尚未建立'}</small></div>
        ${p ? `<div class="stack">${profileRows()}</div>` : `<div class="upload" id="drop">${I('upload')}
          <h3>拖拽 WAV 音频到这里，或选择文件</h3>
          <small>仅支持 WAV · ${cfg.min_seconds}–${cfg.max_seconds} 秒 · 建议安静环境下的单声部清唱</small><br>
          ${B('选择音频', 'lab-upload', 'plus')}<div id="audioPreview"></div></div>`}
      </section><section class="panel zx-voice-next"><div class="zx-voice-icon">${I('wave')}</div>
        <h2>你的声音，值得被听懂</h2><p>完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。</p>
        ${B('查看声音报告', 'go:report', 'arrow', 'primary')}${B('探索推荐歌曲', 'go:recommend', 'music')}
        <small>声音画像只用于创作适配，不会用于模型训练或声音克隆。</small></section></div>`;
  };

  // ------------------------------------------------------------------ 渲染：音域测试
  function smartPanel() {
    const s = S.smart;
    const results = s.results.slice(-8).reverse().map((r) => `<div class="row between">
      <span>${esc(r.target_note)} · 实测 ${r.midi ? Core.noteName(r.midi) : '无效'}</span>
      <span>${r.deviation_cents === null ? '—' : (r.deviation_cents > 0 ? '+' : '') + r.deviation_cents + ' 音分'} · ${r.duration}s · ${Math.round(r.confidence * 100)}%</span>
      <b style="color:${r.pass ? '#1f8a70' : '#b4534b'}">${r.pass ? '达到' : '未达到'}</b></div>`).join('');
    return `<section class="panel"><h2>智能检测 · 实时基频</h2>
      <p class="muted">参考音与麦克风检测分阶段进行：播放参考音时不计入你的发声。测试按半音逐步调整，不固定 C3–G4。</p>
      <div class="test-card"><div class="metric" style="font-size:56px">${s.active || s.results.length ? Core.noteName(s.note) : '—'}</div>
        <p>${esc(s.message || '点击开始后，先听参考音，再跟唱 2–3 秒。')}</p>
        <div id="labLive">${s.live ? '' : '<span class="muted">等待发声…</span>'}</div><br>
        ${s.active ? B('停止检测', 'lab-smart-stop', 'x') : B('开始智能检测', 'lab-smart-start', 'mic', 'primary')}
        ${s.results.length >= 2 && !s.active ? B('提交检测结果', 'lab-smart-submit', 'check', 'primary') : ''}
        ${s.results.length ? B('清空结果', 'lab-smart-reset', 'x') : ''}
      </div>
      ${results ? `<h3 style="margin-top:16px">本次记录（最近 8 个）</h3>${results}` : ''}
      <div class="notice">未达到不等于唱错：可能是音量不足、环境噪声或超出当前舒适音区。不要勉强挑战过高或过低音。</div>
    </section>`;
  }

  function manualPanel() {
    const lo = Math.min(S.manual.low, S.manual.high);
    const hi = Math.max(S.manual.low, S.manual.high);
    const span = hi - lo;
    return `<section class="panel"><h2>人工自评 · 仅记录你选择的音高</h2>
      <p class="muted">拖动选择你<b>能稳定唱出</b>的最低与最高音。人工自评不会产生明亮度、音准、稳定性等声学指标。</p>
      <label>最低音：<b>${Core.noteName(lo)}</b></label>
      <input type="range" min="40" max="84" value="${S.manual.low}" data-lab="manual-low" aria-label="最低音">
      <label>最高音：<b>${Core.noteName(hi)}</b></label>
      <input type="range" min="40" max="84" value="${S.manual.high}" data-lab="manual-high" aria-label="最高音">
      <p>自报音域：<b>${Core.noteName(lo)} – ${Core.noteName(hi)}</b>（${span} 半音）</p>
      ${B('保存人工自评', 'lab-manual-submit', 'check', 'primary')}
      <div class="notice">来源：人工自评。报告会明确标注“非声学检测”，不会冒充真实测量结果。</div>
    </section>`;
  }

  L.renderTest = function () {
    loadCfg();
    const mode = S.testMode || 'smart';
    return banner('引导式音域测试', '先热身，再跟随参考音轻声演唱；不需要勉强达到极限音高。')
      + `<div class="tabs">${[['smart', '智能检测 · 实时基频'], ['manual', '人工自评 · 记录音高']]
        .map(([k, t]) => `<button class="${mode === k ? 'selected' : ''}" data-action="lab-test-mode:${k}">${t}</button>`).join('')}</div>`
      + (mode === 'manual' ? manualPanel() : smartPanel())
      + `<div class="grid2" style="margin-top:16px">${panel('音频标准', `<p>时长 ${cfg.min_seconds}–${cfg.max_seconds} 秒 · 单声道优先 · WAV</p>
        <p>智能检测阈值：置信度 ≥ ${Math.round(cfg.min_confidence * 100)}%，有效发声 ≥ ${cfg.min_duration_seconds}s，音准容差 ±${cfg.deviation_tolerance_cents} 音分。</p>
        <p class="muted">阈值由后端 /voice/config 下发，与提交校验一致。</p>`)}
        ${panel('录音', `<p>也可以直接录一段清唱，由后端做真实音高检测。</p>
        ${B('开始录音', 'lab-record', 'mic', 'primary')}${B('上传 WAV', 'lab-upload', 'upload')}
        ${S.upload.error ? `<div class="notice">${esc(S.upload.error)}</div>` : ''}
        ${S.upload.phase === 'analyzing' ? '<div class="notice">正在分析录音…</div>' : ''}`)}</div>`;
  };

  // ------------------------------------------------------------------ 渲染：报告
  L.renderReport = function () {
    loadCfg();
    if (zxUser && !S.loaded && !S.loading) setTimeout(() => loadProfiles(), 0);
    const p = activeProfile();
    if (!p) {
      return banner('个人声音分析报告', '发现声音优势 · 找到适合自己的音乐方向')
        + panel('还没有声音画像', `<p>先完成一次音域测试，或上传一段清唱，系统会生成真实的声音画像。</p><br>
          ${B('开始音域测试', 'go:test', 'wave', 'primary')} ${B('上传声音样本', 'lab-upload', 'upload')}
          ${S.error ? `<div class="notice">${esc(S.error)}</div>` : ''}`);
    }
    const f = p.features || {};
    const cr = f.comfortable_range || null;
    const measured = isMeasured(p);
    const dev = f.pitch_deviation && Number.isFinite(Number(f.pitch_deviation.mean_cents))
      ? f.pitch_deviation.mean_cents + ' 音分（' + f.pitch_deviation.segments + ' 段）' : null;
    const rows = [
      ['有效音域', `${Core.noteName(p.min_midi)} – ${Core.noteName(p.max_midi)}（${Math.round((p.max_midi - p.min_midi) * 10) / 10} 半音）`],
      ['舒适音区', cr ? `${cr.min_note} – ${cr.max_note}` : '尚未测量'],
      ['音区位置', p.voice_type || '尚未测量'],
      ['明亮度', Core.formatPercent(f.brightness)],
      ['段内音准偏差', dev || '尚未测量'],
      ['目标音准稳定性', Core.formatPercent(f.target_stability)],
      ['分析可靠性', Core.formatPercent(f.analysis_reliability)],
      ['有效发声比例', Core.formatPercent(f.voiced_ratio)],
      ['音频质量', f.audio_quality && f.audio_quality.grade ? ({
        good: '良好', fair: '一般', poor: '较差' }[f.audio_quality.grade] || f.audio_quality.grade) : (f.audio_quality?.kind === 'self_reported' ? '人工自评，无音频' : '尚未测量')],
      ['测评来源', sourceLabel(p)],
      ['算法版本', p.algorithm_version || '未使用声学算法'],
      ['测评时间', p.assessed_at ? new Date(p.assessed_at).toLocaleString('zh-CN') : '—'],
    ];
    const metrics = rows.map(([k, v]) => `<div class="row between" style="padding:9px 0;border-bottom:1px solid #e4eff2">
      <span>${k}</span><b>${esc(String(v))}</b></div>`).join('');
    const others = S.profiles.filter((x) => x.id !== p.id);
    const switcher = others.length ? `<div class="row">${others.map((x) => B(esc(x.name), 'lab-profile-pick:' + x.id, 'check')).join('')}</div>` : '';
    const smart = measured && p.measurement_source === 'live_pitch_test';
    return banner('个人声音分析报告', '发现声音优势 · 找到适合自己的音乐方向')
      + notice(measured ? '报告来自后端对当前声音画像的真实分析；未测量字段显示“尚未测量”。'
        : '当前为人工自评：只记录你选择的音高，未进行任何声学检测。')
      + `<div class="grid2">${panel('声音画像 · ' + esc(p.name), `<div class="grid3">
          <div class="metric-card"><small>音区位置</small><div class="metric">${esc(p.voice_type || '—')}</div></div>
          <div class="metric-card"><small>有效音域</small><div class="metric">${Core.noteName(p.min_midi)} – ${Core.noteName(p.max_midi)}</div></div>
          <div class="metric-card"><small>舒适音区</small><div class="metric">${cr ? cr.min_note + ' – ' + cr.max_note : '尚未测量'}</div></div>
        </div><h3 style="margin-top:20px">测量明细</h3>${metrics}
        <p class="muted">音区位置只描述音高范围，不代表性别或专业声部。</p>`)}
        ${panel('演唱能力评估', `${smart ? `<p>目标音准稳定性来自本次智能检测：${Core.formatPercent(f.target_stability)}。</p>` : '<p>自由演唱没有目标音高，因此不生成音准准确度评分。</p>'}
        <div class="notice">以上指标仅用于创作适配，不是声乐评级，也不代表生理条件。</div>
        ${B('查看适合演唱的歌曲', 'go:recommend', 'music', 'primary')} ${B('重新测试', 'go:test', 'wave')} ${B('上传新样本', 'lab-upload', 'upload')}`)}</div>
      ${switcher}`;
  };

  // ------------------------------------------------------------------ 渲染：推荐
  L.renderRecommend = function () {
    loadCfg();
    if (zxUser && !S.loaded && !S.loading) setTimeout(() => loadProfiles(), 0);
    const p = activeProfile();
    if (!p) {
      return banner('寻音 · 找到你的知音', '结合音域、舒适音区、音乐偏好进行匹配。')
        + panel('还没有声音画像', `<p>推荐需要一份真实的声音画像作为依据。</p><br>
          ${B('开始音域测试', 'go:test', 'wave', 'primary')} ${B('上传声音样本', 'lab-upload', 'upload')}`);
    }
    const topics = ['思乡', '爱情', '风景', '战争', '悲壮', '赞美'];
    if (!S.reco && !S.recoError) {
      if (S.recoFor !== p.id + ':' + S.recoTopic) setTimeout(() => loadReco(), 0);
      return banner('寻音 · 找到你的知音', '结合音域、舒适音区、音乐偏好进行匹配。')
        + panel('正在计算推荐', `<p>正在按「${esc(p.name)}」的音域与题材偏好计算规则适配。</p>`);
    }
    if (S.recoError) {
      return banner('寻音 · 找到你的知音', '结合音域、舒适音区、音乐偏好进行匹配。')
        + panel('推荐暂不可用', `<div class="notice">${esc(S.recoError)}</div>${B('重新加载', 'lab-reco-reload', 'arrow', 'primary')}`);
    }
    const d = S.reco;
    const vs = d.voice_summary || {};
    const key = d.key_suggestion || {};
    const recs = (d.recommendations || []).map((r) => `<div style="padding:10px 0;border-bottom:1px solid #e4eff2">
      <div class="row between"><span><b>${esc(r.style)}</b> · ${esc(r.mood || '')} · ${r.bpm} BPM</span>
        <b>规则适配 ${Math.round((r.rule_fit_score || 0) * 100)}</b></div>
      <p class="muted">${esc(r.description || '')}</p>
      <ul class="muted" style="margin:6px 0 0 18px">${(r.basis || []).map((b) => `<li>${esc(b)}</li>`).join('')}</ul></div>`).join('');
    return banner('寻音 · 找到你的知音', '结合音域、舒适音区、音乐偏好进行匹配。')
      + notice('以下为规则适配结果，不是歌曲匹配概率；本阶段不产出统计准确率。')
      + panel('适合你的创作方向', `<div class="tabs">${topics.map((t) => `<button class="${t === S.recoTopic ? 'selected' : ''}" data-action="lab-reco-topic:${t}">${t}</button>`).join('')}</div>
        <div class="grid3"><div class="metric-card"><small>音区位置</small><div class="metric">${esc(vs.voice_type || '—')}</div></div>
        <div class="metric-card"><small>音域</small><div class="metric">${esc(vs.range || '—')}</div></div>
        <div class="metric-card"><small>建议调性</small><div class="metric">${esc((key.key || '—') + ' ' + (key.mode === 'minor' ? '小调' : '大调'))}</div></div></div>
        <h3 style="margin-top:20px">推荐曲风</h3>${recs}
        <div class="notice">${esc(d.advice || '')}</div>
        <p class="muted">${esc(d.rule_fit_disclaimer || '')}</p>
        ${B('带着这些参数去创作', 'lab-handoff', 'music', 'primary')} ${B('查看声音报告', 'go:report', 'chart')}`)
      + (S.error ? `<div class="notice">${esc(S.error)}</div>` : '');
  };

  // ------------------------------------------------------------------ 渲染：创作
  L.planRangeText = function () {
    const h = Core.loadHandoff();
    if (h && h.comfortable_range) {
      return `建议音区：${h.comfortable_range.min_note} – ${h.comfortable_range.max_note}（来自声音画像）`;
    }
    return '建议音区：尚未建立声音画像';
  };

  L.renderCreate = function () {
    loadCfg();
    const h = Core.loadHandoff();
    const themes = ['爱情', '思乡', '风景', '战争', '励志', '赞美', '自定义'];
    const theme = (h && h.topic) || (state && state.theme) || '思乡';
    const story = (state && state.story) || '';
    const handoffCard = h ? `<div class="panel" style="margin-bottom:14px"><h3>已带入的声音参数</h3>
      <div class="grid3">
        <div class="metric-card"><small>声音画像</small><div class="metric" style="font-size:16px">${esc(h.voice_profile_id.slice(0, 10))}…</div></div>
        <div class="metric-card"><small>推荐曲风</small><div class="metric" style="font-size:16px">${esc(h.recommended_style)}</div></div>
        <div class="metric-card"><small>调性 / 速度</small><div class="metric" style="font-size:16px">${esc(h.key)} ${h.mode === 'minor' ? '小调' : '大调'} · ${h.bpm} BPM</div></div>
      </div>
      <p>音域约束：${Core.noteName(h.min_midi)} – ${Core.noteName(h.max_midi)} · 舒适音区 ${h.comfortable_range.min_note} – ${h.comfortable_range.max_note}</p>
      <p class="muted">来源：${esc(h.measurement_source === 'manual_assessment' ? '人工自评（非声学检测）' : h.measurement_source === 'live_pitch_test' ? '实时音高检测' : '上传音频分析')}
        · 画像版本 ${esc(h.profile_version)}</p>
      <ul class="muted" style="margin-left:18px">${(h.basis || []).map((b) => `<li>${esc(b)}</li>`).join('')}</ul>
      ${B('清除声音参数', 'lab-handoff-clear', 'x')}</div>`
      : `<div class="notice">尚未带入声音参数。先到「歌曲推荐」按你的音域生成推荐，再带参数创作。${B('去推荐', 'go:recommend', 'music')}</div>`;
    return `<div class="z-create-page"><div class="z-create-banner"><h1>AI 创作工坊</h1><p>你的灵感，我们为你谱成歌</p></div>
      <div class="z-create-steps">${[['pen', '创作主题', '选择题材与风格'], ['list', '灵感描述', '输入故事或关键词'], ['mic', '声音设置', '使用你的声音或AI歌手'], ['music', '生成歌曲', '获得完整作品']]
        .map((x, i) => `<div class="${i === 0 ? 'on' : ''}">${I(x[0])}<b>${x[1]}</b><small>${x[2]}</small></div>`).join('')}</div>
      ${handoffCard}
      <section class="z-create-card"><div class="z-create-left"><h3>创作主题 <em>必填</em></h3>
        <div class="z-create-themes">${themes.map((t) => `<button class="${theme === t ? 'on' : ''}" data-action="chip:theme:${t}">${t}</button>`).join('')}</div>
        <h3>灵感描述 <em>必填</em></h3>
        <textarea data-state="story" id="v2story" maxlength="500" placeholder="讲述你的故事、人物、场景和情感...">${esc(story)}</textarea>
        <small class="z-charcount" id="v2count">${story.length}/500</small>
        <div class="z-create-foot"><span>${I('wave')} ${h ? '已按你的声音画像约束音域' : '尚未带入声音画像，建议先完成测评'}</span>${A('report', '查看声音档案 ›')}</div></div>
      <div class="z-create-settings"><h3>风格与设置</h3>
        ${field('音乐风格', 'style', ['国风民谣', '国风 · 抒情', '流行', '民谣', '史诗交响', '摇滚', 'R&B', '纯音乐'])}
        ${field('情感基调', 'mood', ['温暖 · 怀念', '深情 · 浪漫', '悲壮 · 激昂', '宁静 · 治愈', '欢乐 · 轻快'])}
        ${field('歌曲节奏', 'tempo', ['中速 (70–90 BPM)', '慢速 (50–70 BPM)', '快速 (100–140 BPM)'])}
        ${field('演唱方式', 'voice', ['AI 歌手', '本人录唱', '授权音库'])}
        ${field('创作模式', 'mode', ['智能创作', '专业创作', '本地创作'])}
        <div class="z-create-buttons">${B('开始生成歌曲', 'lab-compose', 'music', 'z-teal')}${B('与子期对话', 'go:create-chat', 'spark', 'z-outline')}</div>
        <small>${S.compose.busy ? '正在按声音画像生成…' : '生成将把声音画像、调性、速度与音域约束一并提交后端。'}</small>
        ${S.compose.error ? `<div class="notice">${esc(S.compose.error)}</div>` : ''}
      </div></section></div>`;
  };

  // ------------------------------------------------------------------ 动作
  L.handleAction = async function (name, arg, extra, el) {
    switch (name) {
      case 'upload': pickFile(); return;
      case 'upload-retry': if (lastUploadFile) L.uploadVoice(lastUploadFile); return;
      case 'upload-cancel':
        if (S.upload.abort) S.upload.abort();
        else { S.upload = { phase: 'idle', progress: 0, error: '', file: null, abort: null }; rerender(); }
        return;
      case 'record': startRecording(); return;
      case 'rec-stop': stopRecording(false); return;
      case 'rec-cancel': stopRecording(true); return;
      case 'test-mode': S.testMode = arg === 'manual' ? 'manual' : 'smart'; rerender(); return;
      case 'smart-start': startSmart(); return;
      case 'smart-stop': stopSmart(true); return;
      case 'smart-submit': submitSmart(); return;
      case 'smart-reset':
        if (S.smart.active) stopSmart(true);
        S.smart.results = []; S.smart.attempts = 0; S.smart.note = 60;
        S.smart.phase = 'idle'; S.smart.message = ''; rerender(); return;
      case 'manual-submit': submitManual(); return;
      case 'profile-pick': pickProfile(arg); return;
      case 'profile-delete': deleteProfile(arg); return;
      case 'profile-delete-confirm': deleteProfileConfirmed(arg); return;
      case 'reco-topic': S.recoTopic = arg || '思乡'; S.reco = null; S.recoFor = ''; loadReco(true); return;
      case 'reco-reload': loadReco(true); return;
      case 'handoff': goCreate(); return;
      case 'handoff-clear': Core.clearHandoff(); toast('已清除声音参数'); rerender(); return;
      case 'compose': composeWithHandoff(); return;
      default: return;
    }
  };

  // 手动滑杆：不触发整页重绘，避免拖动被打断
  document.addEventListener('input', (e) => {
    const k = e.target && e.target.dataset && e.target.dataset.lab;
    if (!k) return;
    const v = Number(e.target.value);
    if (k === 'manual-low') S.manual.low = v;
    if (k === 'manual-high') S.manual.high = v;
    if (S.manual.high < S.manual.low) {
      if (k === 'manual-low') S.manual.high = S.manual.low;
      else S.manual.low = S.manual.high;
    }
    rerender();
  });
})();
