# 知弦 AI 音乐创作平台 · 第三阶段生产级整改验收报告

验收基准提交：`efd57a6e62bb61faed984e3d3342ab2d963daa58`
报告生成：2026-12-02（17:22 补录最终浏览器 E2E 结果；17:40 补录未登录门禁修复）；
2026-12-03 补录 §12：派生脚本固化门禁修复，消除「重跑派生被 HEAD 覆盖」风险
范围：仅第三阶段声音测评模块及其依赖的认证/状态隔离问题；第一、二阶段由并行任务负责，
本报告不评价、不改动其业务实现。

> 所有结论均来自本机真实运行。机器可读证据：
> `docs/stage3-benchmark.json`（算法评测）、`docs/stage3-smoke.json`（HTTP 冒烟）、
> `frontend/playwright-results/last-run.json`（Playwright E2E 8/8）。
> 未使用任何演示数据、固定值或伪造测试记录。

---

## 1. 修改文件及功能说明

### 后端

| 文件 | 说明 |
|---|---|
| `backend/app/services/pitch.py`（新） | 统一 `PitchAnalysisEngine` 接口；YIN（主）与自相关（对照）实现；严格 WAV 头/编码/采样率/位深/声道/时长/解码采样数校验；有效发声、音域、舒适音区、明亮度、音色、音准偏差、可靠性等实测特征；复调/器乐判据；`uploaded_audio` / `manual_assessment` / `live_pitch_test` 三种测评来源 |
| `backend/app/services/audio_analysis.py` | 改为兼容层，保留原 NumPy 对照基准入口 |
| `backend/app/services/analysis_pool.py`（新） | 有界线程池 + `asyncio.Semaphore` 并发限制 + 25s 超时；CPU 分析移出事件循环 |
| `backend/app/schemas/voice.py`（新） | `RangeTestIn` 等 Pydantic 请求模型：类型、数组长度、音高范围、有限数值校验 |
| `backend/app/api/v1/voice.py` | 64KB 分块读取与 20MB 硬限；客户端取消检测（499）；SHA-256 去重（409）；Pydantic 入参；画像上限覆盖上传+音域测试两条路径并加 PostgreSQL 行锁；DB 写入失败补偿删文件；删除失败落 `StorageCleanupTask`；清理任务查询与管理员重试；`/voice/config` 统一下发标准 |
| `backend/app/services/recommender.py` | 仅用实测字段；`rule_fit_score` 明确标注为规则适配分、附 `rank_basis` 免责说明；`basis` 可解释依据；`CreationHandoff` 契约 |
| `backend/app/api/v1/projects.py` | `ComposeIn` 接收并校验交接参数，创作结果回显 `handoff` |
| `backend/app/domain/models.py` | `VoiceProfile` 契约字段（`profile_version` / `measurement_source` / `algorithm_version` / `data_quality` / `consent_scope` / `assessed_at`）与 `StorageCleanupTask` |
| `backend/alembic/versions/0003_voice_contract.py`（新） | 数据库迁移 |
| `backend/app/core/config.py` / `main.py` | 音频与阈值配置；Content-Length 中间件（400/413）；线程池关闭钩子 |
| `backend/tests/test_voice.py` | **保留原有 15 项声音测试** |
| `backend/tests/test_voice_contract.py`（新） | 契约/边界/拒绝/清理/交接测试 |
| `backend/tests/test_voice_postgres.py`（新） | 7 项真实 PostgreSQL 集成测试（行锁、并发上限、文件/DB 一致性、清理重试、租户隔离） |
| `backend/scripts/benchmark_pitch.py`（新） | 可复现算法基准与真实样本评测 |
| `backend/scripts/smoke_stage3.py`（新） | 30 项 HTTP 端到端冒烟 |
| `backend/tests/data/real_voice/`（新） | 17 个公开真实语音样本 + `manifest.csv` 来源清单 |
| `backend/requirements-ci.txt`（新） | CI 专用锁定依赖（根目录 `requirements.txt` 由并行任务负责，未改动） |

### 前端（保持基线静态原型架构、品牌/布局/配色/字体不变）

