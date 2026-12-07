import { voiceScope } from '../stores/voiceLab'

export type VoiceScope = ReturnType<typeof voiceScope>

export function bindResource(signal: AbortSignal, dispose: () => void) {
  function release() {
    signal.removeEventListener('abort', release)
    dispose()
  }
  if (signal.aborted) release()
  else signal.addEventListener('abort', release, { once: true })
  return release
}

export function stopStream(stream: MediaStream) {
  for (const track of stream.getTracks()) track.stop()
}

export function tone(midi: number, signal = voiceScope().signal, seconds = 0.82) {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) { resolve(); return }
    const ctx = new AudioContext()
    const oscillator = ctx.createOscillator()
    const gain = ctx.createGain()
    oscillator.frequency.value = 440 * 2 ** ((midi - 69) / 12)
    gain.gain.setValueAtTime(0.13, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + seconds)
    oscillator.connect(gain).connect(ctx.destination)
    const release = bindResource(signal, () => {
      oscillator.onended = null
      oscillator.disconnect()
      gain.disconnect()
      void ctx.close().catch(() => undefined)
      resolve()
    })
    oscillator.onended = release
    oscillator.start()
    oscillator.stop(ctx.currentTime + seconds)
    void ctx.resume().catch((error) => { reject(error); release() })
  })
}

export async function recordingWav(blob: Blob, config: {
  sample_rate_hz: number
  min_seconds: number
  max_seconds: number
}, signal: AbortSignal) {
  signal.throwIfAborted()
  const ctx = new AudioContext({ sampleRate: config.sample_rate_hz })
  const close = bindResource(signal, () => {
    if (ctx.state !== 'closed') void ctx.close().catch(() => undefined)
  })
  let buffer: AudioBuffer
  try {
    const bytes = await blob.arrayBuffer()
    signal.throwIfAborted()
    buffer = await ctx.decodeAudioData(bytes)
  } finally {
    close()
  }
  signal.throwIfAborted()
  const left = buffer.getChannelData(0)
  const right = buffer.numberOfChannels > 1 ? buffer.getChannelData(1) : left
  const length = Math.min(left.length, Math.floor(buffer.sampleRate * config.max_seconds))
  if (length < Math.ceil(buffer.sampleRate * config.min_seconds)) {
    throw new Error('录音过短，请至少唱 ' + config.min_seconds + ' 秒')
  }
  const view = new DataView(new ArrayBuffer(44 + length * 2))
  const write = (offset: number, value: string) => {
    for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i))
  }
  write(0, 'RIFF')
  view.setUint32(4, 36 + length * 2, true)
  write(8, 'WAVE')
  write(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, buffer.sampleRate, true)
  view.setUint32(28, buffer.sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  write(36, 'data')
  view.setUint32(40, length * 2, true)
  for (let i = 0; i < length; i++) {
    const value = Math.max(-1, Math.min(1, (left[i] + right[i]) / 2))
    view.setInt16(44 + i * 2, value * (value < 0 ? 32768 : 32767), true)
  }
  return new File([view.buffer], '网页录音-' + Date.now() + '.wav', { type: 'audio/wav' })
}

