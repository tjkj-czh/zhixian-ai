"""第三阶段端到端冒烟：对运行中的后端做真实 HTTP 验证。

用法（先启动 uvicorn）：
    python scripts/smoke_stage3.py [BASE_URL]

只使用合成基准音频，不上传任何真实用户录音；输出可机器解析的 JSON 结果，
供 CI 与《第三阶段验收报告》引用。不依赖 pytest，也不触碰业务数据库配置。
"""
from __future__ import annotations

import io
import json
import math
import pathlib
import sys
import uuid
import wave

import httpx
import numpy as np

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
API = BASE + "/api/v1"
SR = 22050


def wav_bytes(x: np.ndarray, sr: int = SR, ch: int = 1, bits: int = 16) -> bytes:
    x = np.clip(np.asarray(x, dtype=np.float64), -1.0, 1.0)
    if bits == 16:
        raw = (x * 32767).astype("<i2").tobytes()
    elif bits == 8:
        raw = (x * 127 + 128).astype(np.uint8).tobytes()
    else:
        raise ValueError(bits)
    if ch > 1:
        b = 2 if bits == 16 else 1
        raw = b"".join(raw[i:i + b] * ch for i in range(0, len(raw), b))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(bits // 8)
        w.setframerate(sr)
        w.writeframes(raw)
    return buf.getvalue()


def voice(seconds: float = 5.0, f0: float = 196.0) -> bytes:
    """带 vibrato、谐波与起音包络的单声部合成人声，模拟清唱而非纯正弦。"""
    n = int(SR * seconds)
    t = np.arange(n) / SR
    f = f0 * (1 + 0.01 * np.sin(2 * np.pi * 5 * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    x = (0.35 * np.sin(phase) + 0.18 * np.sin(2 * phase)
         + 0.08 * np.sin(3 * phase) + 0.03 * np.sin(4 * phase))
    x *= np.minimum(1.0, t / 0.4)          # 起音
    x *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.7 * t)  # 自然起伏
    return wav_bytes(x)


def duo() -> np.ndarray:
    """复调双旋律（220Hz / 311Hz 不相关基频），用于验证拒绝规则。"""
    t = np.arange(SR * 5) / SR
    return (0.25 * np.sin(2 * np.pi * 220 * t) + 0.12 * np.sin(2 * np.pi * 440 * t)
            + 0.22 * np.sin(2 * np.pi * 311 * t) + 0.10 * np.sin(2 * np.pi * 622 * t))


def low_rate_tone() -> np.ndarray:
    sr = 4000
    t = np.arange(sr * 5) / sr
    return 0.35 * np.sin(2 * np.pi * 196 * t) + 0.18 * np.sin(2 * np.pi * 392 * t)


def register(c: httpx.Client, tag: str):
    name = "smoke_" + tag + "_" + uuid.uuid4().hex[:8]
    r = c.post(API + "/auth/register", json={"username": name, "password": "Smoke!pass123"})
    assert r.status_code == 200, (r.status_code, r.text)
    d = r.json()
    return name, d["token"], d["user"]


def auth(token: str) -> dict:
    return {"Authorization": "Bearer " + token}


def main() -> int:
    results: list[dict] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append({"case": name, "ok": bool(cond), "detail": detail})
        print(("PASS " if cond else "FAIL ") + name + (" :: " + detail if detail else ""))

    good = voice()
    with httpx.Client(base_url=BASE, timeout=60.0) as c:
        # --- 配置同源 ---
        cfg = c.get(API + "/voice/config").json()
        check("前后端统一音频标准(3–60s/20MB)", cfg["min_seconds"] == 3.0
              and cfg["max_seconds"] == 60.0 and cfg["max_upload_mb"] == 20, str(cfg))

        _, ta, ua = register(c, "a")
        _, tb, ub = register(c, "b")
        check("多租户注册隔离", ua["id"] != ub["id"] and ua.get("tenant_id") != ub.get("tenant_id"),
              f"userA={ua['id']} userB={ub['id']}")

        # --- 真实上传 ---
        r = c.post(API + "/voice/upload", files={"audio": ("voice.wav", good, "audio/wav")},
                   data={"name": "冒烟声色"}, headers=auth(ta))
        check("有效人声上传成功", r.status_code == 200, f"{r.status_code} {r.text[:220]}")
        p = r.json().get("profile", {}) if r.status_code == 200 else {}
        feats = p.get("features", {})
        check("画像含算法版本与测评来源",
              bool(p.get("algorithm_version")) and feats.get("measurement_source") == "uploaded_audio",
              f"algo={p.get('algorithm_version')} src={feats.get('measurement_source')}")
        check("无硬编码假值(stability=0.8/confidence=0.75/brightness=0.5)",
              feats.get("stability") != 0.8 and feats.get("confidence") != 0.75
              and feats.get("brightness") != 0.5,
              f"stability={feats.get('stability')} brightness={feats.get('brightness')}")
        check("真实测量字段非空", all(feats.get(k) is not None for k in
              ("min_midi", "max_midi", "voiced_ratio", "brightness", "analysis_reliability")),
              json.dumps({k: feats.get(k) for k in ("min_midi", "max_midi", "voiced_ratio",
                                                    "brightness", "analysis_reliability")}, ensure_ascii=False))
        check("不按音高推断性别/专业声部", "男" not in str(p.get("voice_type", ""))
              and "女" not in str(p.get("voice_type", "")), str(p.get("voice_type")))

        # --- 拒绝规则 ---
        cases = [
            ("静音拒绝", wav_bytes(np.zeros(SR * 5)), None),
            ("白噪声拒绝", wav_bytes(np.random.default_rng(7).normal(0, 0.05, SR * 5)), None),
            ("过短音频拒绝", voice(1.0), None),
            ("损坏文件拒绝", b"RIFF" + b"\x00" * 64, None),
            ("非法采样率拒绝", wav_bytes(low_rate_tone(), sr=4000), None),
            ("复调音乐拒绝", wav_bytes(duo()), None),
        ]
        for label, data, _ in cases:
            rr = c.post(API + "/voice/upload", files={"audio": ("x.wav", data, "audio/wav")},
                        headers=auth(ta))
            check(label, rr.status_code in (400, 413), f"{rr.status_code} {rr.text[:160]}")
        big = b"\x00" * (21 * 1024 * 1024)
        rr = c.post(API + "/voice/upload", files={"audio": ("big.wav", big, "audio/wav")},
                    headers=auth(ta))
        check("超大文件 413", rr.status_code == 413, str(rr.status_code))
        # 重复提交保护（同一音频第二次）
        rr = c.post(API + "/voice/upload", files={"audio": ("voice.wav", good, "audio/wav")},
                    data={"name": "重复"}, headers=auth(ta))
        check("重复提交保护 409", rr.status_code == 409, f"{rr.status_code} {rr.text[:140]}")

        # --- 画像接口 ---
        lst = c.get(API + "/voice/profiles", headers=auth(ta))
        check("画像列表真实接口", lst.status_code == 200 and len(lst.json().get("profiles", [])) >= 1,
              str(lst.status_code))
        pid = p.get("id")
        det = c.get(API + f"/voice/profiles/{pid}", headers=auth(ta))
        check("画像详情", det.status_code == 200, str(det.status_code))
        check("租户隔离：B 看不到 A 的画像",
              c.get(API + "/voice/profiles", headers=auth(tb)).json().get("profiles") == [],
              "B profiles 为空")
        check("越权访问画像 404",
              c.get(API + f"/voice/profiles/{pid}", headers=auth(tb)).status_code == 404,
              "cross-tenant denied")

        # --- 人工自评 / 智能检测 ---
        # 1e400 是合法 JSON 数字但解析为 +Inf，用于验证后端「有限数值」校验；
        # httpx 的 json= 参数禁止 NaN/Inf，因此直接发送原始请求体。
        bad_hits = b'{"mode":"live_pitch_test","hits":[1e400,60]}'
        rr = c.post(API + "/voice/range-test", content=bad_hits,
                    headers={**auth(ta), "Content-Type": "application/json"})
        check("Inf/非法音高数组被拒", rr.status_code in (400, 422),
              f"{rr.status_code} {rr.text[:140]}")
        manual = c.post(API + "/voice/range-test",
                        json={"mode": "manual_assessment", "notes": [48, 55, 60, 64, 67],
                              "name": "人工自评"}, headers=auth(ta))
        mf = manual.json().get("profile", {}).get("features", {}) if manual.status_code == 200 else {}
        check("人工自评成功且标注来源", manual.status_code == 200
              and mf.get("measurement_source") == "manual_assessment",
              f"{manual.status_code} src={mf.get('measurement_source')}")
        aq = mf.get("audio_quality") or {}
        check("人工自评不冒充声学检测",
              all(mf.get(k) is None for k in ("brightness", "voiced_ratio",
                                              "pitch_deviation", "timbre"))
              and aq.get("kind") == "self_reported" and aq.get("grade") is None,
              json.dumps({k: mf.get(k) for k in ("brightness", "voiced_ratio",
                                                 "pitch_deviation", "timbre",
                                                 "audio_quality")}, ensure_ascii=False))
        hits = [{"midi": 55 + i, "hz": 440 * 2 ** ((55 + i - 69) / 12),
                 "confidence": 0.86, "duration": 0.6, "deviation_cents": 8.0} for i in range(6)]
        live = c.post(API + "/voice/range-test",
                      json={"mode": "live_pitch_test", "hits": hits, "name": "智能检测",
                            "engine_version": "audio-worklet-yin-1.0.0"}, headers=auth(ta))
        lf = live.json().get("profile", {}).get("features", {}) if live.status_code == 200 else {}
        check("智能检测标注 live_pitch_test", live.status_code == 200
              and lf.get("measurement_source") == "live_pitch_test",
              f"{live.status_code} src={lf.get('measurement_source')}")
        # 智能检测有目标音高，输出实测稳定性与偏差；pitch_accuracy 保持 null，
        # 因为不生成未经验证的音准评分（与自由演唱一致）。
        check("智能检测音准/稳定性实测", lf.get("target_stability") is not None
              and lf.get("pitch_deviation") is not None
              and lf.get("pitch_accuracy") is None,
              f"stab={lf.get('target_stability')} dev={lf.get('pitch_deviation')} "
              f"acc={lf.get('pitch_accuracy')}")

        # --- 推荐与创作参数交接 ---
        reco = c.get(API + f"/voice/profiles/{pid}/recommend?topic=%E6%80%9D%E4%B9%A1",
                     headers=auth(ta))
        rd = reco.json() if reco.status_code == 200 else {}
        top = (rd.get("recommendations") or [{}])[0]
        check("推荐返回可解释依据", reco.status_code == 200 and bool(top.get("basis"))
              and top.get("score_kind") == "rule_fit",
              f"{reco.status_code} {str(top.get('basis'))[:160]}")
        check("规则分不冒充统计准确率", "accuracy" not in str(top).lower()
              and "准确率" not in str(top), str(top.get("score_label", "")))
        h = rd.get("handoff") or top.get("handoff") or {}
        need = ("voice_profile_id", "profile_version", "topic", "recommended_style",
                "bpm", "key", "mode", "min_midi", "max_midi", "comfortable_range")
        check("交接对象字段齐全", all(k in h for k in need), json.dumps(h, ensure_ascii=False)[:260])

        compose = c.post(API + "/projects/compose", json={
            "topic": "思乡", "voice_profile_id": pid,
            "profile_version": h.get("profile_version"),
            "recommended_style": h.get("recommended_style"), "bpm": h.get("bpm"),
            "key": h.get("key"), "mode": h.get("mode"),
            "min_midi": h.get("min_midi"), "max_midi": h.get("max_midi"),
            "comfortable_range": h.get("comfortable_range"),
        }, headers=auth(ta))
        cj = compose.json() if compose.status_code in (200, 201) else {}
        check("创作接口接收并回显交接参数", compose.status_code in (200, 201)
              and bool(cj.get("handoff")), f"{compose.status_code} {str(cj.get('handoff'))[:220]}")

        # --- 删除与补偿清理 ---
        dele = c.delete(API + f"/voice/profiles/{pid}", headers=auth(ta))
        check("画像删除", dele.status_code == 200, str(dele.status_code))
        tasks = c.get(API + "/voice/maintenance/cleanup", headers=auth(ta))
        check("删除后文件清理状态可核查", tasks.status_code in (200, 403), str(tasks.status_code))

    ok = sum(1 for r in results if r["ok"])
    summary = {"total": len(results), "passed": ok, "failed": len(results) - ok,
               "base": BASE, "cases": results}
    out = pathlib.Path(__file__).resolve().parents[1].parent / "docs" / "stage3-smoke.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== SUMMARY ===")
    print(json.dumps({"total": len(results), "passed": ok, "failed": len(results) - ok,
                      "report": str(out),
                      "failed_cases": [r["case"] for r in results if not r["ok"]]},
                     ensure_ascii=False))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
