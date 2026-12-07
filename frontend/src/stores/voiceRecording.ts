import { ref } from 'vue'
import { bindResource, recordingWav, stopStream } from '../lib/voiceAudio'
import { loadVoiceConfig, voiceScope, zxUploadVoice, zxVoiceErr } from './voiceLab'

export const recording = ref<'recording' | 'stopping' | 'ready' | null>(null)
let capture: AbortController | undefined
let recorder: MediaRecorder | undefined
let confirm: (() => Promise<void>) | undefined

export function cancelRecording() { capture?.abort() }

export function stopRecording() {
  if (recorder?.state !== 'recording') return
  recording.value = 'stopping'
  recorder.stop()
}

export function confirmRecording() { void confirm?.() }

export async function record() {
  const scope = voiceScope()
  if (capture || !scope.current()) return
  const job = new AbortController()
  capture = job
  const signal = AbortSignal.any([scope.signal, job.signal])
  const chunks: Blob[] = []
  let stream: MediaStream | undefined
  let timer: number | undefined
  bindResource(signal, () => {
    clearTimeout(timer)
    if (recorder) {
      recorder.ondataavailable = null
      recorder.onstop = null
      recorder.onerror = null
      if (recorder.state !== 'inactive') recorder.stop()
    }
    if (stream) stopStream(stream)
    chunks.length = 0
    confirm = undefined
    recorder = undefined
    capture = undefined
    recording.value = null
  })
  try {
    const config = await loadVoiceConfig()
    signal.throwIfAborted()
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('当前浏览器不支持网页录音')
    stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } })
    if (signal.aborted) { stopStream(stream); return }
    const instance = new MediaRecorder(stream)
    recorder = instance
    instance.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data) }
    instance.onerror = () => {
      zxVoiceErr.value = '录音失败，请重试'
      job.abort()
    }
    instance.onstop = async () => {
      clearTimeout(timer)
      if (stream) stopStream(stream)
      if (signal.aborted) return
      const blob = new Blob(chunks, { type: instance.mimeType })
      chunks.length = 0
      let wav: File
      try {
        if (!blob.size) throw new Error('录音过短，请至少唱 ' + config.min_seconds + ' 秒')
        wav = await recordingWav(blob, config, signal)
      } catch (error) {
        if (!signal.aborted) zxVoiceErr.value = (error as Error).message
        job.abort()
        return
      }
      if (signal.aborted) return
      recording.value = 'ready'
      confirm = async () => {
        confirm = undefined
        recording.value = null
        try {
          await zxUploadVoice(wav, { signal, current: () => !signal.aborted && scope.current() })
        } catch (error) {
          if (!signal.aborted) zxVoiceErr.value = (error as Error).message
        } finally { job.abort() }
      }
    }
    instance.start()
    recording.value = 'recording'
    timer = window.setTimeout(stopRecording, config.max_seconds * 1000)
  } catch (error) {
    if (!signal.aborted) zxVoiceErr.value = (error as Error).message
    job.abort()
  }
}

