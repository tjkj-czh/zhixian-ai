<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useStore, type VoiceProfile } from '../stores'
import { api } from '../api'
import ZxIcon from '../components/common/ZxIcon.vue'

const router = useRouter()
const store = useStore()
const tab = ref<'guide' | 'upload' | 'record'>('guide')

const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
const noteName = (m: number) => NOTE_NAMES[m % 12] + (Math.floor(m / 12) - 1)
const noteFreq = (m: number) => 440 * Math.pow(2, (m - 69) / 12)
const testNotes = Array.from({ length: 25 }, (_, i) => 48 + i)
const hits = ref<number[]>([])
let ctx: AudioContext | null = null

function play(m: number) {
  try {
    ctx = ctx || new AudioContext()
    const osc = ctx.createOscillator(), gain = ctx.createGain()
    osc.type = 'sine'; osc.frequency.value = noteFreq(m)
    gain.gain.setValueAtTime(0.0001, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.16, ctx.currentTime + 0.03)
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.5)
    osc.connect(gain).connect(ctx.destination); osc.start(); osc.stop(ctx.currentTime + 0.55)
  } catch {}
}
function toggle(m: number) {
  play(m)
  const i = hits.value.indexOf(m)
  if (i >= 0) hits.value.splice(i, 1)
  else hits.value.push(m)
  hits.value.sort((a, b) => a - b)
}

const file = ref<File | null>(null)
const busy = ref(false)
const error = ref('')
const report = ref<VoiceProfile | null>(null)
const recording = ref(false)

function onFile(e: Event) { file.value = (e.target as HTMLInputElement).files?.[0] || null }

