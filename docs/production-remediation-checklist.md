# 知弦 · 生产整改清单（一~三阶段）

生成时间：2026-12-03 11:45（工作区核实）
核实基准：`git rev-parse HEAD` = `69d9b147d3096d34036a93c28a9d6352a90de96b`（main，与 origin/main 同步）
状态取值：未开始 / 整改中 / 待验证 / 已通过 / 验证失败 / 客观阻塞

---

## 0. 最高优先级阻塞项：工作区未提交修改（P0-00 前置裁决）

`git status` 显示 4 个文件存在未提交修改，其中 **`frontend/public/login-modal.css` 属于被锁定的样式文件**：

| 文件 | 差异规模 | 内容 | 性质 |
|---|---|---|---|
| `frontend/public/login-modal.css` | +7 行 | 1) `.zx-auth-field[hidden]{display:none}`；2) `.zx-auth .zx-auth-control input:not(...)` 提高特异性，压过全局 style.css 的 input 通配规则 | **锁定样式文件被修改**，需用户裁决是否为认可基线 |
| `frontend/public/login-modal.js` | +40 行 | 注册弹窗新增邮箱字段 | 功能修复，改的是登录弹窗脚本（非锁定 CSS） |
| `frontend/public/app.js` | +5/-2 | `onRegister` 透传 email | 功能修复 |
| `frontend/src/engine/prototype.js` | +9/-3 | 由 derive-engine.mjs 从工作区 app.js 重新派生 | 派生物同步 |

按任务书 §2.6：如最新提交与用户认可的视觉版本存在差异，必须列出差异并由用户裁决基线，不得自行决定。**该裁决完成前，阶段 0 不得开始。**

---

## 1. 逐项核实结果

