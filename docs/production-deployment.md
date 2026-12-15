# 知弦生产部署与恢复

## 配置

API 和创作 Worker 使用同一 PostgreSQL 地址、同一持久化存储卷以及同一份业务配置。从 backend 目录启动，服务管理器注入环境变量，或将仅限服务账号读取的配置放在 backend/.env。字段参考 backend/.env.example。

- 设置 ENV=production、DEBUG=false、随机 SECRET_KEY。用 python -c "import secrets; print(secrets.token_hex(32))" 在部署环境生成，存入密钥管理器。
- DATABASE_URL 使用专用 PostgreSQL 账号。数据库口令中的 URL 保留字符必须编码。数据库备份工具用 postgresql:// 地址，应用使用 postgresql+psycopg://。
- CORS_ORIGINS 使用站点的 HTTPS Origin，TRUSTED_HOSTS 使用域名。健康探针须发送允许的 Host。生产刷新 Cookie 使用 Secure。同源代理对外终止 TLS。
- STORAGE_BACKEND=local，STORAGE_ROOT 指向持久化共享卷。API 和 Worker 必须看到同一批对象。不同机器部署时使用有一致挂载点的共享卷。对象键和文件存取封装在存储网关，便于后续实现 S3 兼容后端。
- 使用多实例模式时配置共享 Redis。配置商用许可的 SoundFont 可启用 FluidSynth。LLM_API_KEY、LLM_BASE_URL 和 LLM_MODEL 同时配置后，模型通过 OpenAI 兼容接口调用。

## 模型供应商

在运营后台「模型管理」选择「添加供应商」。选模板或填入 OpenAI 兼容的公网 HTTPS Base URL，粘贴 API Key，然后获取模型列表或手动填写模型 ID。测试连接后保存，再选择「设为首选」。之前启用的供应商可作为备用。

迁移到最新 Alembic 版本后，API 与创作 Worker 读取同一份供应商配置。部署时可为两者配置相同的 `LLM_PROVIDER_SECRET`，使用至少 32 字符的稳定随机密钥。留空时使用强 `SECRET_KEY`。更换加密密钥后，需要重新保存已有供应商的 API Key。

## AI 演唱

使用独立的 [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5) 服务。已验证的引擎源码为 `ca1e85fe9430179831e6bc6be790c332190a3866`，2B Turbo 权重来自 [Ace-Step1.5](https://huggingface.co/ACE-Step/Ace-Step1.5/tree/19671f406d603126926c1b7e2adc169acbcade22)。代码和权重仓库均标注 MIT。引擎使用单独的 Python 3.12 环境，部署时保持模型源文件、权重版本和许可记录。

本地开发使用 ACE Music V1 Flash。知弦 API 和创作 Worker 通过 `MUSIC_VOCAL_PORT` 连接本机 ACE Music 会话服务。RTX 5060 8 GB 配置采用 MXFP8 语言模型、vLLM 和流式生成，模型由 ACE Music 服务管理器加载。

Windows 开发环境统一从仓库根目录的 `start.cmd` 启动本地服务。该入口负责启动 ACE Music、API、创作 Worker 和前端，并等待 ACE Music 模型就绪。生产环境仍由部署的进程管理器启动和监控服务。

演唱服务还需要在 API/Worker 环境安装 `backend/requirements-vocal.txt`，并将 `MUSIC_VOCAL_ASR_MODEL_PATH` 指向本地 CTranslate2 faster-whisper 多语种模型目录。每个成品会先做本地转写，再按歌词原始顺序检查漏唱、错唱和段落跳跃。未通过的版本会自动重试，仍未通过时任务失败且不保存音频。

创作工坊「生成 AI 演唱版」输出一份由引擎生成的歌声与伴奏 WAV。选用通用音区即可提交。需要按个人声音画像约束音域、编辑曲谱或导出 MIDI 时，使用器乐样带或歌词与配乐。引擎不可用时，演唱订单不可提交，已提交任务的引擎错误会进入失败状态。

## 初始化和启动

先构建 Vue，执行 npm ci、npm run build 和 npm run verify:visual-lock。将 FRONTEND_DIST 指向构建产物。以下命令在 backend 目录执行。

~~~sh
python -m alembic upgrade head
python -m alembic current
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m app.creation_worker
~~~

API 和 Worker 分别由进程管理器启动、收集日志和重启。可运行多个 Worker，每个进程同一时刻执行一个创作任务。任务状态保存在 PostgreSQL。生产启动检查 Schema、迁移版本和存储读写，/api/ready 检查数据库连接、结构契约、存储和已配置的共享 Redis。/api/health 仅用于进程存活检查。

应保留 API 与 Worker 标准输出日志，以及 PostgreSQL audit_log 和 sys_oper_log。为进程日志设置轮转和访问控制。模型用量只记录供应商返回的 Token 数、耗时与错误类型。业务审计与数据库一并备份。

## 备份、回滚和恢复

1. 暂停写入，停止接收新创作，等待正在处理的作业完成。停止 API 和 Worker 后，在同一个备份窗口保存数据库和 STORAGE_ROOT。保存对应应用版本、Alembic 版本、文件校验和与恢复所需的密钥配置引用。
2. 使用 pg_dump --format=custom --file=zhixian.dump，并在持久化卷上执行 tar -czf storage.tar.gz -C /var/lib/zhixian storage。将归档加密并保存在独立位置。
3. 将归档恢复到新数据库和新的空存储目录，先在隔离环境执行 pg_restore --exit-on-error --no-owner --dbname="$RESTORE_DATABASE" zhixian.dump，再解包存储卷。应用使用恢复库和恢复卷启动。
4. 检查 python -m alembic current 与 /api/ready。登录并打开已有作品，校验 WAV、MIDI 以及旧版本可读性。提交新任务，确认 Worker 可认领并保存到恢复卷，再切换真实流量。
5. 如需撤回本轮索引迁移，停下新版本 API 和 Worker，执行 python -m alembic downgrade 0008_readiness_contract，再启动与该版本匹配的应用。较早的迁移可能移除数据字段，按对应迁移说明和同一窗口备份恢复。

