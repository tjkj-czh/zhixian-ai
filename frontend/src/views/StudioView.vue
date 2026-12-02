<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import { api } from '../api'

const router = useRouter()
const store = useStore()
const projectId = ref<string | null>(null)
const score = ref<any>(null)
const spec = ref<any>(null)
const title = ref('音乐工作站')
const zoom = ref(1)

onMounted(async () => {
  if (!store.projects.length) await store.fetchProjects().catch(() => {})
  const p = store.projects[0]
  if (p) {
    projectId.value = p.id
    const res: any = await api.getProject(p.id)
    score.value = res.project.score
    spec.value = res.project.spec
    title.value = res.project.title
  }
})

const tracks = computed(() => score.value?.tracks || [])
const ppq = computed(() => score.value?.ppq || 480)
const maxTick = computed(() => {
  let m = 1
  for (const t of tracks.value) for (const n of t.notes || []) m = Math.max(m, n.start_tick + n.duration_tick)
  return m
})

function noteLeft(n: any) { return (n.start_tick / maxTick.value) * 100 * zoom.value }
function noteWidth(n: any) { return (n.duration_tick / maxTick.value) * 100 * zoom.value }

function play() {
  if (projectId.value) {
    const p = store.projects.find(x => x.id === projectId.value)
    store.playTrack({ id: projectId.value, title: title.value, url: api.audioUrl(projectId.value), subtitle: p?.topic })
  }
}
</script>

<template>
  <div class="studio">
    <div class="zx-card">
      <div class="zx-between">
        <div>
          <h3 class="zx-card-title">▤ 琴坊 Studio · {{ title }}</h3>
          <p class="zx-card-sub">多轨时间轴与钢琴卷帘（真源为 ScoreIR，PPQ {{ ppq }}）</p>
        </div>
        <div class="zx-flex zx-gap-8">
          <button class="zx-btn zx-btn-sm" @click="zoom = Math.max(0.5, zoom - 0.25)">－</button>
          <span class="zx-hint">{{ Math.round(zoom*100) }}%</span>
          <button class="zx-btn zx-btn-sm" @click="zoom = Math.min(2, zoom + 0.25)">＋</button>
          <button class="zx-btn zx-btn-primary btn-sm" @click="play">▶ 试听</button>
        </div>
      </div>

      <template v-if="tracks.length">
        <div class="ruler"><span v-for="i in 9" :key="i">{{ (i-1)*4 }}</span></div>
        <div v-for="t in tracks" :key="t.track_id" class="track">
          <div class="track-head">
            <span class="track-icon">♫</span>
            <div>
              <div class="track-name">{{ t.name }}</div>
              <div class="track-inst">{{ t.instrument }} · {{ t.notes?.length || 0 }} 音符</div>
            </div>
          </div>
          <div class="track-lane">
            <div v-for="n in t.notes" :key="n.note_id" class="note-block"
                 :style="{left: noteLeft(n)+'%', width: Math.max(1.2, noteWidth(n))+'%'}"
                 :title="`${n.pitch} · ${n.duration_tick}tick`"></div>
          </div>
        </div>
        <div class="zx-alert info" style="margin-top:16px">
          专业路线以原生 ScoreIR 为精细编辑真源；从成品提取的分轨/MIDI 仅为估计，不能精确锁定时会明确提示（V2.0 承诺）。
        </div>
      </template>
      <div v-else class="zx-empty">
        <div class="icon">▤</div>
        <div>还没有可编辑的工程。先在创作工坊选择「专业曲谱」路线生成作品。</div>
        <button class="zx-btn zx-btn-primary" style="margin-top:16px" @click="router.push('/create')">去创作</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.studio { max-width: 1200px; margin: 0 auto; }
.ruler { display: flex; margin-left: 150px; border-bottom: 1px solid var(--zx-line); padding-bottom: 4px; margin-bottom: 8px; }
.ruler span { flex: 1; font-size: 10px; color: var(--zx-ink-3); }
.track { display: flex; margin-bottom: 10px; }
.track-head { width: 150px; flex-shrink: 0; display: flex; align-items: center; gap: 8px; padding-right: 12px; }
.track-icon { width: 30px; height: 30px; border-radius: 7px; background: var(--zx-jade-pale); color: var(--zx-jade); display: grid; place-items: center; }
.track-name { font-size: 13px; font-weight: 600; }
.track-inst { font-size: 10px; color: var(--zx-ink-3); }
.track-lane { flex: 1; position: relative; height: 48px; background: repeating-linear-gradient(90deg, #fff 0, #fff calc(12.5% - 1px), var(--zx-line) 12.5%); border: 1px solid var(--zx-line); border-radius: 6px; overflow: hidden; }
.note-block { position: absolute; top: 6px; height: 36px; background: linear-gradient(180deg, var(--zx-jade), #0F6670); border-radius: 4px; min-width: 3px; }
</style>
