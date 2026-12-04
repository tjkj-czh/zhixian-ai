<script setup lang="ts">
import { computed, onMounted } from 'vue'
import ZIcon from '../../components/ZIcon.vue'
import ZWorkbench from '../../components/ZWorkbench.vue'
import { waveRects } from '../../lib/wave'
import {
  zxProfiles, zxVoiceBusy, zxVoiceErr, zxVoiceProgress, zxVoicesLoaded,
  zxLoadVoices, zxUploadVoice, deletingProfile, zxNoteName, loadVoiceConfig, voiceConfig,
  zxVoicePickFile as pickFile, zxSetActiveVoice,
} from '../../stores/voiceLab'
import { record } from '../../stores/voiceRecording'
import { toast } from '../../stores/ui'
import { useAuthStore } from '../../stores/auth'

/** 声音实验室（引擎 voice() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const auth = useAuthStore()
const rects = waveRects(64, 4)

onMounted(() => {
  void loadVoiceConfig().catch(() => undefined)
  if (auth.isLoggedIn && !zxVoicesLoaded.value && !zxVoiceBusy.value) void zxLoadVoices()
})

const opts: Array<[string, string, string, string, string, string]> = [
  ['test', 'wave', '在线音域测试', '跟随钢琴参考音，逐步探索你的舒适音区。', '开始测试', 'go:test'],
  ['voice-upload', 'upload', '上传声音样本', '使用已有清唱或演唱录音，建立个人声音档案。', '选择音频', 'voice-upload'],
  ['record', 'mic', '实时录音', '直接在浏览器内录制一段自然、舒适的清唱。', '开始录音', 'record'],
]

const listEmpty = computed(() => zxProfiles.value.length === 0)
const hasBusy = computed(() => !!zxVoiceBusy.value)

function optAction(act: string) {
  if (act === 'go:test') location.hash = 'test'
  else if (act === 'voice-upload') pickFile()
  else if (act === 'record') void record()
  else if (act.startsWith('go:')) location.hash = act.slice(3)
}
function pick(id: string) {
  zxSetActiveVoice(id)
  toast('已切换声音画像')
}
function drop(e: DragEvent) {
  const f = e.dataTransfer?.files?.[0]
  if (f) void zxUploadVoice(f)
}
</script>

<template>
  <ZWorkbench page="voice">
    <section class="zx-voice-intro">
      <div class="zx-voice-copy">
        <span class="zx-kicker">听音阁 · VOICE LAB</span>
        <h1>声音测评</h1>
        <p>听见你的声音，找到属于你的旋律。</p>
        <small>从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。</small>
      </div>
      <div class="zx-voice-orbit">
        <ZIcon n="mic" />
        <div>
          <svg class="z-wave" viewBox="0 0 400 48" preserveAspectRatio="none" aria-hidden="true">
            <rect v-for="(r, i) in rects" :key="i" :x="r.x" :y="r.y" :width="r.w" :height="r.h" rx="1" :fill="r.fill" />
          </svg>
        </div>
      </div>
    </section>

    <div class="zx-voice-options">
      <section v-for="([, i, t, d, b, act], n) in opts" :key="act" class="panel zx-voice-option">
        <span class="zx-voice-index">0{{ n + 1 }}</span>
        <div class="zx-voice-icon"><ZIcon :n="i" /></div>
        <h2>{{ t }}</h2>
        <p>{{ d }}</p>
        <button class="primary" :data-action="act" @click="optAction(act)"><ZIcon :n="i" />{{ b }}</button>
      </section>
    </div>

    <div v-if="hasBusy" class="notice">{{ zxVoiceBusy }}<template v-if="zxVoiceProgress > 0"> · {{ zxVoiceProgress }}%</template></div>
    <progress v-if="hasBusy && zxVoiceProgress > 0" id="zxVoiceProg" max="100" :value="zxVoiceProgress" style="width:100%"></progress>
    <div v-else-if="zxVoiceErr" class="notice">{{ zxVoiceErr }}</div>

    <div class="zx-voice-bottom">
      <section class="panel zx-sample">
        <div class="row between">
          <h2>我的声音画像</h2>
          <small>{{ zxProfiles.length ? '共 ' + zxProfiles.length + ' 份' : '尚未建立' }}</small>
        </div>
        <div v-if="!listEmpty" class="stack">
          <div v-for="p in zxProfiles" :key="p.id" class="row between">
            <span>{{ p.name || '未命名' }} · {{ p.voice_type || '待分析' }} · {{ zxNoteName(p.min_midi) }} – {{ zxNoteName(p.max_midi) }}（{{ Math.round((Number(p.max_midi) - Number(p.min_midi)) * 10) / 10 }} 半音）</span>
            <span>
              <button type="button" :data-action="'voice-pick:' + p.id" @click="pick(p.id)">设为当前</button>
              <button type="button" :data-action="'voice-del:' + p.id" @click="deletingProfile = p">删除</button>
            </span>
          </div>
        </div>
        <div v-else class="upload" id="drop" @dragover.prevent @drop.prevent="drop">
          <ZIcon n="upload" />
          <h3>拖拽 WAV 音频到这里，或选择文件</h3>
          <small>仅支持 WAV<template v-if="voiceConfig"> · {{ voiceConfig.max_upload_mb }} MB · {{ voiceConfig.min_seconds }}–{{ voiceConfig.max_seconds }} 秒</template></small>
          <br>
          <button data-action="voice-upload" @click="pickFile()"><ZIcon n="plus" />选择音频</button>
          <div id="audioPreview"></div>
        </div>
      </section>
      <section class="panel zx-voice-next">
        <div class="zx-voice-icon"><ZIcon n="wave" /></div>
        <h2>你的声音，值得被听懂</h2>
        <p>完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。</p>
        <button class="primary" data-action="go:report" @click="optAction('go:report')"><ZIcon n="arrow" />查看声音报告</button>
        <button data-action="go:recommend" @click="optAction('go:recommend')"><ZIcon n="music" />探索推荐歌曲</button>
        <small>声音画像只用于创作适配，不会用于模型训练或声音克隆。</small>
      </section>
    </div>
  </ZWorkbench>
</template>
