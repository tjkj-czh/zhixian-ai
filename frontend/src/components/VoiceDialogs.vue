<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import ZIcon from './ZIcon.vue'
import { deletingProfile, zxDeleteVoiceConfirmed } from '../stores/voiceLab'
import { cancelRecording, confirmRecording, recording, stopRecording } from '../stores/voiceRecording'

const panel = ref<HTMLDialogElement | null>(null)
const cancel = () => {
  deletingProfile.value = null
  cancelRecording()
}
watch([recording, deletingProfile], async () => {
  await nextTick()
  const dialog = panel.value
  if (!dialog) return
  if (recording.value || deletingProfile.value) {
    if (!dialog.open) dialog.showModal()
  } else if (dialog.open) dialog.close()
})
function remove() {
  const profile = deletingProfile.value
  deletingProfile.value = null
  if (profile) void zxDeleteVoiceConfirmed(profile.id)
}
</script>

<template>
  <Teleport to="body">
    <dialog ref="panel" id="voice-dialog" class="dialog" @cancel.prevent="cancel" @click.self="cancel">
      <div class="row between">
        <h2>{{ deletingProfile ? '删除声音画像' : recording === 'ready' ? '确认上传录音' : '正在录音' }}</h2>
        <button class="ghost" aria-label="关闭" data-action="close" @click="cancel"><ZIcon n="close" /></button>
      </div>
      <div class="zx-dialog-body">
        <template v-if="deletingProfile">
          <p>将删除「{{ deletingProfile.name }}」及其样本记录，删除后无法恢复。</p>
          <p><small>已生成的作品不受影响。</small></p><br>
          <button class="primary" data-action="voice-confirm-delete" @click="remove"><ZIcon n="x" />确认删除</button>
        </template>
        <template v-else-if="recording">
          <p>{{ recording === 'ready' ? '录音已结束，是否上传并分析声音？' : '请进行一段舒适音区的清唱。' }}</p>
          <p><small>录音仅用于生成声音画像，不会用于模型训练或声音克隆。</small></p><br>
          <button v-if="recording === 'recording'" class="primary" data-action="stop-record" @click="stopRecording"><ZIcon n="mic" />停止录音</button>
          <button v-if="recording === 'ready'" class="primary" data-action="confirm-record" @click="confirmRecording"><ZIcon n="upload" />确认上传</button>
        </template>
        <button class="ghost" data-action="cancel-voice-dialog" @click="cancel"><ZIcon n="x" />取消</button>
      </div>
    </dialog>
  </Teleport>
</template>

