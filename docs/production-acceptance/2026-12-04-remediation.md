# 知弦 AI 前三阶段整改复验

**整体生产验收未通过。** 整改工作区基于 `1957d189977eb5f2bcbac84368822bea28442b09`，视觉锁基线为 `88738ea8017f3e968f12903a85ddf891ad2d5d89`。当前正式 Vue 构建产物为 `assets/main-Bz_-0JfA.js`，SHA-256 为 `c7f8509e415bb2b95119533cd36568bb7f3773a60c8523577726dff224199cbd`。Git 提交由用户负责。

## P0 复验矩阵

| 编号 | 结论 | 本轮证据与缺口 |
| --- | --- | --- |
| P0-00 | 已验证 | 最新正式 dist 在历史 Edge 和匹配的测试账号资料下复现 37 路由 × 5 视口。140 张字节一致，26 张像素零差异，10 张逐像素匹配旧报告的差异位置，9 张为已确认的业务变化。原有 CSS 和视觉资产 SHA-256 锁定均通过。 |
| P0-01 | 已验证 | Vue 产物通过 FastAPI 提供，入口包含正式构建模块，架构用例校验旧引擎退出正式入口。 |
| P0-02 | 已验证 | 37 个现有路由保留，采集核验正式 Vue 标记、模块路径和已登录布局。 |
| P0-03 | 已验证 | 路由权限矩阵、正式入口未登录门禁和管理员门禁断言通过。 |
| P0-04 | 已验证 | Access Token 内存化，账号切换清除业务状态，真实迟到画像查询、推荐、上传结果被丢弃。 |
| P0-05 | 已验证 | 最终正式浏览器复验在双 API worker 下覆盖桌面与移动端注册、登录、重载恢复和注销撤销。 |
| P0-06 | 已验证 | 实等 60 秒令牌过期，常规跨标签广播人为延迟 1 秒，三标签成功读取且浏览器只发送一次刷新。Windows 专项三轮、Windows 和 Linux 正式服务全量均通过。后端 PostgreSQL 测试覆盖轮换、撤销及 Origin/坏 Cookie 路径。 |
| P0-07 | 已验证 | PostgreSQL 测试覆盖权限、跨租户资料访问和伪造令牌拒绝。真实浏览器覆盖 A 建画像后退出、B 登录及旧响应竞态。 |
| P0-08 | 已验证 | 正式 Vue 实时智能测评、人工自评、上传、网页录音均完成浏览器业务回归。 |
| P0-09 | 已验证 | 在真实 PostgreSQL 建立历史库并逐步迁移，保留历史记录，人工自评 `confidence` 为 `NULL`。 |
| P0-10 | 已验证 | 浏览器覆盖三种测量来源、未测字段和不同 MIDI 画像。实时提交捕获 `confidence`、`duration`、`cents`，后端验证来源和算法版本。 |
| P0-11 | 未通过 | 四个算法均实测 vocadito 40 段及 VocalSet 200 段、20 位歌手。仍缺此前冻结的性能通过线。VocalSet 的逐帧标注含 pYIN 依赖。最新版仍将 28 段达到时长门槛的独唱判为疑似复调，36 个真人清唱与吉他混合样本中接受了 30 个。 |
| P0-12 | 已验证 | 超长流式请求返回 413，双 worker 压测验证上传准入及恢复。独立子进程 2.58 秒内回收用于验证 2.5 秒运行期限，关闭专项耗时 0.051 秒，许可均可重新获取。Windows Job Object 和 Linux `RLIMIT_AS` 均以 192 MiB 限额拒绝 256 MiB 分配，默认限额下正常上传。 |
| P0-13 | 已验证 | 浏览器验证取消录音和迟到的麦克风流零上传、录音确认后上传、会话切换不会继续使用旧录音。 |
| P0-14 | 已验证 | 正式浏览器检查全部 13 个交接字段，创作页应用题材、曲风、BPM 和调性。后端测试版本与归属。 |
| P0-15 | 已验证 | Alembic 到 `0008_readiness_contract`。结构探针检查原有 0006 漂移范围和关键表类型、空值约束、外键、索引、唯一约束及历史用户名。 |
| P0-16 | 已验证 | 独立进程在事务提交后以状态 74 退出。重启后持久化任务删除音频，状态转为 `done`。 |
| P0-17 | 部分验证 | Git 当前索引无 `voice-samples` 文件，历史树仍有 6 个运行时音频路径。 |
| P0-18 | 已验证 | Windows 新 Python 3.13 虚拟环境及 Linux Python 3.13 容器均实际安装并通过 `pip check`，生产 API 提供正式 Vue dist。独立 PostgreSQL 停机和恢复期间，健康保持 200，就绪按 200、503、200 切换。真实 Redis 暂停期间多实例登录和就绪返回 503，Redis 恢复后回到 200。 |
| P0-19 | 部分验证 | npm 高危门禁、Python 依赖审计及凭证扫描通过。修复 `actionlint` 查出的 8 处非法工作流表达式，两份工作流本地语法检查通过。整改工作区暂无远端运行记录。 |

