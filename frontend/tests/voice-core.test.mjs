import test from 'node:test';
import assert from 'node:assert/strict';

// voice-core.js 同时供浏览器 <script> 与 Node 使用：加载后挂在 globalThis.ZXCore
await import('../legacy/voice-core.js');
const Core = globalThis.ZXCore;
assert.ok(Core, 'ZXCore 未挂载');

test('noteName / hz 转换', () => {
  assert.equal(Core.noteName(60), 'C4');
  assert.equal(Core.noteName(69), 'A4');
  assert.ok(Math.abs(Core.midiToHz(69) - 440) < 1e-9);
  assert.ok(Math.abs(Core.hzToMidi(440) - 69) < 1e-9);
  assert.equal(Core.hzToMidi(0), null);
});

test('未测量值不得回落到默认分', () => {
  assert.equal(Core.formatMetric(null), '尚未测量');
  assert.equal(Core.formatMetric(undefined), '尚未测量');
  assert.equal(Core.formatPercent(null), '尚未测量');
  assert.equal(Core.formatPercent(0), '0%');
  assert.equal(Core.formatMetric(0.8), '0.8');
});

test('会话代际：旧请求在切换后失效', () => {
  const g = Core.createSessionGuard();
  const e1 = g.begin({ id: 'A' });
  const tokenA = 'token-a';
  assert.ok(g.stillValid(e1, tokenA, 'token-a'));
  const e2 = g.begin({ id: 'B' });
  assert.ok(!g.stillValid(e1, tokenA, 'token-b'));
  assert.ok(g.stillValid(e2, 'token-b', 'token-b'));
  assert.ok(e2 > e1);
});

test('交接对象必须字段完整且与当前画像一致', () => {
  const reco = {
    handoff: {
      voice_profile_id: 'p1', profile_version: '2.0', topic: '思乡',
      recommended_style: '民谣', bpm: 88, key: 'G', mode: 'major',
      min_midi: 55, max_midi: 72,
      comfortable_range: { min_midi: 57, max_midi: 67, min_note: 'A3', max_note: 'G4' },
      rule_score: 0.9, basis: ['b1'],
    },
  };
  const h = Core.buildHandoff(reco, { id: 'p1' }, '思乡');
  assert.equal(h.voice_profile_id, 'p1');
  assert.equal(h.comfortable_range.min_note, 'A3');
  assert.throws(() => Core.buildHandoff({ handoff: {} }, { id: 'p1' }), /缺失/);
  assert.throws(() => Core.buildHandoff(reco, { id: 'p2' }), /不一致/);
  const broken = JSON.parse(JSON.stringify(reco));
  broken.handoff.comfortable_range = null;
  assert.throws(() => Core.buildHandoff(broken, { id: 'p1' }), /舒适音区|comfortable_range/);
});

test('实测音高门槛：置信度与持续时间', () => {
  const t = { min_confidence: 0.6, min_duration_seconds: 0.25 };
  assert.equal(Core.validateHit({ midi: 60, confidence: 0.9, duration: 0.5 }, t).ok, true);
  assert.equal(Core.validateHit({ midi: 60, confidence: 0.4, duration: 0.5 }, t).ok, false);
  assert.equal(Core.validateHit({ midi: 60, confidence: 0.9, duration: 0.1 }, t).ok, false);
});

test('自适应音阶：半音上行，连续失败转下行，再失败结束', () => {
  let s = { phase: 'up', note: 60, failStreak: 0, lastPassed: null, attempts: 0 };
  let r = Core.nextTarget({ ...s, pass: true });
  assert.equal(r.phase, 'up');
  assert.equal(r.note, 61);           // 半音级，不是固定 C3-G4 列表
  assert.equal(r.done, false);

  s = { ...r, attempts: r.attempts };
  const r2 = Core.nextTarget({ ...s, pass: false });
  assert.equal(r2.phase, 'up');
  assert.equal(r2.failStreak, 1);
  const r3 = Core.nextTarget({ ...r2, pass: false, attempts: r2.attempts });
  assert.equal(r3.phase, 'down');
  assert.equal(r3.note, 59);          // 从最后一次通过的音往下

  const r4 = Core.nextTarget({ ...r3, pass: false, attempts: r3.attempts });
  assert.equal(r4.failStreak, 1);
  const r5 = Core.nextTarget({ ...r4, pass: false, attempts: r4.attempts });
  assert.equal(r5.done, true);
});

test('自适应音阶受最大次数与安全边界约束', () => {
  let s = { phase: 'up', note: 84, failStreak: 0, lastPassed: null, attempts: 0, maxNote: 84 };
  const r = Core.nextTarget({ ...s, pass: true });
  assert.equal(r.phase, 'down');
  assert.ok(r.note < 84);

  const capped = Core.nextTarget({ phase: 'up', note: 60, attempts: 24, maxAttempts: 24, pass: true });
  assert.equal(capped.done, true);
  assert.equal(capped.reason, 'attempts');
});

test('一次发声判定：区分无效、过短、跑调与达标', () => {
  const t = { min_confidence: 0.6, min_duration_seconds: 0.25, deviation_tolerance_cents: 50 };
  const frames = (midi, conf, n = 10) => Array.from({ length: n }, () => ({ midi, confidence: conf, frameSeconds: 0.05 }));

  const none = Core.summarizeAttempt([], 60, t);
  assert.equal(none.pass, false);
  assert.equal(none.reason, '无效发声或环境噪声');

  const short = Core.summarizeAttempt(frames(60, 0.9, 2), 60, t);
  assert.equal(short.pass, false);
  assert.match(short.reason, /持续时间/);

  const off = Core.summarizeAttempt(frames(61, 0.9), 60, t);
  assert.equal(off.pass, false);
  assert.equal(off.reason, '未达到目标音高');

  const ok = Core.summarizeAttempt(frames(60.02, 0.9), 60, t);
  assert.equal(ok.pass, true);
  assert.ok(Math.abs(ok.deviation_cents) <= 5);
  assert.ok(ok.duration >= 0.25);
});