async function doTest() {
  if (hits.value.length < 2) { error.value = '请至少点亮 2 个能稳定唱到的音'; return }
  busy.value = true; error.value = ''
  try {
    const res: any = await api.rangeTest({ name: '音阶测评', hits: hits.value, brightness: 0.5 })
    await store.fetchProfiles(); store.activeProfile = res.profile; report.value = res.profile
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}
async function doUpload() {
  if (!file.value) { error.value = '请选择 WAV 音频'; return }
  busy.value = true; error.value = ''
  try {
    const fd = new FormData(); fd.append('audio', file.value); fd.append('name', '我的声色')
    const res: any = await api.uploadVoice(fd)
    await store.fetchProfiles(); store.activeProfile = res.profile; report.value = res.profile
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}
function selectProfile(p: VoiceProfile) { store.activeProfile = p; report.value = p }
onMounted(() => { store.fetchProfiles().catch(() => {}) })

const dims = [
  { name: '音准', value: 82 },
  { name: '节奏', value: 76 },
  { name: '气息', value: 68 },
  { name: '音色', value: 88 },
  { name: '情感', value: 71 },
  { name: '高音掌控', value: 64 },
]
const styles = ['叙事民谣', '抒情流行', '史诗悲壮', '中国风', '轻摇滚']
const entries = [
  { key: 'guide' as const, icon: 'wave', title: '在线测试', desc: '引导式音域与音色测试', action: '开始测试' },
  { key: 'upload' as const, icon: 'download', title: '上传音频', desc: '分析你已有的演唱音频', action: '选择文件' },
  { key: 'record' as const, icon: 'mic', title: '实时录音', desc: '录制一段演唱进行声音分析', action: '开始录音' },
]

const curType = computed(() => report.value?.voice_type || '男中音')
const minNote = computed(() => (report.value ? noteName(report.value.min_midi) : 'A2'))
const maxNote = computed(() => (report.value ? noteName(report.value.max_midi) : 'G4'))
</script>

<template>
  <div class="vl">
    <header class="vl-head">
      <h1>声音测评 <span class="zx-seal">测</span></h1>
      <p>通过 3 种方式采集，全面了解你的声音，为创作和演唱提供依据</p>
    </header>

    <div v-if="error" class="zx-alert error">{{ error }}</div>

    <!-- 三入口 -->
    <div class="entries">
      <button
        v-for="e in entries" :key="e.key"
        class="entry" :class="{ on: tab === e.key }"
        @click="tab = e.key"
      >
        <span class="entry-ico"><ZxIcon :name="e.icon" :size="18" /></span>
        <b>{{ e.title }}</b>
        <span class="entry-desc">{{ e.desc }}</span>
        <span class="entry-act">{{ e.action }} <ZxIcon name="right" :size="10" /></span>
      </button>
    </div>

    <div class="vl-body">
      <!-- 测试区 -->
      <section class="vl-test">
        <div class="vt-head">
          <h3>{{ tab === 'guide' ? '音阶引导测试' : tab === 'upload' ? '上传演唱音频' : '实时录音' }}</h3>
          <span class="vt-hint">声音画像是适配约束，不是生理诊断</span>
        </div>

        <div v-if="tab === 'guide'">
          <p class="vt-tip">点击琴键试听，点亮所有你能舒适唱到的音，建议从低到高逐个尝试。</p>
          <div class="piano">
            <button
              v-for="m in testNotes" :key="m"
              class="key" :class="{ hit: hits.includes(m), sharp: noteName(m).includes('#') }"
              @click="toggle(m)"
            >
              <span class="kn">{{ noteName(m) }}</span>
            </button>
          </div>
          <div class="piano-axis">
            <span v-for="pc in ['C2', 'C3', 'C4', 'C5']" :key="pc">{{ pc }}</span>
          </div>
          <div class="vt-sel">
            已选 {{ hits.length }} 个音
            <template v-if="hits.length">：{{ noteName(hits[0]) }} ~ {{ noteName(hits[hits.length - 1]) }}</template>
          </div>
          <button class="vl-go" :disabled="busy" @click="doTest">
            <span v-if="busy" class="zx-spinner" /> 生成声音画像 <ZxIcon v-if="!busy" name="right" :size="13" />
          </button>
        </div>

        <div v-else-if="tab === 'upload'">
          <p class="vt-tip">选择清唱 WAV（建议 10-30 秒，避免伴奏与噪声），系统将分析音域、音色与稳定性。</p>
          <label class="upload-box">
            <ZxIcon name="download" :size="22" />
            <b>{{ file ? file.name : '点击选择 WAV 文件' }}</b>
            <span v-if="file">{{ (file.size / 1024 / 1024).toFixed(2) }} MB</span>
            <span v-else>支持 .wav / .wave</span>
            <input type="file" accept=".wav,.wave" hidden @change="onFile" />
          </label>
          <button class="vl-go" :disabled="busy || !file" @click="doUpload">
            <span v-if="busy" class="zx-spinner" /> 分析我的声音 <ZxIcon v-if="!busy" name="right" :size="13" />
          </button>
        </div>

        <div v-else class="rec-box">
          <button class="mic" :class="{ on: recording }" @click="recording = !recording">
            <ZxIcon name="mic" :size="26" />
          </button>
          <p>{{ recording ? '正在录音…（演示占位，正式录音需浏览器授权）' : '点击麦克风开始录音' }}</p>
          <div class="rec-wave">
            <i v-for="n in 48" :key="n" :style="{ height: (18 + Math.abs(Math.sin(n * 1.1)) * 72) + '%' }" />
          </div>
        </div>
      </section>

      <!-- 声音分析报告 -->
      <aside class="vl-report">
        <div class="rp-head">
          <h3>个人声音分析报告</h3>
          <ZxIcon name="expand" :size="13" />
        </div>

        <template v-if="report">
          <div class="rp-range">
            <div class="rp-cell">
              <span>音域范围</span>
              <b>{{ curType }}</b>
            </div>
            <div class="rp-cell">
              <span>有效音域</span>
              <b>{{ minNote }} - {{ maxNote }}</b>
            </div>
            <div class="rp-cell">
              <span>舒适音区</span>
              <b>C3 - E4</b>
            </div>
          </div>

          <div class="rp-block">
            <div class="rp-sub"><ZxIcon name="piano" :size="12" /> 声部分布</div>
            <div class="mini-piano">
              <i v-for="n in 28" :key="n" :class="{ on: n >= 6 && n <= 18 }" />
            </div>
            <div class="mini-axis">
              <span>C2</span><span>C3</span><span>C4</span><span>C5</span>
            </div>
            <div class="mini-legend">
              <span><i class="dot jade" /> 舒适音区</span>
              <span><i class="dot plain" /> 极限音区</span>
            </div>
          </div>
        </template>
        <div v-else class="rp-empty">
          <div class="rp-empty-ico"><ZxIcon name="wave" :size="20" /></div>
          完成一次测评后，这里将生成你的声音画像
        </div>

        <div class="rp-block">
          <div class="rp-sub"><ZxIcon name="chart" :size="12" /> 演唱能力评估</div>
          <div v-for="d in dims" :key="d.name" class="dim">
            <span>{{ d.name }}</span>
            <div class="dim-bar"><i :style="{ width: d.value + '%' }" /></div>
            <em>{{ d.value }}</em>
          </div>
        </div>

        <div class="rp-block">
          <div class="rp-sub"><ZxIcon name="sparkle" :size="12" /> 推荐编曲风格</div>
          <div class="style-tags">
            <span v-for="s in styles" :key="s">{{ s }}</span>
          </div>
        </div>

        <button class="rp-cta" @click="router.push('/create')">
          用我的声音去创作 <ZxIcon name="right" :size="12" />
        </button>
      </aside>
    </div>

    <!-- 声音档案 -->
    <div class="zx-sec">
      <span class="zx-sec-title"><ZxIcon name="album" :size="15" class="ico" />我的声音档案</span>
      <span class="zx-sec-count">共 {{ store.profiles.length }} 个</span>
    </div>
    <div class="profiles">
      <button
        v-for="p in store.profiles" :key="p.id"
        class="profile" :class="{ on: report?.id === p.id }"
        @click="selectProfile(p)"
      >
        <span class="p-ico"><ZxIcon name="mic" :size="15" /></span>
        <b>{{ p.name }}</b>
        <small>{{ p.voice_type }} · {{ noteName(p.min_midi) }}–{{ noteName(p.max_midi) }}</small>
      </button>
      <div v-if="!store.profiles.length" class="profiles-empty">
        <ZxIcon name="mic" :size="18" /> 还没有声音档案，完成上方测评即可生成
      </div>
    </div>
  </div>
</template>

<style scoped>
.vl { max-width: 1240px; }

.vl-head { padding: 4px 0 16px; }
.vl-head h1 {
  font-family: var(--zx-serif); font-size: 26px; color: var(--zx-ink);
  letter-spacing: 2px; display: flex; align-items: center; gap: 8px;
}
.vl-head p { font-size: 12.5px; color: var(--zx-ink-3); margin-top: 6px; }

/* 入口 */
.entries { display: grid; grid-template-columns: repeat(3, 1fr); gap: 13px; margin-bottom: 16px; }
.entry {
  display: flex; flex-direction: column; align-items: flex-start; gap: 6px;
  padding: 16px 18px; border-radius: 12px; cursor: pointer; text-align: left;
  background: #fff; border: 1px solid var(--zx-line);
  box-shadow: var(--zx-shadow-sm); transition: .18s;
}
.entry:hover { transform: translateY(-2px); box-shadow: var(--zx-shadow); border-color: rgba(21, 124, 136, .3); }
.entry.on { border-color: var(--zx-gold); background: linear-gradient(180deg, #FFFDF8, #FBF6EA); }
.entry-ico {
  width: 38px; height: 38px; border-radius: 10px; display: grid; place-items: center;
  background: var(--zx-jade-pale); color: var(--zx-jade); margin-bottom: 3px;
}
.entry.on .entry-ico { background: var(--zx-gold-pale); color: #9A7A36; }
.entry b { font-size: 14.5px; color: var(--zx-ink); }
.entry-desc { font-size: 11.5px; color: var(--zx-ink-3); }
.entry-act {
  display: inline-flex; align-items: center; gap: 3px; margin-top: 6px;
  font-size: 11.5px; color: var(--zx-jade);
}
.entry.on .entry-act { color: #9A7A36; }

/* 主体 */
.vl-body { display: grid; grid-template-columns: 1fr 340px; gap: 14px; align-items: start; }

.vl-test {
  background: #fff; border: 1px solid var(--zx-line); border-radius: 12px;
  padding: 18px 20px; box-shadow: var(--zx-shadow-sm);
}
.vt-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.vt-head h3 { font-size: 15px; color: var(--zx-ink); }
.vt-hint { font-size: 10.5px; color: var(--zx-ink-4); }
.vt-tip { font-size: 11.5px; color: var(--zx-ink-3); margin-bottom: 14px; line-height: 1.7; }

.piano { display: flex; gap: 2px; overflow-x: auto; padding-bottom: 4px; }
.key {
  width: 32px; height: 86px; flex: none; cursor: pointer;
  border: 1px solid #C9D8D3; border-radius: 0 0 5px 5px;
  background: linear-gradient(180deg, #fff, #F4F8F6);
  display: flex; align-items: flex-end; justify-content: center; padding-bottom: 6px;
  transition: .12s;
}
.key.sharp { background: linear-gradient(180deg, #EDF3F0, #DCE7E3); }
.key:hover { border-color: var(--zx-jade); }
.key.hit {
  background: linear-gradient(180deg, #46B3B8, #157C88);
  border-color: #157C88; color: #fff;
  box-shadow: 0 3px 10px rgba(21, 124, 136, .32);
}
.kn { font-size: 9.5px; color: var(--zx-ink-3); }
.key.hit .kn { color: #fff; font-weight: 600; }
.piano-axis { display: flex; justify-content: space-between; margin-top: 3px; padding: 0 2px; }
.piano-axis span { font-size: 9.5px; color: var(--zx-ink-4); }
.vt-sel { margin-top: 10px; font-size: 11.5px; color: var(--zx-ink-2); }

.vl-go {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  margin-top: 14px; height: 38px; padding: 0 26px; border-radius: 999px;
  border: 0; cursor: pointer; font-size: 13px; font-weight: 600; color: #fff;
  background: linear-gradient(135deg, #1D8E99, #0E6470);
  box-shadow: 0 5px 16px rgba(21, 124, 136, .28);
}
.vl-go:disabled { opacity: .45; cursor: not-allowed; }
.vl-go:hover:not(:disabled) { transform: translateY(-1px); }

.upload-box {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 5px;
  height: 132px; border: 1px dashed var(--zx-line); border-radius: 10px;
  background: var(--zx-paper); cursor: pointer; color: var(--zx-ink-3); transition: .16s;
}
.upload-box:hover { border-color: var(--zx-jade); background: #fff; color: var(--zx-jade); }
.upload-box b { font-size: 12.5px; color: var(--zx-ink); font-weight: 500; }
.upload-box span { font-size: 10.5px; }

.rec-box { text-align: center; padding: 16px 0; }
.mic {
  width: 66px; height: 66px; margin: 0 auto; border-radius: 50%; border: 0; cursor: pointer;
  background: var(--zx-jade-pale); color: var(--zx-jade); display: grid; place-items: center;
  transition: .2s;
}
.mic.on { background: var(--zx-cinnabar); color: #fff; animation: pulse 1.2s infinite; }
@keyframes pulse { 50% { box-shadow: 0 0 0 14px rgba(181, 53, 42, .1); } }
.rec-box p { font-size: 11.5px; color: var(--zx-ink-3); margin-top: 10px; }
.rec-wave { display: flex; align-items: center; gap: 2px; height: 46px; margin-top: 14px; }
.rec-wave i { flex: 1; border-radius: 2px; background: linear-gradient(180deg, #46B3B8, #157C88); opacity: .55; }

/* 报告 */
.vl-report {
  background: linear-gradient(180deg, #FFFDF9, #F8F4E9);
  border: 1px solid #E9E1CE; border-radius: 12px; padding: 16px 17px;
  box-shadow: var(--zx-shadow-sm);
}
.rp-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.rp-head h3 { font-size: 14px; color: var(--zx-ink); }
.rp-head :deep(svg) { color: var(--zx-ink-3); cursor: pointer; }
.rp-range { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 14px; }
.rp-cell {
  background: #fff; border: 1px solid #EDE5D3; border-radius: 7px;
  padding: 8px 6px; text-align: center;
}
.rp-cell span { display: block; font-size: 9.5px; color: var(--zx-ink-3); }
.rp-cell b { display: block; font-size: 11.5px; color: var(--zx-ink); margin-top: 3px; }
.rp-block { margin-bottom: 14px; }
.rp-sub {
  display: flex; align-items: center; gap: 5px;
  font-size: 11.5px; color: var(--zx-ink-2); font-weight: 600; margin-bottom: 8px;
}
.rp-sub :deep(svg) { color: var(--zx-gold); }
.mini-piano { display: flex; gap: 1.5px; }
.mini-piano i { flex: 1; height: 22px; border-radius: 1.5px; background: #E7EDE9; }
.mini-piano i.on { background: linear-gradient(180deg, #7FD3D6, #157C88); }
.mini-axis { display: flex; justify-content: space-between; margin-top: 3px; }
.mini-axis span { font-size: 8.5px; color: var(--zx-ink-4); }
.mini-legend { display: flex; gap: 12px; margin-top: 6px; }
.mini-legend span { display: inline-flex; align-items: center; gap: 4px; font-size: 9.5px; color: var(--zx-ink-3); }
.dot { width: 8px; height: 4px; border-radius: 2px; display: inline-block; }
.dot.jade { background: linear-gradient(90deg, #7FD3D6, #157C88); }
.dot.plain { background: #E7EDE9; }

.dim { display: flex; align-items: center; gap: 7px; margin-bottom: 6px; }
.dim span { width: 52px; flex: none; font-size: 10.5px; color: var(--zx-ink-2); }
.dim-bar { flex: 1; height: 5px; border-radius: 3px; background: #E9EDE7; overflow: hidden; }
.dim-bar i { display: block; height: 100%; border-radius: 3px; background: linear-gradient(90deg, #C9A15B, #157C88); }
.dim em { font-style: normal; width: 18px; text-align: right; font-size: 10px; color: var(--zx-ink-3); }

.style-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.style-tags span {
  font-size: 10.5px; padding: 4px 10px; border-radius: 999px;
  background: rgba(21, 124, 136, .09); color: var(--zx-jade);
  border: 1px solid rgba(21, 124, 136, .16);
}
.rp-cta {
  width: 100%; height: 38px; border-radius: 999px; border: 0; cursor: pointer;
  display: flex; align-items: center; justify-content: center; gap: 5px;
  font-size: 12.5px; font-weight: 600; color: #2A2414;
  background: linear-gradient(135deg, #E4CB92, #C9A15B);
  box-shadow: 0 5px 16px rgba(201, 161, 91, .32);
}
.rp-cta:hover { transform: translateY(-1px); }
.rp-empty {
  text-align: center; padding: 22px 10px; font-size: 11.5px; color: var(--zx-ink-3);
}
.rp-empty-ico {
  width: 40px; height: 40px; margin: 0 auto 8px; border-radius: 50%;
  display: grid; place-items: center; background: rgba(21, 124, 136, .1); color: var(--zx-jade);
}

/* 档案 */
.profiles { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
.profile {
  display: flex; flex-direction: column; align-items: flex-start; gap: 3px;
  padding: 11px 13px; border-radius: 10px; cursor: pointer; text-align: left;
  background: #fff; border: 1px solid var(--zx-line); transition: .16s;
}
.profile:hover { border-color: rgba(21, 124, 136, .35); }
.profile.on { border-color: var(--zx-gold); background: #FFFDF8; }
.p-ico { color: var(--zx-jade); }
.profile b { font-size: 12.5px; color: var(--zx-ink); font-weight: 500; }
.profile small { font-size: 10px; color: var(--zx-ink-3); }
.profiles-empty {
  grid-column: 1 / -1; display: flex; align-items: center; gap: 7px;
  padding: 16px 18px; border-radius: 10px; border: 1px dashed var(--zx-line);
  font-size: 12px; color: var(--zx-ink-3); background: rgba(255, 255, 255, .5);
}

@media (max-width: 1100px) {
  .vl-body { grid-template-columns: 1fr; }
  .profiles { grid-template-columns: repeat(3, 1fr); }
  .entries { grid-template-columns: 1fr; }
}
</style>
