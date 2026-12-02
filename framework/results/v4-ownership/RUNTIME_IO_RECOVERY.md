# 运行I/O位置说明

本轮单次推理完成46张新增唯一裁图，没有中断或重试。旧3011条缓存值保持，最终3057条。24.56秒为本次识别循环，排除模型加载、输入镜像准备、切行、恢复与报告，不是总实验耗时。

为规避先前 macOS 冷存储临时读失败，使用已逐文件核验的本机临时输入副本（1301实际文件，其中1292数值产物/648裁图）；不使用符号链接、不重生成图片、不改算法。当前原模型路径及八文件SHA不变。结果run/cache/results三文件逐字节复制回原研究目录。

Transformers仍为4.57.6，读取位置复用已核验的同字节缓存；2240资源与原installed RECORD及前轮实际源码证明相符，当前fresh SHA再次通过。原环境未升级或覆盖。本轮未下载模型/包；以前同版本wheel缓存的来源与校验沿用其归档证明，不能说整个项目从未下载。

[输入镜像](io-mirror-before.json) · [复制回执](io-mirror-completion.json) · [独立复核](verification.json) · [实际运行包身份](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v4-ownership-20261129/replay/runtime/runtime-cache-current.json) · [实际识别日志](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v4-ownership-20261129/replay/runtime/recognize.log)
