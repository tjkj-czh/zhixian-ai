# 第三阶段 · 音频标准与生产配置（唯一口径）

任务书要求"统一前端、后端及文档的最短和最长音频时长标准"。本文件是唯一口径，
前端、后端、反向代理、测试与运维均以此为准，不再各自硬编码。

## 1. 准入标准

| 项目 | 值 | 配置来源 | 校验位置 |
|---|---|---|---|
| 最短时长 | **3.0 秒** | `AUDIO_MIN_SECONDS` | 后端 `parse_wav`（`audio_too_short`）+ 前端预检 |
| 最长时长 | **60.0 秒** | `AUDIO_MAX_SECONDS` | 后端 `parse_wav`（`audio_too_long`）+ 前端预检 |
| 上传大小 | **20 MiB** | `AUDIO_MAX_UPLOAD_MB` | 反向代理 21m（含 multipart 开销）→ 应用层分块读取 20MB 硬限（413） |
| 目标采样率 | 22050 Hz | `parse_wav(target_sr)` | 非目标采样率用 `np.interp` 重采样 |
| 允许输入采样率 | 8000–96000 Hz | `AudioLimits.min/max_sample_rate` | `wav_samplerate_unsupported` |
| 允许位深 | 8 / 16 / 24 / 32 bit | `parse_wav` | `wav_bitdepth_unsupported` |
| 允许声道 | 1–2 | `AudioLimits.max_channels` | `wav_channels_unsupported`；多声道混为单声道 |
| 允许编码 | PCM(1) / IEEE Float(3) | `parse_wav` | `wav_encoding_unsupported` |
| 最大解码采样数 | 3,000,000 帧 | `AudioLimits.max_decoded_samples` | `audio_too_many_samples` |
| 头部一致性 | byte_rate / block_align 与声道位深一致 | `parse_wav` | `wav_header_invalid` |
| 画像数量上限 | 20 份/用户 | `VOICE_MAX_PROFILES` | 上传与音域测试**两条路径**均校验 + PostgreSQL 行锁 |

## 2. 三层请求大小限制（不可互相替代）

```
浏览器 ──► 反向代理（deploy/nginx/zhixian.conf）
            client_max_body_size 21m  ── 第一道闸门，阻止超大请求体落盘
        ──► 应用层 main.py
            Content-Length 中间件：缺失/非数字/超限 → 400/413
        ──► /voice/upload
            _read_limited()：64KB 分块读取，累计超过 20MB 立即 413；
            同时检测 request.is_disconnected() → 499 客户端取消
```

`client_max_body_size` 略大于 20MB 是因为 `multipart/form-data` 有 boundary 与
头部开销；真正的业务上限由应用层对**纯文件字节**判定。

## 3. 前端如何保持同源

- `frontend/public/voice-lab.js` 启动时 `GET /api/v1/voice/config`，把
  `min_seconds / max_seconds / max_upload_mb / thresholds` 覆盖到运行时配置；
  上传、录音、页面文案全部读该配置，不写死秒数。
- `frontend/public/app.js` 的旧上传回退路径（`zxUploadVoice`）在
  `zxLoadVoices()` 里同样拉取 `/voice/config` 存入 `zxAudioCfg`，默认值
  `{3, 60, 20}` 与后端一致；拉取失败时降级到同一套默认值，不产生口径漂移。
- 已修正遗留拼写错误 `xzVoiceErr` → `zxVoiceErr`（`app.js` 全仓已无残留）。

## 4. 分析与资源上限

- CPU 密集的 `analyze_bytes` 通过 `app/services/analysis_pool.py` 提交到
  **有界线程池**（`AUDIO_ANALYSIS_WORKERS=2`），由 `asyncio.Semaphore` 限制并发，
  超时 `AUDIO_ANALYSIS_TIMEOUT_SECONDS=25`（504）。FastAPI 事件循环不被阻塞。
- 重复提交保护：同用户 600 秒内相同 SHA-256 音频返回 409。
- 拒绝规则（静音 / 白噪声 / 复调器乐 / 削波 / 过短 / 过长 / 损坏 / 空文件 /
  非 PCM 编码 / 非法位深声道采样率 / 字节率不一致）见
  `docs/stage3-voice-evaluation.md` 的实测结果。

## 5. 阈值（智能音域测试，可配置并经真实样本校准）

| 阈值 | 值 | 配置 |
|---|---|---|
| 最小置信度 | 0.60 | `RANGE_MIN_CONFIDENCE` |
| 有效发声最短持续 | 0.25 s | `RANGE_MIN_DURATION` |
| 音准容差 | ±50 cents | `RANGE_DEVIATION_TOLERANCE_CENTS` |
| 最大允许偏差 | ±60 cents | `RANGE_MAX_DEVIATION_CENTS` |
| 复调/非人声：`fundamental_ratio` 下限 | 0.02 | 真实样本标定，见评测报告 |
| 复调/非人声：`offharmonic_peak_ratio` 上限 | 0.42 | 真实样本标定，见评测报告 |

阈值统一由 `/voice/config` 下发，前端 `voice-core.js` 的
`DEFAULT_THRESHOLDS` 与之保持一致；智能检测失败时自适应降/升半音，
不强制用户挑战过高或过低音区。
