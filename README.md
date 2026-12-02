# 知弦 ZHIXIAN · AI 音乐创作平台

> 闻弦知意，为你成歌。

前端按 `zhixian_v3_3_ui/` 原型 1:1 复刻（原型是唯一视觉基准），后端保留 V2.0 的 FastAPI + PostgreSQL 服务。

## 版本说明

| 层 | 实现 |
|---|---|
| 前端 | 直接使用 V3.3 原型：`index.html` / `admin.html` + `app.js` + `style.css` + `assets/` |
| 构建 | Vite 仅作为开发服务器与静态打包工具，不再编译 Vue 源码 |
| 后端 | FastAPI + Pydantic v2 + SQLAlchemy 2 + PostgreSQL + JWT（`http://127.0.0.1:5000`） |
| 编排 | `SongSpec / LyricsIR / ScoreIR / ChangeSet` 数据契约，不可变版本 + 可变项目 HEAD |
| AI 接入 | 统一 LLM Gateway（路由 / 重试 / 熔断 / 降级），无 Key 自动用内置模板引擎 |
| 音频 | numpy 波形合成 WAV 小样；声音分析为本地 DSP 近似算法 |

前端当前为原型的纯静态交互（含 localStorage 演示数据），尚未接入后端接口；`/api` 代理已配置好，后续接接口时直接在同一份 `app.js` 里替换数据来源即可。

## 启动

### 一键启动

1. 双击 `start-backend.cmd` → FastAPI `http://127.0.0.1:5000`（健康检查 `/api/health`，接口文档 `/docs`）
2. 双击 `start-frontend.cmd` → 前端 `http://127.0.0.1:5180`

前端端口 `5180` 开启 `strictPort`，端口冲突会直接报错，不会静默切换。

### 手动启动

```bash
# 后端
cd backend
..\..\kft\miniconda\envs\ai-media\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 5000

# 前端
cd frontend
npm run dev
```

## 页面路由

用户端 `http://127.0.0.1:5180/index.html#<page>`，管理端 `http://127.0.0.1:5180/admin.html#<page>`。

### 用户端

| page | 页面 | page | 页面 |
|---|---|---|---|
| `home` | 首页 | `compose` | AI 作曲 |
| `voice` | 声音实验室 | `arrange` | 智能编曲 |
| `test` | 音域测试 | `sing` | AI 演唱 |
| `report` | 声音分析报告 | `studio` | 音乐工作站 |
| `recommend` | 寻音 · 歌曲推荐 | `projects` | 我的作品 |
| `create` | 子期 · AI 创作 | `discover` | 作品广场 |
| `plan` | 创作方案 | `library` | 音乐库 |
| `lyrics` | AI 作词 | `playlist` | 我的歌单 |
| `player` | 音乐播放 | `search` | 搜索结果 |
| `member` | 会员中心 | `profile` | 个人中心 |

### 管理端

`admin` 运营总览 · `users` 用户管理 · `models` 模型管理 · `agents` 智能体管理 · `tasks` 任务监控 · `gpu` GPU 资源 · `rights` 授权管理 · `billing` 财务与成本 · `sys` 系统设置

## 配置

数据库与 LLM 配置在 `backend/.env`：

```env
DATABASE_URL=postgresql+psycopg://postgres:<你的密码>@127.0.0.1:5432/zhixian
LLM_API_KEY=
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

不配置 `LLM_API_KEY` 也能完整走通后端流程，歌词与子期回复会走内置模板；配置后自动切换为真实 LLM。

## 复刻一致性验证

用同一份 1440×900 无头浏览器渲染原型（源目录）与站点产物，逐像素对比：

| 页面 | 差异像素 | 占比 |
|---|---|---|
| 首页 | 0 | 0.000% |
| 音乐库 | 18 | 0.001% |
| 播放页 | 4 | 0.000% |

差异来自渐变动画与波形动画的帧差，结构与样式完全一致。

```bash
cd frontend
npm run build     # 产物在 frontend/dist/
```

## 已知边界

- 前端已接入认证（注册 / 登录 / 会话恢复 / 退出 / 管理员守卫）与声音实验室（WAV 上传分析、音域测试、声音画像、曲风推荐），其余业务页面仍用演示数据，后续按阶段替换 `app.js` 中的数据源。
- 声音上传仅接受 WAV（≤20MB、≥1 秒），网页录音会在浏览器内转成 WAV 再上传；画像仅用于创作适配，不做训练或声音克隆。
- 音频成品是 numpy 合成的小样，用于验证词曲结构、播放和版本链路，不是专业音质成品。
- 声音分析是信号特征近似，不是专业声学测量。
- 管理后台的用户权限、支付、对象存储、任务恢复演练仍属于生产化待办。
- `backend/legacy_flask/` 为历史版本归档，不参与当前构建；旧 Vue 前端（`frontend/src/`）已按统一入口要求清除。

## 目录结构

```text
zhixian-ai/
├── zhixian_v3_3_ui/              # UI 原型（视觉基准，保持原样）
├── design/                       # 架构文档、logo、页面设计图
├── backend/
│   ├── app/                      # FastAPI：api / core / domain / gateways / schemas / services
│   ├── legacy_flask/             # 旧 Flask 代码归档
│   ├── .env
│   ├── requirements-v2.txt
│   └── verify_v2.py / verify_pg.py
├── frontend/
│   ├── index.html                # 用户端入口
│   ├── admin.html                # 管理端入口
│   ├── public/
│   │   ├── app.js                # 原型脚本（与 zhixian_v3_3_ui/app.js 一致）
│   │   ├── style.css             # 原型样式（与 zhixian_v3_3_ui/style.css 一致）
│   │   └── assets/               # 原型素材（webp / svg / png）
│   └── dist/                     # 生产构建产物
├── start-backend.cmd
└── start-frontend.cmd
```
