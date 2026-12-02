# 公共框架与接口 v1

2026-11-29 raw行首漏识修复完成：可信纸外前缀可触发原有安全源切片，新增两张raw裁图；I恢复且A前假字符消失。11实拍raw CER V6 3.19%→本轮3.09%，GS保持0.84%；84条相对V6 1改善/83不变/0退化。340tests与独立复核通过；诊断/最终预测分开，3已见页不证明新页面泛化，模糊/保守布纹失败保留。见[最新raw前缀结果](COMBINATION_RAW_PREFIX_RESULTS.md)。

2026-11-29 G→S清理退化修复完成：采用有图像证据的非文字边距切片，检测/隔离不变、裁图宽度改变。11实拍GS CER V5 1.36%→本轮0.84%（V4 1.09%）；84条相对V5 1改善/83不变/0退化。331测试和独立核验通过。两阶段开发性OCR与全部失败候选公开保留；仅3张已见页面，未验证新页面泛化，raw行首I和模糊问题仍在。见[最新OCR裁幅对比](COMBINATION_OCR_SAFE_RESULTS.md)。

2026-11-29 行框内桌垫/孔洞清理复测完成：固定648行框/尺寸，仅将有证据的非文字像素置白；12裁图变化，126保护与尾行/跨行检查通过。实拍CER raw3.19%、G0.91%、GS1.36%、GB0.94%、GSB/GBS均0.96%；CER1改善/81相同/2退化。318测试与独立复核通过；本轮GS退化，V5作为消融保留，暂不推荐默认启用，V4仍作OCR基线。三页已见，布纹/模糊失败仍在。见[最新固定行框清理对比](COMBINATION_CLEANUP_RESULTS.md)。

2026-11-29 背景假行与跨行笔画复测完成：9条有图像依据的背景候选被拒，657→648裁图，1个1066像素连通块唯一分配。实拍11张CER为raw3.26%、G0.91%、GS1.09%、GB0.94%、GSB/GBS均0.96%；8改善/76相同/0CER退化。298测试和独立复核通过，三页均已见。见[最新背景与连通笔画对比](COMBINATION_OWNERSHIP_RESULTS.md)。剩余行内背景、涂改及重模糊仍需保守处理和独立页面验证。

2026-11-29 曲线行与首词修订完成：同84份恢复图与固定OCR，实拍11张CER为G 0.91%、GSB 1.36%、GBS 1.16%；g03强透视G从12.60%降至3.84%。全部六分支统一复测，检测数与原行框不变，三页均已见。见[最新曲线行对比](COMBINATION_CURVE_RESULTS.md)。后续重点为残余错误、保守路由与独立页面验证。

只负责公共契约和模块串联，算法分别放在各自目录。框架不导入某个具体算法，模块也不依赖彼此。

- 输入/输出：NumPy 浮点数组，内部统一 float32、[0, 1]，灰度 `H×W` 或 **RGB** `H×W×3`。不接受隐式 BGR、RGBA 或 uint8。
- 文件读写：`framework.io.read_image/write_image`，读取时处理 EXIF 朝向并将透明区域合成到白底。
- 算法入口：`module.run(image) -> RestorationResult`，包括 image、module、method、elapsed_ms、diagnostics。
- 去模糊保持空间尺寸；几何模块可改变尺寸，必须通过 diagnostics 返回参考坐标映射和有效区域。
- Geometry 现已提供 `H_input_to_output`、逆矩阵、有效区域及可选 mask；`status=skipped` 表示明确保留原图的保守决策，不计作检测/修复成功。配置 `on_failure=raise` 可对检测失败严格报错；无效输入和运行错误仍抛异常。
- 算法不得原地修改输入。失败抛出异常，不静默当作成功，也不自动替换成另一方法。
- `Pipeline([module1, module2, ...]).run(image)` 按传入顺序执行，返回最终图像及逐步结果。空列表作为恒等流程。
- 公共 `framework.ocr` 已提供固定 TrOCR 与文本评分，`framework.metrics` 提供严格对齐像素指标，`framework.segmentation` 提供待检查的投影行框。V2 G与固定传统S/B的统一自动整页先导评测已完成；路由、任意ML组合与全量验证仍待开发。

```python
from framework import Pipeline
from deblurring import DeblurConfig, DeblurModule

pipeline = Pipeline([DeblurModule(DeblurConfig(method="rl", sigma=1.2))])
output, steps = pipeline.run(image)
```

## 正文区域与行框修订

2026-11-29 正文区域与行框修订复测完成：同84份恢复图像、固定OCR、全部六分支。实拍11张CER为G 2.10%、GSB 2.18%、GBS 1.56%；半合成3张GSB/GBS为16.68%/16.86%，单列。248项测试通过；提取规则在新OCR前完成整批图像复核并冻结。原图像、G/S/B、参考和识别设置不变；全部失败、误检与漏检计分，三页全已见。见[切行修订结果](COMBINATION_REGION_RESULTS.md)与[协议](COMBINATION_REGION_STUDY.md)。

原检测器保留；当前组合入口使用独立版本自动检测器，普通Pipeline/其他模块默认评测未一并替换。原始高分辨率V5分数不可与当前1280网格拼表。

## 三模块组合先导

`combination_study`比较raw/G/GS/GB/GSB/GBS，真实11张与新增3张半合成混合样例分开统计。实际浮点阶段输出传给下一阶段，最终处理PNG直接用于冻结的自动找行、隔离和固定TrOCR，不在S/B后回原照片取像素。G/GS/GB共享前缀缓存，保留全部误检、漏行、空预测与失败分母。

实拍CER为G 2.97%、GSB 18.00%、GBS 14.39%；新增混合3张为G 89.30%、GSB 21.12%、GBS 16.95%。这说明当前接入下强制全开可能有害，不能将汇总较低的GBS当作逐图通用赢家。都是已见页面；当前G控制为新的1280处理尺度，不拼入V5 native控制2.00%。

[完整结果与四图](COMBINATION_RESULTS.md) · [像素/配置/评分协议及运行](COMBINATION_STUDY.md) · [84条紧凑结果/24条汇总](results/v1-combination/summary.json)。12项新组合检查与全仓205项测试通过，最终独立复算及旧数据不变性见 [verification.json](results/v1-combination/verification.json)。