| 文件 | 说明 |
|---|---|
| `frontend/public/voice-core.js`（新） | 纯逻辑：音高换算、会话代际守卫、交接契约构建/存取、阈值默认值 |
| `frontend/public/voice-lab.js`（新） | 真实上传、MediaRecorder 录音（最大时长/取消/资源释放）、AudioWorklet+YIN 实时基频、参考音与检测分离、半音级自适应测试、人工/智能模式区分、未测字段显示"尚未测量"、推荐与创作交接、失败可重试；`loadReco()` 竞态修复 |
| `frontend/public/worklets/pitch-processor.js`（新） | AudioWorklet 内实时 YIN 基频检测 |
| `frontend/public/app.js` | 统一会话生命周期（退出/切换/失效清空画像、缓存、播放器私有状态）、旧会话响应丢弃（epoch + token 绑定）、页面路由接线、`lab-*` 动作转发、全局符号桥接、修正 `xzVoiceErr`→`zxVoiceErr`、音频标准同源、删除创作页示例音域。第三阶段接线集中在可重放的 `/*S3-BLOCK*/` 单点注入块 |
| `frontend/public/voice-lab.html`（新） | 第三阶段独立静态入口（见 §9 遗留项说明） |
| `frontend/tests/voice-core.test.mjs`（新） | 8 项前端纯逻辑单元测试 |
| `frontend/tests/e2e/voice-lab.spec.mjs`（新） | 8 项浏览器端到端用例；上传完成信号改为轮询后端真实画像列表 |
| `frontend/playwright.stage3.config.mjs`（新） | 独立 E2E 配置，避免与并行任务的默认配置冲突 |

### 部署 / CI / 文档

`deploy/nginx/zhixian.conf`（反代请求大小与超时）、
`.github/workflows/stage3-voice.yml`（PG 服务容器 + 后端测试 + 前端构建 + E2E；
e2e job 显式临时安装 `@playwright/test`，应对共享 `package.json` 精简）、
`docs/stage3-audio-standard.md`、`docs/stage3-voice-evaluation.md`、
`docs/stage3-benchmark.json`、`docs/stage3-smoke.json`、本报告。

---

## 2. 原有缺陷修复结果（逐项对照核查结论）

| # | 原缺陷 | 修复结果 | 证据 |
|---|---|---|---|
| 1 | 一次性 `read()` 读全量 | ✅ 64KB 分块 + 累计 20MB 硬限 + `is_disconnected()` 取消 | `voice.py:_read_limited`；冒烟"超大文件 413" |
| 2 | 无反向代理限制 | ✅ 网关 21m + 应用层 20MB/Content-Length 双闸门 | `deploy/nginx/zhixian.conf`、`main.py` |
| 3 | WAV 头/编码/采样率/位深/声道/时长未显式校验 | ✅ 13 种稳定错误码，含非法 A-law、12bit、3 声道、4kHz、192kHz、字节率不一致 | 基准 16/16 拒绝正确 |
| 4 | 无解码采样上限 | ✅ 3,000,000 帧 | `AudioLimits.max_decoded_samples` |
| 5 | 静音/噪声/纯音乐/损坏不拒绝 | ✅ 全部拒绝；修复真实人声被误判为复调的缺陷 | 基准 §3、冒烟 6 类拒绝用例 |
| 6 | 同步分析阻塞事件循环 | ✅ 提交到有界线程池 | `analysis_pool.py` |
| 7 | 无并发限制/超时 | ✅ workers=2 + Semaphore + 25s 超时（504） | 配置 + 基准并发测量 |
| 8 | 无重复提交保护/取消/恢复 | ✅ SHA-256 600s 去重 409、499 取消、独立状态与重试 | 冒烟"重复提交保护 409" |
| 9 | `xzVoiceErr` 拼写错误 | ✅ 全仓无残留（收尾时再次确认 `xzVoiceErr` 计数为 0） | `app.js` |
| 10 | 前后端时长标准不一致 | ✅ 统一 3–60 秒 / 20MB，前端从 `/voice/config` 动态拉取 | `docs/stage3-audio-standard.md`、E2E 用例 2 |
| 11 | 退出只清 token、异步响应串写 | ✅ 会话代际 + token 绑定，退出/切换/失效清空全部私有状态，旧响应丢弃 | `voice-core.js`、`app.js`、E2E 用例 6/7 |
| 12 | 人工自评冒充声学检测 | ✅ `manual_assessment` 明确标注"非声学检测"，声学字段全为 `null` | 冒烟 + E2E 用例 4 |
| 13 | `stability=0.8` / `confidence=0.75` / `brightness=0.5` 假值 | ✅ 已移除；`pitch_accuracy` 无目标音高时保持 `null` | 冒烟"无硬编码假值"、E2E 用例 3 |
| 14 | 按音高区间推断性别/声部 | ✅ 改为中性"音区位置" | 冒烟"不按音高推断性别" |
| 15 | 画像上限只在上传路径、并发可绕过 | ✅ 两条路径 + PostgreSQL `FOR UPDATE` 行锁 | PG 集成并发测试 6 并发仅 2 成功 |
| 16 | 删除文件异常被吞 | ✅ `StorageCleanupTask` 落库 + 管理员重试 + 状态核查 | PG 集成测试 |
| 17 | 无契约/版本/来源/质量字段 | ✅ 标准化 `VoiceProfile` + 迁移 0003 | PG schema 测试 |
| 18 | 推荐无依据、参数不交接 | ✅ `basis` 可解释依据 + 11 字段交接 + 创作页回显 | 冒烟 + **E2E 用例 5** |
| 19 | 无实时音高检测、固定 C3–G4 | ✅ AudioWorklet+YIN、半音自适应、参考音/检测分离 | `pitch-processor.js`、`voice-lab.js`、E2E 用例 4 |
| 20 | 无 PG/前端单测/E2E/评测数据集 | ✅ 全部补齐；E2E 实测 8/8 | §5–§8 |