| 编号 | 验收项 | 状态 | 核实证据（源码位置） |
|---|---|---|---|
| P0-00 | 样式及视觉资产保护 | **整改中（门禁已建立）** | ① 基线 `docs/visual-lock/baseline-manifest.json` 已生成（基线提交 88738ea，2 个 CSS + 107 个资源 SHA-256）；② `npm run verify:visual-lock` 已建立并通过（Modified:0/Deleted:0/Renamed:0/Unauthorized:0）；③ 页面截图基线 30 张已建立（1440/390 双视口）；④ 像素回归：29/30 字节级一致，首页 0 像素差异，全部页面 0 像素差异 |
| P0-01 | 移除原型业务引擎 | **整改中（第一批完成）** | 提交 2c8b45a：14 个客户端页面（home/explore/landing/home-compact/discover/search/profile/library/favorites/albums/history/playlist/player/player-night）已由真实 Vue 组件渲染，引擎对这些页面退出渲染链路（body[data-zx-vue-page] 标记）；引擎仍渲染 22 个页面（声音实验室/创作链/管理后台/会员中心），待第二批迁移后彻底移除 |
| P0-02 | Vue 正式组件化 | **整改中（第一批完成）** | 已建 layouts/UserLayout.vue（v2render 原位移植）+ views/ 11 个真实视图组件 + components/ 共享组件（ZIcon/ZHero/ZFeatures/ZSection/ZSongList/FontPanel）+ stores（catalog/player/ui/auth）+ lib（icons/actions）；DOM 经探针比对与引擎逐标签一致 |
| P0-03 | 统一路由及权限 | **整改中** | 自定义 no-slash hash History（URL 保持 #home 格式，兼容别名/无效路由兜底）；真实权限边界（UserLayout 布局层判断 meta.level，未登录渲染 GateView 且 URL 不变，登录后回目标页）；voice-lab.html 独立入口待处理；createMemoryHistory 已移除 |
| P0-04 | 单一认证状态真源 | **验证失败** | `api/session.ts` 与引擎均读写 `localStorage['zx-token'] / ['zx-user']`（Access Token 持久化，任务书禁止）；注释自述「Access Token 的内存化需同步改造引擎…保留引擎存储作为兼容层」 |
| P0-05 | 认证生命周期 | **验证失败** | 前端无 `/auth/refresh` 调用（全仓 grep 无命中）；axios 401 仅 `clearSession()`，无单飞刷新、无重试放行；无多标签页会话同步机制 |
| P0-06 | Refresh 并发安全 | **整改中** | 行锁 `with_for_update` + `replaced_by` 轮换链 + `arrived_at` 已实现；但 `auth.py:315-319` 仍保留任务书点名禁止的恒成立判断：`grace_start = last_used_at - timedelta(...)` 后判断 `last_used_at >= grace_start`（恒真死代码，须删除并以真实时间条件替代） |
| P0-07 | 权限及租户隔离 | **待验证** | AuthContext/RBAC/审计存在；需补权限矩阵与越权测试 |
| P0-08 | 声音实验室正式集成 | **未开始** | voice-core.js / voice-lab.js 在 `public/`，经引擎 `lab-*` 转发接线；正式入口进入声音实验室仍依赖引擎派生链路 |
| P0-09 | 历史数据库回归 | **待验证** | `models.py:86` `confidence: Mapped[float \| None]`（ORM 已允许 null）；`0001_baseline.py` 即 `confidence FLOAT`（可空）；**未发现针对历史 NOT NULL 约束的专项修复迁移**（0002/0003/0004 均未涉及），需对真实历史库验证是否存在该约束及 7/8 E2E 是否复现 |
| P0-10 | 测评数据真实性 | **待验证** | `measurement_source` 三源契约已有（pitch.py / recommender.py）；需按 §16 逐项审计 |
| P0-11 | 真实歌唱算法评测 | **客观阻塞** | 需≥200 段合法授权真实歌唱数据集（≥20 位演唱者、可信基频标注）；现有基础仅为 41 组合成测试 + 17 个朗读样本（`backend/tests/data/real_voice/`），数据来源未解决。benchmark 框架 `scripts/benchmark_pitch.py` 已有 |
| P0-12 | 音频分析资源硬限制 | **整改中** | 已有：analysis_pool.py 有界线程池 + Semaphore + 25s 超时、64KB 分块 + 20MB 硬限、Content-Length 中间件；缺：等待队列硬上限、内存限制、多 Worker 资源控制、指标告警 |
| P0-13 | 浏览器资源生命周期 | **待验证** | voice-lab.js 自述有 MediaRecorder/录音取消/释放；需逐项核验页面切换、退出登录、账号切换的统一释放 |
| P0-14 | 推荐及创作联动 | **待验证** | CreationHandoff 契约已实现（recommender.py / projects.py）；需走正式 Vue 页面真实闭环验证 |
| P0-15 | 数据库迁移完整性 | **待验证** | 0001~0004 四个迁移存在；未做空库/旧库/中断恢复等场景测试；`/api/ready` 依赖核查待确认 |
| P0-16 | 文件存储事务一致性 | **整改中** | 已有 StorageCleanupTask + 删除失败补偿；需验证同事务性、幂等、重试退避、巡检 |
| P0-17 | Git 敏感数据清理 | **验证失败** | `git ls-files backend/storage` 确认 6 个运行时 WAV 已提交（voice-samples/36e6… 等）；`.gitignore` 未覆盖 `backend/storage/voice-samples/`；历史提交中是否含其他敏感信息待扫 |
| P0-18 | 生产依赖与部署一致性 | **待验证** | deploy/nginx/zhixian.conf、requirements-ci.txt 存在；干净环境安装、密钥校验、健康/就绪检查未验证 |
| P0-19 | 安全发布门禁 | **未开始** | 现有 CI 仅 stage3-voice.yml（PG 测试+构建+E2E）；无依赖漏洞扫描、敏感信息扫描、Git 历史凭证扫描 |
| P1-01 | 登录限流及可信代理 | **待验证** | `core/rate_limit.py login_limiter` 存在；多实例共享限流（Redis）与故障策略待确认 |

## 2. 缺失的任务书交付物

- `docs/production-remediation-checklist.md`（本文件，已建立，需持续维护）
- `docs/visual-lock/baseline-manifest.json`
- `frontend/scripts/verify-visual-assets.mjs` + `npm run verify:visual-lock`
- `docs/production-acceptance/` 全套 14 份验收报告 + evidence-manifest.json
- 正式入口（非 voice-lab.html）的 Playwright E2E 套件与全页面视觉回归

## 3. 当前状态结论

前一阶段整改采用了「保守消除空壳」策略：保留派生引擎作为视觉层、Vue 只做壳。该策略与本次任务书 P0-01/P0-02/P0-03 直接冲突，**必须重做真实的原位组件化迁移**。后端认证与声音服务基础较好（约半数项为「整改中/待验证」），前端架构是最大缺口。
