# V1.2 音乐研究阶段记录

## 阶段结论

本阶段完成了代码基线与本机安装线索核对。它不构成 ACE Music V1 Flash 的能力认证，也没有进行音乐生成或听感实验。

## 已核实

- `origin/main` 与指定 V1.1 基线一致，提交为 `7328a09b9bc27cd4efc5ffceca69d5af99bf9cbe`。
- 本机 ACE Music CLI 版本为 `0.2.0`，模型目录存在。CLI 显示 RTX 5060 8 GB、32 GiB 系统内存，建议 vLLM + MXFP8。硬件检查明确将配置标为估算值，当前显存占用意味着它假设有更多空闲显存。
- 用户此前启动的 ACE 服务在本次只读检查时已运行且空闲。服务 `/api/info` 返回 `readiness=ready`、`flash_precision=MXFP8`、`lm_backend=vllm`、`audio_backend=pytorch`、`audio_device=cuda`。本次没有启动、停止服务或提交生成任务。
- CLI 帮助包含 Flash、单曲生成、`--score` ABC 输入、`--abc` 生成曲谱和导出曲谱命令。当前应用使用的 Session 请求没有曲谱字段。CLI 参数说明不足以证明 Session API 支持曲谱输入或证明模型精确遵循曲谱。
- CLI 帮助说明 `--concurrency` 用于和其他请求分组，不会生成 N 首。正式演唱现在以独立 Session 串行请求多个候选，尚未做真实生成对比。
- CLI 安装目录没有直接提供源代码或许可文件。商业授权和模型卡尚未核实。
- 阶段审计见 [`00-baseline-audit.md`](00-baseline-audit.md)。

## 尚未验证

- 实际权重名称、权重哈希及模型卡。
- 不同请求字段对模型输出的真实影响。
- 文本、ABC、MIDI、和弦、旋律及参考音频控制能力。
- 当前运行状态、真实推理成功率、耗时和显存占用。
- 模型商业授权及面向第三方提供生成服务的授权范围。
- 与 V1.1 的受控生成比较及人工盲听结果。

后续核实应在用户维护的模型服务运行环境中完成。项目代码和测试不会自行启动、停止或重启该服务。