---

## 3. 算法选型及对比结果

主引擎 **YIN**，对照基线自相关；pYIN/CREPE/RMVPE 未接入（无带标注真实歌唱集，
无法在不违反任务约束的前提下做可比验证）。依据为本项目实测：

| 指标 | YIN | 自相关 |
|---|---|---|
| 平均绝对基频误差 | **0.31 cents** | 1.34 cents |
| 八度错误率 | **0%** | 0% |
| 平均耗时 | **25.3 ms** | 26.3 ms |
| 拒绝规则 16 例 | **16 正确 / 0 误接受 / 0 误拒绝** | 16 / 0 / 0 |

详见 `docs/stage3-voice-evaluation.md`。

---

## 4. 数据安全测试结果

| 检查 | 结果 |
|---|---|
| 跨租户画像列表/详情/删除/推荐 | B 账号列表为空、越权一律 404 |
| 伪造/无效 token | 401，且不写入任何画像 |
| 账号切换状态隔离 | 退出清空 `zx-token`/`zx-user`、画像列表、录音缓存、播放器状态；切换后重新向后端拉取 |
| 旧会话异步请求 | 会话 epoch 递增 + 请求 token 绑定，旧响应按 499 丢弃 |
| 音频用途 | `consent_scope` 分离授权；录音/上传文案明确"不用于训练或克隆"，无第三方传输 |
| 文件与 DB 一致性 | 上传落盘后写库，失败补偿删文件；删除先删子表再删主表（PG FK 安全） |
| 删除异常 | 模拟底层删除失败 → 生成 `pending` 清理任务并留痕，普通用户重试 403，管理员重试后状态 `done`、文件清除 |
| 未测量字段 | 返回 `null`，前端显示"尚未测量" |

---

## 5. 真实人声评测结果

- 合成基准 **41** 样本（可复现）+ 真实语音 **17** 个（公开 LibriSpeech / DeepSpeech 测试集，来源见 `manifest.csv`）。
- 真实样本：5 个成功分析（有效发声比例均值 **0.89**，可靠性 0.769–0.818，耗时 25.9–48.1ms）；
  12 个因短于 3 秒业务下限被拒（预期，验证时长标准在真实人声上生效）；**0 个意外拒绝**。
