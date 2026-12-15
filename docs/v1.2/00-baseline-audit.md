# V1.2 基线审计

## Git 基线

- 核验时间：2026-12-15（Asia/Shanghai）
- 远程：`origin/main`
- 基线分支与提交：`main`，`7328a09b9bc27cd4efc5ffceca69d5af99bf9cbe`（`v1.1改版`）
- 开始审计时工作区干净，`git fetch origin --prune` 后本地与 `origin/main` 指向同一提交。
- 实施分支：`codex/v1.2-music-producer`
- V1.1 提交中未发现本轮之前的未提交实现；此前对话中提及的修复不在此工作区基线内。

## 样式与静态资源基线

只统计 Git 跟踪的 `frontend` 文件。样式集合包括 `.css`、`.scss`、`.less`、`.sass` 文件原始内容，以及 `.vue` 文件中完整 `<style ...>...</style>` 块。静态资源集合包括 `.svg`、`.png`、`.jpg`、`.jpeg`、`.webp`、`.woff`、`.woff2`、`.ttf`、`.otf`。分别计算每个文件或样式块的 SHA-256，将相对路径、样式块序号和文件哈希按路径排序，以 UTF-8 和 LF 连接后再计算聚合 SHA-256。

| 集合 | 数量 | 聚合 SHA-256 |
|---|---:|---|
| 样式文件 | 2 | `24bb7c86ca1acb0df62b50181b84e3adc33e7338f9ec5f47135d6cbb5614cb9c` |
| Vue 样式块 | 0 | 纳入样式集合计算 |
| 静态资源 | 137 | `97b2b6852a0d7cacd1cd7443a324ccb7b1225766ad2b89f19798e0ed7b7d27ab` |

实施结束后需按相同范围重算，并检查版本控制差异，确保样式文件、Vue 样式块及静态资源均未变化。Vue 业务脚本可按需求变更，需逐项确认没有改动 `<style>` 内容。

## 源码调用链核验

| 项目 | 基线观察 |
|---|---|
| 正式演唱与声音画像 | `backend/app/api/v1/creation_tasks.py` 的 `submit_compose` 在 `vocal` 请求带有 `voice_profile_id` 或 `use_latest_profile` 时返回 422。该校验阻断了画像进入正式演唱任务。 |
| 画像所有权与版本 | `projects.prepare_compose` 按用户和租户查找画像。`creation_queue._run` 再次按用户、租户查询，并比对请求中的 `profile_version`。这些检查应保留。 |
| 制作方案 | `arrangement.make_plan(spec, brief, *, vocal=False)` 不接收声音画像。`composition.compose` 已收到画像，也会在明确未指定调性时参考画像选择调性；但调用制作方案时未传画像。 |
| 歌词输入 | `composition.compose` 的 AI 演唱分支调用 `lyrics_service.generate_vocal(spec, brief)`，没有传入画像或已规划的声音特征。普通歌词分支则只传递有限的音域说明。 |
| 歌曲结构 | `lyrics_service.py` 的正式演唱契约固定六段及 28 行，验证器、初稿和改稿提示均要求固定结构。 |
| Flash 请求 | 本地配置的 `acemusic.exe`、模型目录存在。只读取了 CLI 帮助，没有调用服务状态接口、启动/停止服务、提交推理或运行基准。帮助显示 CLI 提供 Flash 服务、单曲运行及曲谱相关命令，但这不足以证明当前安装版本支持任意曲谱引导控制。 |
| 单次候选 | `vocal_music._generate` 向 `/api/sessions` 提交 `concurrency: 1`，并在单个 Session 完成后只下载一个音频对象。外层最多重试请求，不构成同一创作方案下真实候选比较。 |
| 歌词质检 | `vocal_qc.py` 采用整首歌词拼音序列的 Levenshtein 匹配，阈值为 82%。尚未按段落对齐或单独核验副歌核心句。 |
| 前端演唱选择 | `CreateView.vue` 在业务脚本中要求正式 AI 演唱切换到通用音区，并将声音画像用途限定为其他创作。相关限制可在保持现有 HTML 与样式的情况下调整。 |

## 音乐质量证据及限制

V1.2 需求记录的用户试听反馈是 V1.1 相比初版更舒服、没有明显杂音、乐器搭配较协调，但与热门 AI 歌曲相比仍缺少艺术表现力。该反馈作为产品目标依据保留。本次审计没有生成或试听音频，也没有取得人工盲听数据，因此不能据此声称旋律记忆点、情绪感染力或整体音乐品质已通过验收。

已确认的本机 ACE 文件存在性及 CLI 帮助不等同于模型权重版本、服务运行状态、API 参数能力、商业许可或真实推理验证。以上项目仍需独立核查。当前不在此审计中启动服务或运行模型。

## 下一阶段建议

先完成声音画像进入制作方案、歌词约束和任务元数据的最小闭环，保持租户隔离、画像版本复核、现有 ACE Music V1 Flash 及界面视觉不变。随后分阶段处理动态歌词结构、真实多候选、分段质检和音频验证。艺术质量验收需等待真实音频及盲听证据。
