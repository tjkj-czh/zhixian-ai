/* 知弦声音实验室 · 纯逻辑内核（浏览器 / Node 双用）
 * 这里只放可单测的纯函数：会话代际、推荐交接、指标展示、自适应音阶。
 * 不依赖 DOM，便于 `node --test` 直接验证。
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.ZXCore = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  const PROFILE_KEY = 'zx-active-profile';
  const HANDOFF_KEY = 'zx-creation-handoff';
  const SESSION_EPOCH_KEY = 'zx-session-epoch';

  const DEFAULT_THRESHOLDS = {
    min_confidence: 0.6,
    min_duration_seconds: 0.25,
    deviation_tolerance_cents: 50,
    max_deviation_cents: 60,
    max_seconds: 60,
    min_seconds: 3,
    max_upload_mb: 20,
    max_profiles: 20,
  };

  function noteName(midi) {
    const m = Math.round(Number(midi));
    if (!Number.isFinite(m)) return '—';
    return NOTE_NAMES[((m % 12) + 12) % 12] + (Math.floor(m / 12) - 1);
  }

  function midiToHz(midi) { return 440 * Math.pow(2, (Number(midi) - 69) / 12); }
  function hzToMidi(hz) {
    const f = Number(hz);
    if (!Number.isFinite(f) || f <= 0) return null;
    return 69 + 12 * Math.log2(f / 440);
  }
  function centsOff(midi, target) {
    const a = Number(midi), b = Number(target);
    if (!Number.isFinite(a) || !Number.isFinite(b)) return null;
    return (a - b) * 100;
  }

  /** 未测量值一律显示"尚未测量"，绝不回落到默认分数。 */
  function formatMetric(value, unit, digits) {
    if (value === null || value === undefined || value === '') return '尚未测量';
    const n = Number(value);
    if (!Number.isFinite(n)) return '尚未测量';
    const text = digits === undefined ? String(n) : n.toFixed(digits);
    return unit ? text + unit : text;
  }

  function formatPercent(value) {
    if (value === null || value === undefined) return '尚未测量';
    const n = Number(value);
    if (!Number.isFinite(n)) return '尚未测量';
    return Math.round(n * 100) + '%';
  }

  /** 会话代际：登录/退出/切换账号时递增，旧请求返回后据此丢弃。 */
  function createSessionGuard() {
    let epoch = 0;
    let identity = '';
    return {
      get epoch() { return epoch; },
      get identity() { return identity; },
      begin(user) {
        epoch += 1;
        identity = user ? String(user.id || user.username || '') : '';
        try { sessionStorage.setItem(SESSION_EPOCH_KEY, String(epoch)); } catch (e) { /* 隐私模式 */ }
        return epoch;
      },
      isCurrent(value) { return value === epoch; },
      /** 请求发起时快照；返回 true 表示结果仍属于当前会话。 */
      stillValid(snapshotEpoch, snapshotToken, tokenNow) {
        return snapshotEpoch === epoch && snapshotToken === tokenNow;
      },
    };
  }

  /** 推荐 → 创作交接对象：字段缺失直接拒绝，不产生半成品。 */
  function buildHandoff(reco, profile, topic) {
    if (!reco || !reco.handoff) throw new Error('推荐结果缺少交接参数');
    const h = reco.handoff;
    const required = ['voice_profile_id', 'profile_version', 'topic', 'recommended_style',
      'bpm', 'key', 'mode', 'min_midi', 'max_midi', 'comfortable_range'];
    for (const key of required) {
      if (h[key] === undefined || h[key] === null || h[key] === '') {
        throw new Error('交接参数缺失：' + key);
      }
    }
    if (profile && profile.id && profile.id !== h.voice_profile_id) {
      throw new Error('交接参数与当前声音画像不一致');
    }
    const cr = h.comfortable_range || {};
    if (!Number.isFinite(Number(cr.min_midi)) || !Number.isFinite(Number(cr.max_midi))) {
      throw new Error('舒适音区参数不完整');
    }
    return {
      voice_profile_id: h.voice_profile_id,
      profile_version: h.profile_version,
      measurement_source: h.measurement_source || null,
      topic: topic || h.topic,
      recommended_style: h.recommended_style,
      bpm: Number(h.bpm),
      key: h.key,
      mode: h.mode,
      min_midi: Number(h.min_midi),
      max_midi: Number(h.max_midi),
      comfortable_range: {
        min_midi: Number(cr.min_midi),
        max_midi: Number(cr.max_midi),
        min_note: cr.min_note || noteName(cr.min_midi),
        max_note: cr.max_note || noteName(cr.max_midi),
      },
      rule_score: Number(h.rule_score || 0),
      basis: Array.isArray(h.basis) ? h.basis.slice() : [],
      saved_at: new Date().toISOString(),
    };
  }

  function saveHandoff(handoff) {
    try { sessionStorage.setItem(HANDOFF_KEY, JSON.stringify(handoff)); } catch (e) { /* ignore */ }
  }
  function loadHandoff() {
    try {
      const raw = sessionStorage.getItem(HANDOFF_KEY);
      if (!raw) return null;
      const h = JSON.parse(raw);
      return h && h.voice_profile_id ? h : null;
    } catch (e) { return null; }
  }
  function clearHandoff() {
    try { sessionStorage.removeItem(HANDOFF_KEY); } catch (e) { /* ignore */ }
  }

  /** 单个实测音高是否达到进入画像的门槛（阈值由后端配置下发）。 */
  function validateHit(hit, thresholds) {
    const t = Object.assign({}, DEFAULT_THRESHOLDS, thresholds || {});
    if (!hit || !Number.isFinite(Number(hit.midi))) return { ok: false, reason: '无效音高' };
    const conf = Number(hit.confidence);
    const dur = Number(hit.duration);
    if (!Number.isFinite(conf) || conf < t.min_confidence) return { ok: false, reason: '置信度不足' };
    if (!Number.isFinite(dur) || dur < t.min_duration_seconds) return { ok: false, reason: '有效发声过短' };
    const midi = Number(hit.midi);
    if (midi < 36 || midi > 96) return { ok: false, reason: '超出人声合理范围' };
    return { ok: true, reason: '' };
  }

  /**
   * 半音级自适应音阶：不固定 C3–G4。
   * - 上行：能稳定唱出就升半音，连续 2 次失败转为下行；
   * - 下行：从最后一次通过的音往下，再连续 2 次失败结束；
   * - 达到次数或触及安全边界即结束，不鼓励继续挑战极限。
   */
  function nextTarget(state) {
    const s = Object.assign({
      phase: 'up', note: 60, failStreak: 0, lastPassed: null,
      attempts: 0, maxAttempts: 24, minNote: 40, maxNote: 84,
    }, state || {});
    const attempts = s.attempts + 1;
    if (attempts > s.maxAttempts) {
      return { done: true, reason: 'attempts', attempts, phase: s.phase, note: s.note };
    }
    if (s.phase === 'done') return { done: true, reason: 'done', attempts: s.attempts, note: s.note };

    if (s.phase === 'up') {
      if (s.pass) {
        const passed = s.note;
        const next = s.note + 1;
        if (next > s.maxNote) {
          return { done: false, phase: 'down', note: Math.max(s.minNote, passed - 1),
            failStreak: 0, lastPassed: passed, attempts, reason: 'upper-bound' };
        }
        return { done: false, phase: 'up', note: next, failStreak: 0, lastPassed: passed, attempts };
      }
      const streak = s.failStreak + 1;
      if (streak >= 2) {
        const base = s.lastPassed === null ? s.note - 1 : s.lastPassed - 1;
        return { done: false, phase: 'down', note: Math.max(s.minNote, base),
          failStreak: 0, lastPassed: s.lastPassed, attempts, reason: 'switch-down' };
      }
      return { done: false, phase: 'up', note: s.note, failStreak: streak,
        lastPassed: s.lastPassed, attempts };
    }

    // phase === 'down'
    if (s.pass) {
      const next = s.note - 1;
      if (next < s.minNote) {
        return { done: true, reason: 'lower-bound', attempts, phase: 'done', note: s.note };
      }
      return { done: false, phase: 'down', note: next, failStreak: 0,
        lastPassed: s.note, attempts };
    }
    const streak = s.failStreak + 1;
    if (streak >= 2) {
      return { done: true, reason: 'lower-failed', attempts, phase: 'done', note: s.note };
    }
    return { done: false, phase: 'down', note: s.note, failStreak: streak,
      lastPassed: s.lastPassed, attempts };
  }

  /** 从一帧帧检测结果收敛出一次发声判定。 */
  function summarizeAttempt(frames, targetMidi, thresholds) {
    const t = Object.assign({}, DEFAULT_THRESHOLDS, thresholds || {});
    const usable = (frames || []).filter((f) => f && Number.isFinite(f.midi)
      && Number(f.confidence) >= t.min_confidence);
    if (usable.length < 2) {
      return { pass: false, reason: '无效发声或环境噪声', midi: null, duration: 0,
        confidence: 0, deviation_cents: null };
    }
    const midis = usable.map((f) => Number(f.midi)).sort((a, b) => a - b);
    const median = midis[Math.floor(midis.length / 2)];
    const frameSeconds = Number(usable[0].frameSeconds) || 0.04;
    const duration = usable.length * frameSeconds;
    const confidence = usable.reduce((s, f) => s + Number(f.confidence), 0) / usable.length;
    const deviation = centsOff(median, targetMidi);
    const pass = duration >= t.min_duration_seconds
      && confidence >= t.min_confidence
      && Math.abs(deviation) <= t.deviation_tolerance_cents;
    let reason = '';
    if (!pass) {
      if (duration < t.min_duration_seconds) reason = '有效发声持续时间不足';
      else if (Math.abs(deviation) > t.deviation_tolerance_cents) reason = '未达到目标音高';
      else reason = '置信度不足';
    }
    return { pass, reason, midi: Math.round(median * 10) / 10, duration: Math.round(duration * 100) / 100,
      confidence: Math.round(confidence * 1000) / 1000, deviation_cents: Math.round(deviation) };
  }

  return {
    NOTE_NAMES, PROFILE_KEY, HANDOFF_KEY, DEFAULT_THRESHOLDS,
    noteName, midiToHz, hzToMidi, centsOff,
    formatMetric, formatPercent,
    createSessionGuard, buildHandoff, saveHandoff, loadHandoff, clearHandoff,
    validateHit, nextTarget, summarizeAttempt,
  };
});
