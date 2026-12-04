import { ref } from 'vue'
import { bindResource, stopStream, tone } from '../lib/voiceAudio'
import { loadVoiceConfig, voiceScope, zxVoiceErr, type RangeHit } from './voiceLab'
import { onSessionReset } from '../api/session'

type Frame = { midi?: number; confidence: number; frameSeconds: number }
type Attempt = { target: number; midi: number | null; confidence: number; duration: number; deviation: number | null; pass: boolean }
export const liveActive = ref(false)
export const testIndex = ref(60)
export const liveMessage = ref('')
export const liveFrame = ref<Frame | null>(null)
export const liveResults = ref<Attempt[]>([])
export const zxRangeHits = ref<Array<RangeHit & { target_midi: number }>>([])
export const liveEngine = ref('')
let detector: AbortController | undefined

export function stopLive() { detector?.abort() }
export function resetLive() {
  stopLive()
  testIndex.value = 60
  liveResults.value = []
  zxRangeHits.value = []
  liveEngine.value = ''
  liveMessage.value = ''
}
onSessionReset(resetLive)

function wait(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    const timer = window.setTimeout(() => release(), ms)
    const release = bindResource(signal, () => { clearTimeout(timer); resolve() })
  })
}

export async function startLive() {
  const scope = voiceScope()
  if (detector || !scope.current()) return
  resetLive()
  const run = new AbortController()
  detector = run
  const signal = AbortSignal.any([scope.signal, run.signal])
  const frames: Frame[] = []
  let capture = false
  let stream: MediaStream | undefined
  let ctx: AudioContext | undefined
  let node: AudioWorkletNode | undefined
  let source: MediaStreamAudioSourceNode | undefined
  liveActive.value = true
  bindResource(signal, () => {
    if (node) {
      node.port.onmessage = null
      node.port.close()
      node.disconnect()
    }
    source?.disconnect()
    if (stream) stopStream(stream)
    if (ctx) void ctx.close().catch(() => undefined)
    detector = undefined
    liveActive.value = false
    liveFrame.value = null
  })
  try {
    const config = await loadVoiceConfig()
    signal.throwIfAborted()
    liveEngine.value = config.engines.client
    const thresholds = config.thresholds
    stream = await navigator.mediaDevices.getUserMedia({ audio: {
      channelCount: 1, autoGainControl: false, echoCancellation: false, noiseSuppression: false,
    } })
    if (signal.aborted) { stopStream(stream); return }
    ctx = new AudioContext()
    await ctx.audioWorklet.addModule('/worklets/pitch-processor.js')
    signal.throwIfAborted()
    node = new AudioWorkletNode(ctx, 'zx-pitch', { numberOfOutputs: 0, processorOptions: { hop: 1 } })
    source = ctx.createMediaStreamSource(stream)
    source.connect(node)
    node.port.onmessage = ({ data }: MessageEvent<Frame>) => {
      if (!capture || signal.aborted) return
      frames.push(data)
      liveFrame.value = data
    }
    await ctx.resume()
    let direction = 1
    let failed = 0
    let lastPassed: number | undefined
    for (let i = 0; i < 24 && !signal.aborted; i++) {
      const target = testIndex.value
      liveMessage.value = '请听参考音'
      await tone(target, signal, 0.55)
      await wait(400, signal)
      if (signal.aborted) break
      frames.length = 0
      liveMessage.value = '请跟唱并保持音高'
      capture = true
      await wait(Math.max(2200, (thresholds.min_duration_seconds + 0.5) * 1000), signal)
      capture = false
      if (signal.aborted) break
      const voiced = frames.filter((f) => f.midi !== undefined && f.confidence >= thresholds.min_confidence)
      const onTarget = voiced.filter((f) => Math.abs((f.midi! - target) * 100) <= thresholds.deviation_tolerance_cents)
      const duration = onTarget.reduce((total, f) => total + f.frameSeconds, 0)
      const pass = duration >= thresholds.min_duration_seconds && onTarget.length >= 2
      const selected = pass ? onTarget : voiced
      const pitches = selected.map((f) => f.midi!).sort((a, b) => a - b)
      const midi = pitches[Math.floor(pitches.length / 2)] ?? null
      const confidence = selected.length ? selected.reduce((total, f) => total + f.confidence, 0) / selected.length : 0
      const deviation = midi === null ? null : (midi - target) * 100
      liveResults.value.push({ target, midi, confidence, duration, deviation, pass })
      if (pass && midi !== null && deviation !== null) {
        failed = 0
        lastPassed = target
        if (!zxRangeHits.value.some((hit) => hit.target_midi === target)) {
          zxRangeHits.value.push({ midi, confidence, duration, deviation_cents: deviation, target_midi: target })
        }
        const next = target + direction
        if (direction < 0 && next < 40) break
        if (next <= 84) { testIndex.value = next; continue }
      } else if (++failed < 2) continue
      if (direction < 0) break
      direction = -1
      failed = 0
      testIndex.value = Math.max(40, (lastPassed ?? target) - 1)
    }
    if (!signal.aborted) liveMessage.value = '检测结束'
  } catch (error) {
    if (!signal.aborted) zxVoiceErr.value = (error as Error).message
  } finally { run.abort() }
}