## 实际执行记录

| 命令或场景 | 总数 | 通过 | 失败 | 跳过 | 耗时 | 退出码 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `npm ci`，隔离副本 | 1 | 1 | 0 | 0 | 未记录 | 0 |
| `npm run typecheck` | 1 | 1 | 0 | 0 | 2.87 秒 | 0 |
| `npm test` | 17 | 17 | 0 | 0 | 2.15 秒 | 0 |
| `node --test tests/voice-core.test.mjs` | 8 | 8 | 0 | 0 | 0.39 秒 | 0 |
| `npm run build`，整改正式产物 | 1 | 1 | 0 | 0 | 未记录 | 0 |
| `npm run verify:visual-lock` | 1 | 1 | 0 | 0 | 约 1.1 秒 | 0 |
| `pytest -q --junitxml=pytest-final.xml`，本机 PostgreSQL 18.4 | 112 | 112 | 0 | 0 | 91.86 秒 | 0 |
| `alembic upgrade head` 及生产 `/api/ready` | 2 | 2 | 0 | 0 | 未记录 | 0 |
| 新虚拟环境 `python -m pip install -r backend/requirements.txt`、`python -m pip check` | 2 | 2 | 0 | 0 | 26.46 秒含建环境，另 0.36 秒校验 | 0 |
| `npx playwright test`，双视口，单 API worker，加入注册表单用例前 | 48 | 46 | 0 | 2 | 约 1.8 分钟 | 0 |
| `npx playwright test --workers=2`，双 API worker，加入注册表单用例前 | 48 | 45 | 1 | 2 | 约 1.9 分钟 | 1 |
| `npx playwright test -g '注册表单' --workers=1` | 2 | 1 | 1 | 0 | 50.0 秒 | 1 |
| `npx playwright test --workers=1`，双 API worker | 50 | 44 | 4 | 2 | 约 6.2 分钟 | 1 |
| `npx playwright test --workers=2`，最终正式 dist、单 API worker | 50 | 48 | 0 | 2 | 108.32 秒 | 0 |
| `ZX_ALL_PAGES=1 ZX_CAPTURE_DIST=1 node scripts/capture.mjs <输出目录> <正式地址>` | 185 | 185 | 0 | 0 | 未记录 | 0 |
| `node scripts/diff.mjs baseline-full <正式截图目录> <差异目录>` | 185 | 0 | 185 | 0 | 42.23 秒 | 1 |
| `node scripts/diff.mjs <整改前固定画像目录> <整改后固定画像目录> <差异目录>` | 25 | 10 | 15 | 0 | 未记录 | 1 |
| `python backend/scripts/load_voice_local.py <本机双 worker 地址> <报告> --requests 50 --concurrency 20` | 50 | 50¹ | 0 | 0 | 2.08 秒 | 0 |
| Redis `CLIENT PAUSE 12000 ALL`，双 worker 前后探针与登录 | 3 | 3 | 0 | 0 | 33.06 秒 | 0 |
| Python `run_worker(time.sleep, (12,), {})` 和 `run_worker(abs, (-14,), {})`，全局并发 1 | 2 | 2 | 0 | 0 | 约 3.46 秒 | 0 |
| `actionlint .github/workflows/ci.yml .github/workflows/stage3-voice.yml` | 2 | 2 | 0 | 0 | 约 0.22 秒 | 0 |
| 对 `git ls-files` 的 211 个文件和 `git log --all -p` 扫描三类高置信凭证 | 2 | 2 | 0 | 0 | 8.81 秒 | 0 |
| `npm audit --audit-level=high --json`，官方 npm registry | 1 | 1 | 0 | 0 | 未记录 | 0 |
| `pip-audit -r backend/requirements.txt --format json` | 1 | 1 | 0 | 0 | 未记录 | 0 |
| `python backend/scripts/benchmark_vocadito.py <vocadito.zip> <报告>`，样本读取及计算 | 40 | 40 | 0 | 0 | 逐段耗时见 JSON | 0 |

