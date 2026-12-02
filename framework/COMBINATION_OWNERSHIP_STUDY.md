# 背景候选与跨行笔画修订协议

这是V4历史协议。当前组合研究入口已加入V6的图像支持边距切片；精确重放本轮请使用其`evaluation/frozen-source`，当前入口的协议见[OCR裁幅修复](COMBINATION_OCR_SAFE_STUDY.md)。V4结果仍作为第二基线保留。

直接对照为2026-11-29曲线行修订，原始恢复缓存来自首轮组合研究。沿用相同14输入、84分支和固定TrOCR；11实拍、5倾斜、3中等、3半合成分别统计，子集重叠，只有3张已见物理页面。没有补拍、训练或恢复/OCR参数调整。

`automatic_lines_v3`复用V2候选，按未膨胀纸面内部的前景支持、候选行一致性和必要的背景纹理证据复核。每个候选保存测量、保留/拒绝理由和最终行映射；弱证据保守保留。`connected_lines`复用曲线几何，只对多个行主体共同支持的连通块作图内测地归属；正常单行下伸笔画保持原政策。源图像素不重采样，所有受影响前景唯一归属且保存可重放RLE/计数。旧模块及旧输出保留。

两模块只接收最终处理图和图像推得的行框；不接收文本、预期行数、页名或人工ROI。全部参考、最终检测位置、额外/空/失败预测参与整页CER/WER，CER不截到100%。误删真实候选同样会造成漏字并计分。新OCR前完成测试、全批图像复核、独立预核验和冻结，不按新CER反调参数。

84份float/PNG逐字节复用，154条阶段诊断内容相同；恢复耗时沿用上轮，不作整轮速度结论。兼容OCR缓存3011条，仅相同RGB形状/字节及相同模型/设置/识别源码可复用。实际推理可使用逐文件SHA一致的本机临时输入及相同版本/字节的运行包读取缓存，原环境/模型不升级；路径及执行次数详见完整实验receipt。

从仓库根目录用新目录运行：

```bash
.venv/bin/python -m framework.combination_study --study NEW --reuse-restoration-from ORIGINAL --prepare-only
.venv/bin/python -m framework.combination_ownership_report --study NEW --contacts-only
# 完成图像QA、独立pre和冻结后
.venv/bin/python -m framework.combination_study --study NEW --resume
.venv/bin/python -m framework.combination_ownership_report --study NEW
```

精确路径、资源及步骤见完整输出目录的REPRODUCE.txt，重放使用该轮evaluation/frozen-source。没有新页面泛化验证；行数正确不代表墨迹完整。纸面估计错误、行内背景、涂改及严重模糊仍可能失败。混合图的G沿用新增退化前变换，不验证混合退化下找纸边；无干净像素真值。HTML只作离线完整性核验。
