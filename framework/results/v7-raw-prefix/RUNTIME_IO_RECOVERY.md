# 本机读取恢复说明

最终阶段只有一次正式识别进程。启动曾在原model.safetensors的内核mmap等待，采样及文件状态显示compressed,dataless；已有运行库的导入读取也较慢。随后原文件恢复可读，同一进程自然完成，没有终止、重启或替换原权重。原路径和8文件逻辑SHA保持一致。

定位时只读预读了既有依赖，另作仅导入、不构造模型/不识别的诊断；还把原权重按字节流复制到本机临时目录核SHA，并测试该普通副本的只读映射。副本没有替换原文件，也没有被最终识别消费。没有另下载或升级模型/包，没有改动数值源、参数或369份冻结证据。

本次最终识别循环2.062052秒，只解码相对3076历史缓存未有的2个输入；不含上述启动等待、模型加载、复制、切行或报告，不是总实验耗时。开发诊断另有一次调用/2个新RGB输入，最终是同2个输入的重复识别，跨阶段不同新输入仍2个。

[读取恢复记录](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v7-raw-prefix-20261129/runtime-io-recovery.json) · [原进程采样](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v7-raw-prefix-20261129/replay/runtime/startup-sample.txt) · [正式日志](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v7-raw-prefix-20261129/replay/runtime/recognize.log) · [精确复制回执](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-v7-raw-prefix-20261129/io-mirror-completion.json)