¹ 压测的 50 项包含 8 个 HTTP 200 和 42 个 `upload_busy` 的预期 HTTP 503。P95 约 2.05 秒。压测后 `/api/ready` 和新样本上传均返回 HTTP 200。早期夹具变动音高，产生了 4 个 HTTP 400 和 1 个恢复上传 HTTP 400。最终压测基于浏览器验证过的波形，为每个请求生成独立 WAV 字节，原失败报告仍保留。

浏览器两项跳过为移动端的桌面 hover 退出和三标签长时令牌刷新重复场景。早期双 worker 轮次包含导航或请求超时，另有本机 Chromium revision、Token 有效期及新服务未指定 dist 的运行配置问题。最后一轮先用 HTTP 核对预期 bundle 和就绪状态，再运行完整测试。该轮桌面与移动端的注册都通过。

## 正式浏览器与 PostgreSQL 场景

| 需求编号 | 证据 |
| --- | --- |
| 1–4 | Vue 注册表单、登录失败零刷新、页面重载、Access Token 实际过期及多标签。 |
| 5–7 | 退出后旧 Token 收到 401，跨账号读取为空，三个迟到请求分别回放真实 API 响应。 |
| 8–10 | WAV 经正式 API 保存，浏览器录音转 WAV，AudioWorklet 跟唱提交真实字段。音频输入为可重复的测试信号。 |
| 11–15 | 人工自评、未测量显示、音域区间高亮、交接 API 和创作页应用、取消录音零上传。 |
| 16–19 | PostgreSQL 历史迁移、真实子进程崩溃恢复、跨租户权限及故障探针。停止并重启独立 PostgreSQL 时，同一个生产 API 进程按预期报告失败和恢复。 |
| 20 | 删除确认框把用户画像名称作为文本展示，桌面和移动端均有通过记录。 |

## 视觉证据及早期对照

历史截图、Vue 对照和差异目录各保留 185 张原图。历史 `diff-full/report.json` 记录 149 张字节一致、36 张有差异。最终正式 dist 在 37 个路由各采集 5 个视口，185 张均校验 Vue 页面标记、构建模块和已登录布局。与历史基线比较为 0 张字节一致、185 张有差异、0 张缺失。现有 pixelmatch 参数统计的各图差异比例为 1.916% 至 69.1%。逐图差异列表及原图已保留。该轮使用 Chromium，后续按原 Edge 和历史账号重新复验。

同一浏览器、同一测试账号对比整改前 `1957d18` 正式构建与整改后构建，覆盖桌面和移动端的首页、声音实验室、音域测试、报告、推荐和创作共 12 张。8 张字节一致。桌面首页文件字节发生差异，现有 pixelmatch 参数判定 0 像素。桌面声音实验室差异 938 像素及 0.072%。音域测试桌面和移动端差异分别为 22.448% 和 24.940%，涉及恢复第三阶段交互的页面结构。两种视口的空画像报告页在两个正式构建间字节一致。历史截图中的报告下半部背景仍与正式构建存在差异。该对照使用新账号空画像，未覆盖固定实测画像的逐视口截图。

另用同一个 `manual_assessment` 固定画像和账号在两个正式构建对比 5 页 × 5 视口。声音实验室和创作页的 10 张全为字节一致。音域测试页 5 张因模式、测量提示及录音操作恢复产生 19.396% 至 24.940% 差异。报告页 5 张因未测量评分、舒适音区、来源说明、键盘高亮及卡片内容高度变化产生 4.808% 至 11.674% 差异。推荐页 5 张因规则评分、依据和交接状态显示产生 0.226% 至 0.876% 差异。用户已确认上述业务变化。历史基线的复现结果见文末。

## 真实歌唱与发布证据