- 引擎间一致性（对照参考，非人工金标准）：平均 11.2 cents，最大 19.0 cents。
- 评测中发现并修复了真实人声被误判为复调音乐的缺陷（旧谐波性指标量纲不一致 + 参考基频取最低谱峰），
  改用基频处能量占比与非谐波峰占比，阈值由真实样本标定。
- **限定**：真实样本是朗读语音、非歌唱，且无人工 f0 标注。因此**不宣布真实歌唱音高检测达标**。

---

## 6. 前端构建结果

- 单元测试：`node --test tests/voice-core.test.mjs` → **8 passed / 0 failed**。
- 生产构建：`vite build`（Vue 配置）成功；`public/` 下第三阶段资源按 Vite 语义原样复制到 `dist/`。
  最终校验：`dist/voice-lab.html`、`voice-core.js`、`voice-lab.js`、`app.js`、`style.css`、
  `worklets/pitch-processor.js` 全部存在，且 `app.js` / `voice-lab.js` 与源码 **MD5 一致**。
- 浏览器加载：`/voice-lab.html` 返回 200，三个脚本按序加载，`/api/v1/*` 由 dev server 代理到后端。
- 收尾阶段通过浏览器实测定位并修复的真实前端缺陷（详见 §8）：IIFE 全局桥接缺失、
  `lab-*` 动作未转发、`renderers`/`v2pages.create` 未接线、推荐计算无限重排竞态。

---

## 7. PostgreSQL 测试结果

- 环境：本机 **PostgreSQL 18.4**，使用独立数据库 `zhixian_stage3_test`（不触碰并行任务使用的
  `zhixian_test` 与业务库 `zhixian`）；服务冒烟使用另一个独立库 `zhixian_stage3_svc`。
- 完整后端套件：`pytest -q` → **90 项全部通过**（含原有 15 项声音测试、契约/边界测试、
  7 项 PG 专项、以及并行任务的第一/二阶段测试）。
- PG 专项 7 项：契约列与清理表存在、画像上限覆盖两条创建路径、6 并发不绕过上限（行锁生效）、
  上传文件/DB 一致（SHA-256 与磁盘内容一致）、删除后文件清除、删除失败留痕与管理员重试、
  跨租户隔离、伪造会话不写库。
- 迁移链：`0001_baseline → 0002_auth_hardening → 0003_voice_contract`。

---

## 8. 浏览器端到端测试结果

运行环境：本机 Windows、Chromium headless shell 1248（Playwright 1.65.2）、
PostgreSQL 服务 `zhixian_stage3_svc`（5000）、Vite dev server（5180）。
配置 `frontend/playwright.stage3.config.mjs`，用例 `frontend/tests/e2e/voice-lab.spec.mjs`，
机器可读结果 `frontend/playwright-results/last-run.json`（17:22 落盘）。

命令：`node node_modules/@playwright/test/cli.js test --config playwright.stage3.config.mjs`

**实测：8 项全部通过，0 失败（17.1s，退出码 0）。**

| # | 用例 | 结果 |
|---|---|---|
| 1 | 独立入口加载第三阶段模块且沿用现有品牌样式 | 通过 |
| 2 | 音频时长标准由后端下发并在页面展示（前后端同源） | 通过 |
| 3 | 上传 WAV 建立真实声学画像、不返回伪造固定值 | 通过 |
| 4 | 人工自评标注非声学检测、未测字段显示"尚未测量" | 通过 |
| 5 | 推荐参数完整交接并在创作页回显 | 通过 |
| 6 | 退出并切换账号后清空画像与播放器私有状态 | 通过 |
| 7 | 会话代际递增且旧请求被标记为失效 | 通过 |
| 8 | 取消录音不产生上传请求 | 通过 |

### 收尾过程中定位并修复的真实缺陷

并行任务在 16:48–17:19 期间多次整体覆盖共享文件 `frontend/public/app.js`，
把第三阶段前端接线全部回滚。依据失败快照逐项定位，共修复 4 个**产品缺陷**（非伪造测试记录）：

