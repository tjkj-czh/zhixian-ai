# 知弦 ZHIXIAN · AI 音乐创作平台

> 闻弦知意，为你成歌。

视觉基准为 V3.3 原型（月白 / 青黛 / 玉石青色系、高山流水设计语言、本地字体库与播放器）。
前端已迁移到正式 Vue 应用；`frontend/public/` 下的静态原型仅作设计参考与归档，不参与应用逻辑。

## 技术架构

| 层 | 实现 |
|---|---|
| 前端 | Vue 3 + TypeScript + Vite + Vue Router + Pinia + Axios；双入口 `index.html` / `admin.html` → `src/main.ts`；页面视图由 V3.3 派生引擎（`src/engine/prototype.js`，与 `public/app.js` 逐字同源）渲染 |
| 样式 | `public/style.css` 由 `index.html` 以 `<link rel="stylesheet">` **原样引用，字节不变、不进入打包链**；`public/assets` 原样保留；`dist/style.css` 与源文件 SHA256 完全一致 |
| 视觉验收 | `npm run capture` 采集基线 → `node scripts/diff.mjs baseline <new>` 逐页像素比对（桌面 1440×900 / 移动 390×844），差异必须为 0；`tests/architecture.spec.ts` 锁定样式哈希 |
| 测试 | Vitest（路由权限 / 引擎一致性 / 样式哈希）、Playwright（端到端 + 权限拒绝） |
| 后端 | FastAPI + Pydantic v2 + SQLAlchemy 2 + **PostgreSQL 唯一真源**（已移除 SQLite）+ Alembic |
| 认证 | Access Token 15 分钟（仅内存）、Refresh Token 7 天（HttpOnly + SameSite Cookie）、服务端会话轮换与撤销 |
| 权限 | 标准 RBAC：`sys_role` / `sys_menu` / `sys_role_menu` / `sys_user_role`，接口级 `require_permission` |
| 日志 | `sys_login_log` 登录日志、`sys_oper_log` 操作日志（纯 ASGI 中间件落库，不破坏上传请求体） |
| 会员 | `mem_level` / `mem_subscription` / `mem_order`，注册即开通免费版；订单确认为离线人工确认，**尚未接入支付网关** |
| 编排 | `SongSpec / LyricsIR / ScoreIR / ChangeSet` 数据契约，不可变版本 + 可变项目 HEAD |
| AI 接入 | 统一 LLM Gateway（路由 / 重试 / 熔断 / 降级），无 Key 自动用内置模板引擎 |
| 音频 | 本地 DSP 音高分析与 WAV 合成；声音画像、音域测试、曲风推荐已接真实接口 |

## 启动

```bash
# 后端（需 PostgreSQL，先配置 backend/.env）
cd backend
alembic -c alembic.ini upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 5000

# 前端
cd frontend
npm ci
npm run dev            # http://127.0.0.1:5180（strictPort）
```

生产构建 `npm run build` 输出 `frontend/dist`，由后端挂载 SPA 并对历史路由回退 `index.html`；
`admin.html` 为运营端独立入口。健康检查 `/api/health`、就绪探针 `/api/ready`。

## 环境与配置

三套环境由 `ENV` 切换：`development` / `test` / `production`，样例见 `backend/.env.example`。
生产启动时强校验：`SECRET_KEY` 必须 ≥32 位随机串且非默认值、`DEBUG=false`、数据库口令非默认、
CORS 来源为明确的 HTTPS Origin、Cookie Secure。配置不合法时启动失败。
测试固定使用独立 PostgreSQL 库（`ZX_TEST_PG_URL`，本地未设置时自动派生 `zhixian_test`），
绝不触碰业务库。

## 数据库迁移

```bash
cd backend
alembic -c alembic.ini upgrade head
python -m app.creation_worker
```

| 版本 | 内容 |
|---|---|
| 0001_baseline | 历史库幂等基线 |
| 0002_auth_hardening | `auth_session`、全局用户名唯一索引；迁移前检测历史重复用户名，发现即中止，**不删除任何用户数据** |
| 0003_voice_contract | 声音画像契约列、`storage_cleanup_task` |
| 0004_rbac_membership | 角色 / 菜单 / 授权 / 登录日志 / 操作日志 / 会员 9 张表 + 种子 + 历史用户回填 |
| 0009_creation_queue | 创作任务认领和用户任务历史索引 |

迁移幂等，可重复执行；种子用 `ON CONFLICT DO NOTHING`，不覆盖管理员已有配置。

创作 Worker 与 API 分别运行，共用 PostgreSQL 和持久化存储。[生产部署与恢复](docs/production-deployment.md)
开发启动器会在隐藏窗口启动 Worker。如需停止单个开发 Worker，在 PowerShell 运行
`./backend/stop-worker.ps1`。Linux 生产环境可安装 `deploy/systemd/zhixian-creation-worker.service`。
若默认开发端口 5000 已被占用，可在 `frontend/.env` 设置 `ZX_DEV_API_PORT=5762`。
Vite 和 Windows 启动器会使用同一个后端端口，浏览器仍访问 `127.0.0.1:5180`。

## 测试命令

```bash
# 前端
cd frontend
npm ci
npm run typecheck          # vue-tsc
npm test                   # Vitest：路由权限 + 组件
npm run build              # Vue 生产构建
npx playwright test        # 端到端 + 桌面/移动端截图（需 5000 后端与 5180 前端）
# 本机浏览器 revision 与 Playwright 不一致时：
# ZX_CHROMIUM_PATH=<已有 chrome-headless-shell.exe 路径> npx playwright test

# 后端（全部真实 PostgreSQL）
cd backend
ZX_TEST_PG_URL=postgresql+psycopg://user:pass@127.0.0.1:5432/zhixian_test pytest -q
alembic -c alembic.ini upgrade head
```

CI 见 `.github/workflows/ci.yml`（前端构建、后端集成、Alembic、Playwright、依赖与敏感信息扫描）。
阶段三声音验收流水线见 `.github/workflows/stage3-voice.yml`。

## 权限与数据隔离

- 所有受保护接口统一走 `get_auth_context`：校验签名/过期/签发者/受众、服务端会话、账号启用状态、租户一致性。
- 角色与权限实时从 `sys_user_role → sys_role_menu → sys_menu.perms` 解析，**不信任前端传入的 user_id / tenant_id / role**。
- 账号停用、删除或会话撤销后旧 Token 立即失效；管理员停用账号会同时撤销其全部会话。
- `/api/v1/auth/me` 返回服务端解析的 `roles / permissions / menus`，前端据此渲染菜单。
- 作品、音频资源、声音画像与样本、智能体会话、配额、会员订单均按 `tenant_id + user_id` 过滤；
  资源地址直连不能绕过鉴权。
- 账号切换时播放器、声音画像、作品等业务缓存一并清空。

## 保留功能

原有 14 项认证测试、15 项声音测试全部保留并通过；V3.3 页面、交互、播放器（仅实际播放后出现）、
品牌素材与字体库无回归；声音实验室上传 / 录音 / 音域测试 / 画像 / 推荐 / 删除继续走真实后端。

## 剩余风险

- 会员订单尚未接入第三方支付网关，`/admin/members/orders/{id}/confirm` 为离线人工确认，接口已明确标注。
- Playwright 视觉回归为「截图 + 布局/主题断言」，桌面与移动端截图作为 artifact 供人工复核，非像素基线锁定。
- CI 执行记录需推送到 GitHub 后由 Actions 生成；本地已完成全部等价命令验证。
