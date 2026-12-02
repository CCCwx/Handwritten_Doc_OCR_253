# 运行I/O与计时说明

本轮只在冻结后单次识别12张新增唯一裁图；3057旧缓存值保持。6.86秒只是识别循环，不含模型加载、权重读取等待、镜像准备、恢复、切行或报告，不是总实验延迟。

新研究的1470个实际文件（含1461数值产物/648裁图）逐文件核字节复制到本机TEMP，原模型路径不变；run/cache/results三文件逐字节复制回来。原TrOCR model.safetensors曾是compressed,dataless占位文件，原路径恢复可读后八文件SHA通过；本轮未另下载或替换权重。

Transformers仍4.57.6，复用相同字节读缓存；2240资源freshSHA与原installed RECORD/既有实际源码证明一致，没有环境升级。本轮初始不安全候选没有OCR；旧候选的部分全仓测试因cold Torch文件等待而终止，已单独HOLD留档，最终数值源重新完整通过318tests。只读依赖预读没有改包或模型。

[输入镜像](io-mirror-before.json) · [复制回执](io-mirror-completion.json) · [模型/运行包身份](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v5-cleanrows-20261129/replay/runtime/runtime-cache-current.json) · [识别日志](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v5-cleanrows-20261129/replay/runtime/recognize.log) · [计时标签澄清](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v5-cleanrows-20261129/replay/protocol/timing-scope-clarification.json) · [独立复核](verification.json)