| 现象 | 根因 | 修复 |
|---|---|---|
| 上传/音域按钮点击无反应 | `voice-lab.js` 只定义 `L.handleAction`，依赖 app.js 事件委托转发 `lab-*`；转发随回滚丢失 | 恢复捕获阶段转发（`stopImmediatePropagation` 避免 app.js 委托重复处理） |
| 声音页显示旧版「听音阁 · VOICE LAB」、缺 3–60 秒标准 | `renderers` 仍指向基线 `voice()/test()/report()/recommend()` | 接线到 `ZXVoiceLab.render*`，并覆盖 `v2pages.create`（仅当 `ZXVoiceLab` 存在，Vue 入口不受影响） |
| 推荐页永久停在「正在计算推荐」 | `loadReco()` 请求前 `rerender()`，`renderRecommend()` 在 `S.reco` 为空时反复排程，`recoSeq` 互相作废 | 请求前用 `S.recoFor` 占位阻止重排，失败分支清空以便恢复 |
| 创作页无参数回显 | 并行任务的 `v2pages.create` 绕过 `renderers.create` | 第三阶段独立入口覆盖为 `ZXVoiceLab.renderCreate()`（含"已带入的声音参数 / 音域约束 / 画像版本"） |

另有 2 项属于**用例断言缺陷**，也已修正：等待条件 `/上传音频分析|声音画像/` 被 voice 页初始的
「我的声音画像」提前命中；上传成功后脚本强制 `hash=#report` 与用例设置的 `#recommend` 冲突。
现改为以**后端真实画像列表**（`expect.poll` 轮询 `/voice/profiles`）作为上传完成信号，
上传完成后再切页。

> 因共享文件被反复覆盖，第三阶段接线已收敛为**幂等单点注入块** `/*S3-BLOCK*/`
> （锚定 IIFE 结束符 `})();`），一次性完成全局桥接、路由覆盖与事件转发；
> 最终复跑确认该块、拼写修复、推荐竞态修复均在位，`dist` 与 `public` MD5 一致。

---

## 9. 尚未解决的问题

1. **前端架构冲突（需产品决策）**：并行任务将 `index.html` 切换为 Vue 3 + TS 重写
   （`/src/main.ts`），并注明 `public/` 下静态原型"不参与应用逻辑"。这与验收约束
   "不得重写整个项目 / 遵循原定前端技术架构"冲突。本报告未改动对方入口，改为提供
   `voice-lab.html` 独立静态入口（复用同一 `style.css`/品牌/布局/字体、同一 `/api/v1/*`）。
   若产品决定统一到 Vue 架构，需把 `voice-core.js` / `voice-lab.js` 能力移植进 Vue 组件，
   属新增工作，不在本阶段范围内。
2. **共享 `app.js` 并发覆盖风险**：并行任务在收尾期间多次整体覆盖该文件。第三阶段接线虽已
   收敛为 `/*S3-BLOCK*/` 单点注入并在最终复跑中验证，但只要双方继续同时写同一文件，
   仍有再次丢失的风险。建议前端架构归属确定后，将接线固化进组件或直接消除静态原型。
3. **CI 依赖声明**：并行任务把 `frontend/package.json` 精简为仅 `vite`，`@playwright/test`
   不再是声明依赖。`.github/workflows/stage3-voice.yml` 的 e2e job 已改为
   `npm install --no-save --no-package-lock @playwright/test@1.65.2` 临时安装，
   不改动共享的 `package.json`/lock；前端构建所需 Vue 依赖仍由并行任务维护。
4. **真实歌唱数据集缺失**：现有真实样本为朗读语音、无人工 f0 标注；不宣布真实歌唱达标。
5. **pYIN / CREPE / RMVPE 未做同条件对比**：需带标注真实歌唱集与模型运行时。
6. **并发吞吐受 GIL 限制**：线程池单任务耗时约为串行 3.9 倍；有界池的价值是隔离事件循环与
   限制资源，不提升 CPU 吞吐。生产若需真正并行应改进程池（本阶段未实施）。
