# 行框内桌垫与孔洞清理协议

这是V5历史协议。当前组合研究入口已加入V6的图像支持边距切片，协议见[OCR裁幅修复](COMBINATION_OCR_SAFE_STUDY.md)。精确重放V5请使用该轮`evaluation/frozen-source`；下列固定尺寸描述仅适用于V5。

直接基线是V4背景假行/跨行笔画修订。沿用同14输入、84分支、648个位置和固定TrOCR；11实拍、5倾斜、3中等、3半合成分别微平均，子集重叠，只有3张已见物理页面。没有补拍、训练或恢复/OCR参数调整。

新`row_cleanup`放在原提取之后。V4检测诊断、行框数量/顺序/坐标、裁图bbox/尺寸、base曲线与连通归属保持原样；只允许原非白裁图像素变成白色。没有新增源像素、重采样、重裁图或笔迹重建。`cleanup.json`独立记录实际变化RLE、互斥reason masks、输入/输出RGBkey、图像证据/保护分量和abstention；union必须等于实际非白到白的变化。

清理证据只来自图像：保守纸面union加缓冲与行支持一致性、完整跨边界笔画保护、文字主体外的重复实心孔列及正文之外的继续孔列。孤立O、开环、句点、近边真实字及证据不足位置保留；零/单行保守不处理。算法不读页名、参考、预期行数、人工ROI或OCR。QA源坐标窗只用于检查，不是算法输入或完整墨迹真值。

G/S/B仍复用同84份最终float/PNG和154条阶段内容；恢复计时继承，不作整轮速度结论。3057条历史OCR值只在相同RGB形状/字节、模型、设置和识别源码下复用。所有参考与最终slots、额外/空/失败预测均参与整页CER/WER，CER不截断。误清真实墨迹也会计入错误，不人为删掉难样本。

新OCR之前完成有意义的单元/集成测试、全批图像复核、独立PRE及冻结。实际推理可用逐文件SHA相同的本机临时输入和相同版本/字节的运行包读缓存，原模型路径不变；日志与receipt记录实际调用。独立POST重算全部84页/24汇总、mask、缓存并集和保存性，不按新分数调参数。

从仓库根目录选择新目录：

```bash
.venv/bin/python -m framework.combination_study --study NEW --reuse-restoration-from ORIGINAL --prepare-only
.venv/bin/python -m framework.combination_cleanup_report --study NEW --contacts-only
# 全批图像QA、独立PRE和冻结后
.venv/bin/python -m framework.combination_study --study NEW --resume
.venv/bin/python -m framework.combination_cleanup_report --study NEW
```

精确路径/资源见完整输出REPRODUCE.txt；精确重放使用该轮frozen-source。无新页面泛化或真实PSNR/SSIM结论。纸面误估、连接背景、列表圆点/实心字形歧义及严重模糊仍可能失败；混合图沿用新增退化前G，S/B整页迁移限制不变。HTML只作离线完整性核验。