vocadito 使用 CC BY 4.0，下载档案 MD5 为 `dea40fd18f14d899643c4ba221b33a46`。40 段覆盖 35,051 帧，其中标注有声 23,248 帧。生产分析接受 40 段样本。四模型测试还使用了 Annotated-VocalSet 发布的 200 段、20 位歌手的逐帧基频标注，具体结果及标注限制见下方续做复验记录。[vocadito](https://doi.org/10.5281/zenodo.5578807) · [VocalSet](https://zenodo.org/records/1442513)

依赖扫描发现 npm 5 个中危公告，0 个高危和严重公告。Python 扫描报告 0 个已知公告。GitHub Actions API 基准提交的两个流程均返回 `failure`，对应 Jobs API 均返回 0 个作业。现有记录不能证明整改中的 CI 已运行。[综合 CI](https://github.com/tjkj-czh/zhixian-ai/actions/runs/47066615525) · [声音实验室 CI](https://github.com/tjkj-czh/zhixian-ai/actions/runs/47066617704)

## 原始证据位置

| 内容 | 路径 |
| --- | --- |
| 历史视觉原图和差异 | `D:\CZH\zhixian-ai\frontend\baseline-full`、`D:\CZH\zhixian-ai\frontend\vue-full`、`D:\CZH\zhixian-ai\frontend\diff-full` |
| 本轮通用证据根目录 | `C:\Users\Administrator\AppData\Local\Temp\zx-remediation-evidence` |
| 仓库内可读报告和摘要 | [2026-12-04-evidence](2026-12-04-evidence) |
| 生产安装、后端、审计及算法 | `prod-install.log`、`pytest-final.xml`、`npm-audit-final.json`、`pip-audit-final.json`、`vocadito-benchmark.json` |
| 本轮视觉原图及对照 | `D:\CZH\zhixian-ai\frontend\_diag\remediation-2026-12-04\visual-evidence.tar`，含 645 个文件及固定画像截图，可按证据清单校验归档 SHA-256。 |
| 公共远端 CI 记录 | `github-ci.json` |
| 最终浏览器 JSON、截图和 trace | `C:\Users\Administrator\AppData\Local\Temp\zx-playwright\remediation-admission-full-retest` |
| 早期浏览器记录 | `C:\Users\Administrator\AppData\Local\Temp\zx-playwright` 下的 `remediation-final`、`remediation-two-workers`、`remediation-registration`、`remediation-final-retest` |

## 续做复验记录

分析子进程在导入分析依赖前设置操作系统限制。Windows 使用 Job Object 私有提交内存限额，Linux 使用 `RLIMIT_AS` 地址空间上限。默认配置 384 MiB，OpenBLAS 子进程限制为单线程。Windows 实测 192 MiB 限额拒绝 256 MiB 分配，后续任务可以复用同一全局许可。默认限额能加载正式分析依赖并正确拒绝静音，正常 WAV 上传已通过。CI 两个工作流显式把 Uvicorn 请求等待设为 5 秒。多 worker 启动时 PostgreSQL 事务锁串行执行初始化。

同一 Chromium、同一测试管理员、同一 PostgreSQL 库和服务端配置，对照整改前 `1957d18` 和最终正式 dist 的 37 路由 × 5 视口。首次发现 1440 搜索页缺品牌图、头像和封面。采集脚本补充可见图片解码等待和超时重试后，该页五个视口均与整改前正式构建字节一致。最后一轮 167 对 PNG 字节一致，另 9 对为 0 差异像素，其余 9 对为已确认的声音实验室配置文案和音域操作。固定画像的报告与推荐差异已单独采集并经用户确认。最终正式 dist 与历史截图共 185 张仍有像素差异，范围为 1.850% 至 69.070%。其中 173 张的差异像素计数与整改前构建相同。以 1440 搜索页为例，历史背景在约 653 像素处结束，整改前、后的正式构建均铺满 900 像素视口。该轮复现了 Chromium 的差异，后续对照恢复了历史采集条件。[正式构建逐图对照](2026-12-04-evidence/visual-latest-vs-head.json) · [历史基线逐图对照](2026-12-04-evidence/visual-latest-vs-history.json) · [原图归档校验](2026-12-04-evidence/visual-evidence-archive.json)

vocadito 的 40 段人工复核基频数据已完成四模型同条件 CPU 对照。YIN、pYIN、CREPE tiny、RMVPE 的 50 音分准确率分别为 91.77%、93.10%、97.57%、98.15%。同一次评测的 P95 单段耗时分别为 0.285、1.329、8.999、4.846 秒。CREPE 使用 torchcrepe 源码提交 `19e2ec3d494c0797a5ff2a11408ec5838fba6681`，RMVPE 使用 RVC 源码提交 `81eed5e8f68b6bed1789f682fe78cdd324495afc`，权重 SHA-256 为 `6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193`。

已从 CC BY 4.0 的 VocalSet 和 Annotated-VocalSet 取得 200 段、20 位歌手及对应逐帧基频标注。每位歌手固定抽取 10 段，按练习类别交错选择，排除朗读、呼吸和 vocal fry。来源文件包的注释 MD5、成员 CRC、配对文件 SHA-256 均已核查。论文说明基频由 pYIN 和 Smart-Median 生成，再由作者复查并剔除轨迹异常的录音。评测单独报告这种参考对 pYIN 的依赖和筛选偏差，保留另一个由音乐家编辑基频的 vocadito 对照。[VocalSet 音频](https://doi.org/10.5281/zenodo.1442513) · [Annotat​ed-VocalSet 标注](https://doi.org/10.5281/zenodo.7061507) · [标注论文](https://doi.org/10.3390/app12189257)

| 命令或场景 | 总数 | 通过 | 失败 | 跳过 | 耗时 | 退出码 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `python -m pytest -q tests/test_analysis_pool.py --junitxml <报告>` | 7 | 7 | 0 | 0 | 见 JUnit | 0 |
| 两套正式构建分别执行 `ZX_ALL_PAGES=1 ZX_CAPTURE_DIST=1 node scripts/capture.mjs` | 370 | 370 | 0 | 0 | 并行约 257 秒 | 0 |
| `node scripts/diff.mjs <整改前 dist 截图> <整改后 dist 截图> <差异目录>` | 185 | 168 字节一致 | 17 文件差异 | 0 | 4.26 秒 | 1 |
| `node scripts/diff.mjs baseline-full <整改前或整改后 dist 截图> <差异目录>` | 370 | 0 字节一致 | 370 文件差异 | 0 | 并行约 75.7 秒 | 1 |
| `python backend/scripts/load_voice_local.py <双 worker 地址> <报告> --requests 50 --concurrency 20`，启用内存限额 | 50 | 50 | 0 | 0 | 3.32 秒 | 0 |
| `npx playwright test -g '迟到的麦克风' --workers=1` | 2 | 2 | 0 | 0 | 5.9 秒 | 0 |
| `python backend/scripts/benchmark_vocadito.py <vocadito.zip> <报告> --rmvpe-weights <权重>` | 40 | 40 | 0 | 0 | 368.98 秒 | 0 |
| `python backend/scripts/benchmark_vocadito.py <VocalSet 配对目录> <报告> --vocalset --rmvpe-weights <权重>` | 200 | 200 个样本完成四模型计算 | 0 | 0 | 单段分布见 JSON | 0 |
| `pytest -q --junitxml=pytest-resume-final-pass.xml`，真实 PostgreSQL 18.4 | 114 | 114 | 0 | 0 | 116.82 秒 | 0 |
| `npx playwright test --workers=2`，正式 dist、双 API worker、PostgreSQL 与 Redis | 52 | 50 | 0 | 2 | 148.31 秒 | 0 |
| 独立 PostgreSQL 实际停库和重启，正式 API 健康及就绪探针 | 3 | 3 | 0 | 0 | 5.629 秒 | 0 |
| `node scripts/capture.mjs`，最终 dist 全量，可见图片均完成解码 | 185 | 185 | 0 | 0 | 474.57 秒 | 0 |
| `node scripts/diff.mjs`，最终 dist 对照整改前正式构建 | 185 | 167 张字节一致 | 18 张文件差异，其中 9 张为零差异像素 | 0 | 4.20 秒 | 1 |
| `node scripts/diff.mjs`，最终 dist 对照历史基线 | 185 | 0 | 185 张文件差异 | 0 | 41.36 秒 | 1 |
| `pytest -q --junitxml=pytest-admission-final.xml`，上传准入修正后全量 | 115 | 115 | 0 | 0 | 80.09 秒 | 0 |
| `npx playwright test --workers=2`，上传准入修正后首轮 | 52 | 49 | 1 | 2 | 121.34 秒 | 1 |
| `npx playwright test --project=mobile -g 画像音域切换 --repeat-each=8 --workers=2` | 8 | 8 | 0 | 0 | 13.44 秒 | 0 |
| `npx playwright test --workers=2`，上传准入修正后全量复跑 | 52 | 50 | 0 | 2 | 109.87 秒 | 0 |
| `python backend/scripts/benchmark_pitch.py --real-dir tests/data/real_voice --out <报告>` | 41 组合成输入及 17 段朗读 | 41 组合成输入符合预期，17 段朗读完成评估 | 0 组合成输入判定错误 | 0 | 7.43 秒 | 0 |
| 生产 `analyze_bytes` 真实录音准入对照 | 272 | 272 段完成判定 | 录音误收误拒见下 | 0 | 17.10 秒 | 0 |
| `docker run`，Linux 干净安装、`pip check`、迁移、内存限制、生产启动及上传 | 6 | 6 | 0 | 0 | 28.14 秒 | 0 |
| `python backend/scripts/load_voice_local.py <双 worker 地址> <报告> --requests 50 --concurrency 20`，准入修正后 | 50 | 50 符合压测预期 | 0 | 0 | 2.28 秒 | 0 |

VocalSet 共比较 75,491 帧。YIN、pYIN、CREPE tiny、RMVPE 的 50 音分准确率分别为 77.96%、81.13%、78.46%、78.70%，各模型的单段 P95 分别为 0.190、0.907、5.501、3.184 秒。当前工作区沿用 YIN 实时测量算法。逐帧评测记录和可核对文件清单见证据目录。[VocalSet 四模型结果](2026-12-04-evidence/vocalset-four-models.json)

上传分析把低基频能量和离谐谱峰作为复核信号，再检查低阶谐波及其能量是否与实测音高一致。移除了对窄音域的人为扩宽，并把上传分析版本记为 `zx-pitch-2.0.1`。VocalSet 200 段中独唱误判由 35 降到 29，另有 4 段短于 3 秒。20 段新增唇颤音中误判由 19 降到 18。vocadito 40 段全部接受，新增 12 段 GuitarSet 吉他伴奏片段中 6 段被拒绝、6 段被接受，判定与整改前一致。合成和弦及双旋律仍被拒绝。实际数据仍显示上传规则对部分独唱和器乐区分不足。[逐段准入结果](2026-12-04-evidence/admission-real-recordings-retest.json) · [合成及朗读复测](2026-12-04-evidence/admission-synthetic-and-speech.json) · [GuitarSet](https://doi.org/10.5281/zenodo.3371780)

该轮双 worker 压测获得 8 个成功上传及 42 个上传准入 503，随后新上传和就绪均返回 200。浏览器出现一次移动端人工自评请求超时，单项连跑 8 次和后续全量均通过，偶发超时原因未定位。[数据库停机证据](2026-12-04-evidence/postgres-outage-recovery.json) · [Linux 生产验证](2026-12-04-evidence/linux-acceptance.json) · [正式浏览器复跑](2026-12-04-evidence/playwright-remediation-admission-full-retest-summary.json) · [压测](2026-12-04-evidence/load-after-admission.json)

## 最新算法与业务回归

后端 YIN 使用帧中心的 1024 个样本检测音高，分析版本为 `zx-pitch-2.0.2`，引擎版本为 `numpy-yin-1.1.0`。vocadito 的 50 音分准确率从 91.77% 提升至 94.98%，VocalSet 从 77.96% 提升至 80.81%。VocalSet 由 35 段误判降至 28 段，其中 26 段为唇颤音，另有 4 段短于 3 秒。vocadito 40 段均接受。原始 12 段 GuitarSet 伴奏仍有 6 段被接受，合成和弦及双旋律均被拒绝。[vocadito 复测](2026-12-04-evidence/vocadito-yin-1.1.0-pyin.json) · [VocalSet 复测](2026-12-04-evidence/vocalset-yin-1.1.0-pyin.json) · [逐段准入结果](2026-12-04-evidence/admission-short-yin-experiment.json)

另将 12 段真实独唱和 12 段真实吉他录音按整段 RMS 差 12、6、0 dB 配对混合，再等峰值归一。独唱对照 12 段全部接受，裁齐长度的纯吉他对照接受 5 段。混合输入分别接受 12、11、7 段。两声部来自独立录音，调性和节奏可能不同。现有准入仍无法可靠分辨有伴奏的清唱，保持 P0-11 未通过。[混合音频逐段证据](2026-12-04-evidence/admission-voice-guitar-mixtures.json)

复核原第三阶段用例后，恢复上传成功时将本地 WAV 交给现有播放器，并在创作页已有交接卡片恢复画像版本和音域约束文案。浏览器检查账号 A 实际播放音频并收藏后退出，旧 Object URL 无法读取，账号 B 的画像与收藏为空，本地播放器回到示例状态。创作页验证真实参数中的调性和画像版本。浏览器首次专项因本地缺少 Playwright 要求的 Chromium revision 未启动，改用此前验证过的浏览器后首次断言使用 `fetch` 读取 `blob:`，被生产 CSP 阻断。最终改用音频元素检查，专项通过。[播放器专项](2026-12-04-evidence/playwright-player-focused-media-summary.json)

| 命令或场景 | 总数 | 通过 | 失败 | 跳过 | 耗时 | 退出码 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `pytest -q --junitxml=pytest-yin-1.1.0.xml`，PostgreSQL 上的最新版后端 | 115 | 115 | 0 | 0 | 76.246 秒 | 0 |
| `npx playwright test --workers=2`，YIN 更新后 Windows 首轮 | 52 | 49 | 1 | 2 | 126.557 秒 | 1 |
| `npx playwright test --workers=2`，YIN 更新后 Windows 复跑 | 52 | 50 | 0 | 2 | 114.651 秒 | 0 |
| `npx playwright test --workers=2`，YIN 更新后 Linux 生产服务 | 52 | 50 | 0 | 2 | 117.040 秒 | 0 |
| `python backend/scripts/load_voice_local.py <Linux 双 worker 地址> <报告> --requests 50 --concurrency 20` | 50 | 50 符合压测预期 | 0 | 0 | 1.973 秒 | 0 |
| `npx playwright test -g '退出撤销会话' --project=desktop --workers=1`，本地播放器专项 | 1 | 1 | 0 | 0 | 5.342 秒 | 0 |
| `npx playwright test --workers=2`，恢复试听后的 Linux 服务 | 52 | 50 | 0 | 2 | 111.861 秒 | 0 |
| `npx playwright test --workers=2`，恢复试听后的 Windows 服务 | 52 | 50 | 0 | 2 | 114.111 秒 | 0 |
| `python benchmark_mixtures.py`，真人录音对照及混合样本 | 60 | 60 完成判定 | 误收见逐段报告 | 0 | 3.620 秒 | 0 |

YIN 更新后的 Windows 首轮发生一次实时音域测试提交超时，后续 Windows 及 Linux 全量均通过。Linux 双 worker 最新压测产生 8 个 200 和 42 个预期的 `upload_busy` 503，P95 1.731 秒，压测后就绪及新上传均为 200。[Windows 复测](2026-12-04-evidence/playwright-yin-full-retest-summary.json) · [Linux 复测](2026-12-04-evidence/playwright-yin-linux-summary.json) · [Linux 压测](2026-12-04-evidence/load-yin-linux.json)

单纯收紧离谐谱峰阈值会新增独唱误拒。五组补充阈值中，设离谐谱峰比例 ≥ 0.28、谐波能量占比 ≤ 0.58 会额外拒绝两段 VocalSet 独唱，仍接受全部 12 段 12 dB 伴奏混合音频。另实测四组短频谱窗口组合，能增加独唱接受量的三组均额外接受了已被生产规则拒绝的伴奏混合音频。1024 样本、60% 谐波帧一致性这一组新增接受 3 段主评测独唱、2 段补充独唱及 1 段 0 dB 混合音频。保留当前生产准入条件。[阈值对照](2026-12-04-evidence/admission-stricter-gate-diagnostic.json) · [短频谱窗口对照](2026-12-04-evidence/admission-short-spectrum-trial.json)

网络 trace 复现了两个标签均获取锁并发送刷新请求。锁交接可能早于 `BroadcastChannel` 普通消息的投递。获得锁且令牌仍旧的标签页主动查询同一会话的其他标签页，验证会话、用户、租户和刷新结果时间，再决定是否发送刷新请求。跨标签结果只在内存保留，退出时一起清理。正式浏览器测试将普通广播延迟 1 秒，验证三标签各有读取成功且只有一条刷新请求。早期对照还遇到浏览器导航或请求挂起，以及虚拟麦克风在并行负载下未提供足量帧。最后一轮使用 `package-lock.json` 对应的 Chromium Headless Shell 159.0.8154.6，延长虚拟麦克风采集时长。两项跳过是移动项目重复的桌面退出菜单与三标签长时刷新场景。[刷新早期失败](2026-12-04-evidence/playwright-handoff-windows-final-summary.json) · [Windows 早期复跑](2026-12-04-evidence/playwright-peer-refresh-windows-final-summary.json) · [Linux 早期复跑](2026-12-04-evidence/playwright-peer-refresh-linux-final-summary.json)

| 命令或场景 | 总数 | 通过 | 失败 | 跳过 | 耗时 | 退出码 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `npx playwright test -g '三标签共享一次刷新' --project=desktop --repeat-each=3 --workers=3`，Windows 生产服务 | 3 | 3 | 0 | 0 | 67.945 秒 | 0 |
| `npx playwright test --workers=2`，最终正式 dist、Windows 生产服务 | 52 | 50 | 0 | 2 | 117.560 秒 | 0 |
| `npx playwright test --workers=2`，最终正式 dist、Linux 生产服务 | 52 | 50 | 0 | 2 | 117.709 秒 | 0 |

两组全量浏览器从 Windows 运行，分别连接真实 PostgreSQL、Redis 和双 worker 的 Windows 与 Linux FastAPI 生产服务。[三标签复测](2026-12-04-evidence/playwright-peer-refresh-repeated-summary.json) · [Windows 全量](2026-12-04-evidence/playwright-locked-chromium-windows-summary.json) · [Linux 服务全量](2026-12-04-evidence/playwright-locked-chromium-linux-summary.json)

## 历史基线最终复验

按原验收记录使用 Microsoft Edge `90.0.818.66`。搜索页 1440 视口的背景差异随浏览器切换消失。管理页与个人中心的 55 张同环境对照与整改前正式构建完全一致。历史原图使用短用户名和带邮箱的管理员测试账号，长用户名使 390 像素视口的管理顶部导航换行。用历史截图可见的用户名、邮箱和角色在隔离 PostgreSQL 复建测试账号，再从最新生产 dist 采集全部 185 张。[管理页及个人中心对照](2026-12-04-evidence/visual-edge-admin-profile-vs-head.json) · [不同账号的对照](2026-12-04-evidence/visual-edge-unmatched-fixture-vs-history.json)

140 张 PNG 字节一致，另有 26 张在原 pixelmatch 参数下为零差异像素。10 张已有的边缘差异在 0.035% 以内，差异像素的位置与历史差异图完全相同。5 个视口的音域测试及 4 个视口的声音实验室有已确认的业务变化。无其他差异。历史基线、原有 CSS 和视觉资源均保持原样。[逐图分类与差异位置核查](2026-12-04-evidence/visual-edge-matched-fixture.json) · [正式截图清单](2026-12-04-evidence/visual-edge-matched-fixture-manifest.json) · [原图及差异图归档校验](2026-12-04-evidence/visual-edge-matched-fixture-archive.json)

| 命令或场景 | 总数 | 通过 | 失败 | 跳过 | 耗时 | 退出码 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `ZX_ALL_PAGES=1 ZX_CAPTURE_DIST=1 node scripts/capture.mjs <输出目录> <Linux 生产地址>`，使用历史 Edge 和匹配账号资料 | 185 | 185 | 0 | 0 | 211.573 秒 | 0 |
| `node scripts/diff.mjs baseline-full <匹配账号截图> <差异目录>`，原始字节比对 | 185 | 140 字节一致 | 45 个文件字节有差异 | 0 | 6.740 秒 | 1 |
| 对 45 个文件差异按原像素参数及已有业务确认独立复核 | 45 | 45 已归因 | 0 | 0 | 约 0.89 秒 | 0 |