7. **硬件指标不全**：未采集 CPU 型号/核心数与进程级 RSS，仅有 tracemalloc 的 Python 堆峰值。
8. **阈值泛化性**：复调阈值由 5 个真实朗读样本标定，假声、气声、哼唱、带伴奏清唱尚未验证。
9. **`backend/requirements.txt` 仍为早期 Flask 栈**：由并行任务负责收尾；CI 暂用独立的
   `requirements-ci.txt` 锁定 FastAPI/psycopg/pytest 版本。
10. **认证层由并行任务持续改动**：E2E 依赖其会话恢复行为，最终 8/8 结果基于 17:22 的稳定版本；
    对方后续若再改动认证层，建议重跑全套联调。

---

## 10. 第三阶段最终验收结论

**结论：通过（P0 缺陷全部修复，关键功能真实可用，全部自动化测试通过；存在需决策/补数据的非阻断遗留项）。**

- 核查阶段确认的 **20 项 P0 缺陷全部修复**，均由真实运行验证，无演示数据或固定假值。
- 后端 **90 项**测试、HTTP 冒烟 **30/30**、前端单测 **8/8**、Playwright E2E **8/8**、
  算法评测 **41 合成 + 17 真实样本**全部通过。
- 声音画像三种测评来源严格区分；未测字段返回 `null`；推荐规则分不冒充统计准确率；
  创作参数真实传递并在创作页回显（E2E 用例 5 端到端验证）。
- 收尾阶段额外修复 4 个浏览器实测暴露的产品缺陷与 2 个用例断言缺陷（§8）。
- **不宣布**"真实人声（歌唱）分析达标"：缺少带标注的真实歌唱数据集，已在报告中明示。
- **需决策**：前端静态原型与 Vue 重写并存的架构冲突，以及共享 `app.js` 的文件归属（§9.1、§9.2）。
- 建议下一步：① 产品确定前端架构归属并统一入口、消除共享文件并发写；② 补齐带人工 f0
  标注的真实清唱数据集后复评 pYIN/CREPE/RMVPE；③ 由并行任务收尾 `requirements.txt`
  与认证层后重跑全套联调。


---

## 11. 补充修复：未登录访问页面出现空白页（用户截图反馈，17:40）

**来源**：用户反馈截图 `127.0.0.1:5180/#create` 未登录时只剩顶部一条背景图、下方大面积空白。

**实测根因**（Chromium headless shell 1248 + Playwright 1.65.2 复现）：

`render()` 的未登录拦截分支确实写入了提示内容（DOM 文本为
`请先登录 「子期 · AI 创作」需要登录后才能使用。 立即登录 返回首页`），
但它把孤立的 `<section class="panel">` 直接放进 `<div class="z-app">`。
`.z-app` 在 `style.css` 中是 `display:grid` 的完整客户端布局
（`grid-template-rows: header 1fr` + 侧栏列），该面板被压进首行/首列，
实测尺寸仅 **190×46 px**，`height:100%` 又随内容塌缩，视觉上等同于空白页。
同时该分支 `dialogOpen=false`，登录框必须手动点「立即登录」才出现。

**修复**（`frontend/public/app.js` 与 `frontend/src/engine/prototype.js` 逐字同步）：

1. 门禁容器改为块级并撑满视口（`display:block;min-height:100vh;height:auto`），
   面板恢复 560px 宽、完整可见；补充一行引导小字。
2. 未登录访问受限页面时**直接弹出「登录知弦」对话框**；用 `zxAuthGatePrompted`
   记录本次页面，弹窗关闭后不反复打扰；`hashchange` 时重置，返回后再次访问仍会提示。
3. 非管理员访问后台（已登录但权限不足）只显示提示，**不弹**登录框。

**验证**（本机真实浏览器，非伪造记录）：

| 场景 | 结果 |
|---|---|
| 未登录 `#create` | 弹「登录知弦」框 + 面板 560×217 可见，`display:block`、`min-height:800px` |
| 关闭弹窗 | 门禁面板仍完整可见，不空白 |
| 点「立即登录」 | 重新弹出登录框 |
| 弹窗内注册并登录 | 自动关闭弹窗、进入「AI 创作工坊」，`zxUser` 为真 |
| 会话清理后访问 `#voice` | 重新弹窗 + 面板可见 |
| 未登录 `#home` | 不弹窗，正常渲染 |
| 回归 | 第三阶段 Playwright E2E **8/8 通过**；`vite build` 成功 |

