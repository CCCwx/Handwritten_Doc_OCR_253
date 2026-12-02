# 正文区域与行框修订协议

本文是正文区域修订轮的历史协议。当前入口还使用新版背景候选复核和连通笔画隔离；重放本轮须用其冻结源码，最新政策见 [COMBINATION_CURVE_STUDY.md](COMBINATION_CURVE_STUDY.md)。

2026-11-28。Geometry仍为V2，S/B和固定TrOCR不变；本轮版本变化只在自动检测与行框提取。原`automatic_lines.py`保留给历史Geometry/DocRes研究，组合入口改为`automatic_lines_v2.py`。248项测试在正式图像准备前通过。

## 图像判断

- `text_region.page_support(image)`复用已有颜色/梯度页面候选，要求区域吻合、多个独立纸边以及内部暗笔画保留证据，返回带保护余量的页面支持。证据不足时明确使用完整画面，不强行裁中央区域。
- `automatic_lines_v2.propose_guides(image)`在分析图上排除纸外候选与沿纸边重复的大填充孔洞；按字符高度证据拒绝点状横线峰。密度找行使用不加权的连通域高度尺度，文字可信度另用较高的面积加权尺度；避免大笔画令密排行被合并。孔洞不参与字高估计。每行保留所有有足够笔画证据的文字片段及中间片段；只排除孤立细小的外侧纸边碎片，不能因词间空隙只留墨迹最多的一段。证据不足时保守保留原行支持。 对于字迹与折痕/横线连接成的全局大连通块，在已有可信文字行内重新分析其局部片段；仅用有页面支持、满足宽高与笔画量限制的片段补横向范围，不重估行数或放宽垂直隔离。
- `line_extent.extend_line_extents(image, quads, ...)`按相邻行归属、垂直距离和有限横向连接范围找回首尾笔画；只扩大，保持检测数量与顺序。明确拒绝远处碎片、跨行连接、过大扩展和图像边界碎片。页面/非文字支持掩码在连通域分析前生效。

全部判断只接收图像与图像推得的框/尺度/支持掩码。不接收页名、参考文本、人工框、预期行数或OCR；没有逐图特殊规则。当前单页近中心页面先验、文字/孔洞形状阈值与直行模型仍是开发局限，不是通用文档分割证明。

## 保持像素和对照一致

11张原实拍和3张既有半合成变体，六分支raw/G/GS/GB/GSB/GBS均重新检测、隔离与识别，包括首轮零行结果。固定父实验的84份`processed-float.npy`、`processed.png`与真实阶段记录逐字节复用；首轮行框、裁图与提取状态均不复用。

`build(study, reuse_restoration_from=parent)`先核对输入清单/配置、父源码快照、父裁图计划和实际消费的float/PNG。原恢复阶段时间标为继承，新`extraction_elapsed_ms`只测本轮检测/隔离，不能当整套系统耗时。没有必要重复运行未改变的G/S/B。

新框仍进入未修改的V3源网格隔离。最终裁图每个非白像素必须等于处理后整页同一位置RGB；不回到原始未增强RGB取像素，不旋转/重新插值行，不重建笔画。0行计空页、1行取自身bbox、联合隔离失败给全部检测统一bbox回退，额外和缺失位置均保留。

## 冻结与评价

全部数值源码、输入、配置与裁图在新OCR前冻结，并查看全部84提议页与14张六分支行图联系表；图像检查发现的限制明确保留。固定TrOCR八文件、源码与解码设置不变，仅按完全相同RGB形状/字节命中历史缓存。没有根据新OCR数字选参数。

主指标是全部参考行与全部预测行按阅读顺序连接后的页CER/WER，保留空预测、额外行与完整分母，CER不截断。实拍11（4044字符/726词）、实拍倾斜5（1838/328）、实拍中等3（1103/199）、半合成3（1103/199）分别汇总，不能合并为14张主分数。只有3张已见物理页面，重拍视角和派生图不是独立样本；不是新盲测。旧/新提取结果可以配对比较，因为所有恢复图像与OCR完全相同。

半合成图的G在添加阴影/模糊前已冻结；不验证新增退化下找纸边。原RGB整页与S/B先前正文标定之间的迁移限制不变。没有干净像素真值，不计算真实PSNR/SSIM。历史V5原生高分辨率采样G=2.00%不能与本轮1280网格拼表。

## 运行

准备新的空目录，复制首轮`inputs/`、`configs/`、`synthetic/`、`manifest.json`；父`evaluation/run.json`作为`historical-run.json`、`evaluation/ocr-cache.json`作为`historical-ocr-cache.json`、`evaluation/results.json`作为`baseline-results.json`。保留配置来源和输入复核文件。

```sh
.venv/bin/python -m framework.combination_study --study NEW --reuse-restoration-from PARENT --prepare-only
.venv/bin/python -m framework.combination_region_report --study NEW --contacts-only
# 完成图像审阅、独立像素/来源核对并冻结后：
.venv/bin/python -m framework.combination_study --study NEW --resume
.venv/bin/python -m framework.combination_region_report --study NEW
```

每次使用新目录；保留父实验。首轮重放必须使用其`evaluation/frozen-source`，当前入口使用修订提取政策。独立核对报告区分新读取的消费文件哈希、既有已核验历史SHA和当前未变文件元数据，不声称重新读过所有冷存储历史图。