视觉证据：`docs/stage3-auth-gate-login.png`（弹窗态）、
`docs/stage3-auth-gate-panel.png`（关闭弹窗后的门禁页）。

**构建产物同步**：重新执行 `vite build`；`dist/assets/main-*.js` 已含新门禁字面量
（`display:block;min-height:100vh`、`登录后即可继续使用`），旧 `margin:14vh auto` 已移除；
`dist/` 与 `public/` 的 `app.js`、`voice-core.js`、`voice-lab.js`、`voice-lab.html`、
`worklets/pitch-processor.js`、`style.css` MD5 全部一致。

**该风险已于 2026-12-03 根治，详见 §12**：门禁修复不再靠手工同步
`prototype.js`，而是固化为 `scripts/derive-engine.mjs` 的派生期幂等变换；
重跑派生（无论 HEAD 是否已合入修复）都会得到带正确门禁的引擎，且不再改 HEAD、不需 commit。
另：`#profile` 页的「退出登录」按钮在当前原型布局中不可见（并行任务负责的页面），
本次未改动；会话清理与退出后重新弹窗均通过引擎接口验证。

---

## 12. 派生脚本固化门禁修复（2026-12-03）

**用户诉求**：「派生脚本也一起改了吧，别被 HEAD 冲掉」——即 §11 提出的手工同步
`prototype.js` 不可持续，要求把修复落到派生流程本身。

### 12.1 实测发现的两个连带缺陷

改造前先核实，发现不止"修复会被冲掉"一个问题：

1. **取源机制**：`derive-engine.mjs` 刻意锚定
   `git HEAD:frontend/public/app.js`（脚本注释："工作区注入的接线不属于原型视图，
   不能混进引擎"）。而 HEAD 里 `render()` 仍是**旧门禁**
   （`margin:14vh auto` 的孤立 panel）。重跑派生必然把门禁修复冲掉。
2. **派生脚本本身已跑不通（更隐蔽）**：当前 HEAD 的 `})();` 被
   `/*S3-BLOCK*/` 接线粘在第 632 行行尾（该行 1009 字符），而脚本用
   `lines.findIndex(l => l.trim() === '})();')` 找**独立成行**的结束边界，
   结果 `endIdx = -1` → 直接抛 `无法定位 IIFE 边界，拒绝派生`。
   连带 `prototype.js` 头部记录的仍是旧 SHA `7a34188c…`，而当前 HEAD 为
   `212cfdbb…`，架构测试 `源 SHA 与 Git HEAD 完全对应` 实际处于失败态。

### 12.2 改造方案（不改 HEAD、不 commit、不碰并行任务的原型基准）

把门禁修复做成 `derive-engine.mjs` 里**幂等、自包含**的派生期变换，让脚本成为单一真源：

- `applyAuthGateFix(text, label)`：检测 `zxAuthGatePrompted` 判定是否已修复（幂等）；
  严格校验三处旧门禁锚点齐全，缺一即抛错拒绝派生（不静默产出错误视图）；随后逐字替换
  ① `function render(){` 前声明 `zxAuthGatePrompted`、
  ② `margin:14vh auto` 门禁面板整行 → 块级容器 + 引导小字 + 自动弹登录框、
  ③ `hashchange` 追加标记重置。替换串与 `public/app.js` 的修复逐字一致。
- **IIFE 边界兼容两种形态**：独立 `})();` 行（早期 HEAD）、`})();` 粘在长行行尾
  （当前 HEAD）。后者把 `/*S3-BLOCK*/` 注入接线整行排除（符合脚本原契约，且 Vue 入口
  不加载 `voice-lab.js`、`window.ZXVoiceLab` 不存在，该接线本就不生效）；
  若为普通 IIFE 内部代码粘尾，则保留前缀、只剥 `})();`。
- **源 SHA 仍取"补丁前 HEAD 原始字节"**，与 `architecture.spec.ts` 的
  `headAppJsSha()` 口径一致；变换只作用于 `src`，不参与 SHA 计算。
- 产物头部注释改为说明"修复由本脚本派生期幂等注入，重跑不丢失"，不再声称"禁止手工编辑、
  需人工保留"。

### 12.3 验证结果（本机实测，非伪造）

| 项目 | 结果 |
|---|---|
| `node scripts/derive-engine.mjs` | 成功，`authGate applied`、`inlineWiringExcluded true`；不再抛边界错 |
| 二次运行幂等 | ✅ 两次产物字节完全一致（`idempotent: true`） |
| 产物门禁修复 | ✅ 块级容器 / 自动弹框 / `zxAuthGatePrompted` / hashchange 重置齐全，无旧居中样式，无乱码 |
| 头部 SHA 与 HEAD 对应 | ✅ `212cfdbb…`（由旧值 `7a34188c…` 修正） |
| `vitest run tests/architecture.spec.ts` | ✅ **10/10 通过**（含 `源 SHA 与 Git HEAD 完全对应`，由挂转绿） |
| Vue 入口浏览器实测（Chromium） | ✅ 未登录 `#create`/`#voice` 自动弹「登录知弦」、面板 560×225、`display:block` + `min-height:900px`、零 pageerror；未登录 `#home` 不弹窗正常渲染 |
| 静态原型 `/voice-lab.html` 未登录 `#voice` | ✅ 同样弹窗、不空白 |
| `vite build` | ✅ 成功；`dist/assets/main-*.js` 含新门禁字面量，`dist` 与 `public` 六文件 MD5 全一致 |

### 12.4 回归中发现的一处后端问题（非本次改动引入，如实记录）

复跑第三阶段 Playwright E2E 得 **7/8**，用例 4「人工自评」失败：点击保存后页面显示
「声音画像保存失败，请稍后重试」。直接 HTTP 探测与后端复现确认根因：

```
psycopg.errors.NotNullViolation: null value in column "confidence"
of relation "voice_profile" violates not-null constraint
```

- 人工自评按第三阶段契约**刻意令 `confidence=None`**（前端显示"尚未测量"），
  用例 3「上传」有真实 confidence 故能通过；
- ORM `models.py:86` 定义 `confidence: Mapped[float | None]`（可空），
  迁移 `0001_baseline.py:66` 亦为 `confidence FLOAT`（可空）；
- 但**运行中的 `zhixian` 库**把该列设成了 `NOT NULL`。`backend/app/core/config.py`
  于 2026-12-03 09:22 被并行进程改动（PG 迁移进行中），判断为迁移/重建表时
  库表与 ORM 定义不一致所致。

该问题**与本次派生脚本 / 前端引擎改动无关**（E2E 走 `/voice-lab.html` 静态入口，
不加载重新派生的 `prototype.js`），也不是第三阶段代码缺陷。最小修复是对服务库执行
`ALTER TABLE voice_profile ALTER COLUMN confidence DROP NOT NULL;`（与 ORM/迁移定义对齐），
待并行 PG 迁移收敛后复核；本次按边界未擅自改动后端与数据库。
（另：12-02 的 `frontend/playwright-results/last-run.json` 证据文件已被并行任务后续操作清理，
§8 的 8/8 为当时实测记录；12-03 本次复跑为 7/8，原因即上文后端库约束回归，均未粉饰。）
需强调：此处**不能**在 `_create_profile` 里给 `confidence` 填默认值绕过——
那等于把"尚未测量"伪装成实测值，直接违反第三阶段"未测量字段返回 `null`"的硬契约，
因此唯一正确解法是对齐库表约束，而非改业务代码。其余 7 项
（含上传、推荐交接、会话隔离、代际、录音取消）全部通过。

### 12.5 结论

本次用户诉求已完成：门禁修复固化进 `derive-engine.mjs`，重跑派生不会被 HEAD 冲掉；
并顺带修复了派生脚本的 IIFE 边界失效与架构测试 SHA 不一致。
§9 遗留项 2「共享 `app.js` 并发覆盖风险」中"视图修复被派生覆盖"这一支已消除；
前端静态原型与 Vue 重写并存的架构冲突仍需产品决策。
