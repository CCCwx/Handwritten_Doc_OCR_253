# V2 Geometry / Shadow / Deblur 顺序实验

最新入口已更新为背景候选和跨行笔画修订，见 [COMBINATION_OWNERSHIP_STUDY.md](COMBINATION_OWNERSHIP_STUDY.md)；以下首轮协议重放须用各轮冻结源码。

以下记录首轮冻结协议；首轮检测器源码为`geometry_correction/automatic_lines.py`，完整副本保存在原实验`evaluation/frozen-source/`。当前`combination_study`已接入单独版本的`automatic_lines_v2.py`，新增正文支持与行框范围修复。当前隔离进一步使用独立的`curved_lines.py`；最新重放和报告入口见[曲线修订协议](COMBINATION_CURVE_STUDY.md)。重放首轮应使用其冻结源码；当前源码生成的结果须记为修订切行协议，不能声称重现首轮同一提取政策。

修订轮可用`--reuse-restoration-from PARENT_STUDY`核对并逐字节复制全部最终float/PNG及阶段记录，重新切取全部六分支，包括旧零行分支。G/S/B不必重复计算；原恢复时间明确标为继承，新检测/隔离时间单独记录。使用新目录和`framework.combination_region_report`生成修订轮的识别前检查与完整报告。输入、配置、完整参考及固定OCR规则保持一致；不按新CER挑选检测器或输出。

本入口比较原图、G、G→S、G→B、G→S→B、G→B→S。G为冻结V2页面变换；S为此前选定的笔画保护传统方法；B为此前选定的分块自适应传统方法。不是所有传统/ML组合或路由搜索。

11张现有整页照片是主实拍组。另对每位作者的中等透视照片加一份预声明的ShadowSpec默认阴影→Gaussian sigma1.2模糊，3张单列为半合成混合组。没有补拍、下载、训练、参数搜索或新盲测。新增混合图使用父图在新增退化前已算好的V2页H，以固定G研究后续顺序；不测试混合退化下重新找纸边是否成功。半合成的底图仍是相机照片，没有干净像素真值；不计算真实PSNR/SSIM，也不把新增3张算作新页面。

## 像素从哪里来

完整准备图RGB（最长边1280）先用V2既有H和画布，通过共同三次B样条/白色填充采样。S/B保持尺寸并按指定顺序处理实际float32输出；共用的G/GS/GB前缀只运行一次。中间PNG只用于查看，不喂给下一步。

每个最终结果写为8bitPNG，再从这张完整处理图自动找行并直接隔离/裁取。后续不再回原始相机RGB取像素，否则会绕开S/B。保存的每步数组哈希、float文件和最终PNG可追溯到实际OCR行图。

本协议是1280网格直接处理，所有六分支的控制分数重新跑；V5的native原图一次采样G=2.00%只作历史，不能拼入本轮表。B原标定为灰度正文宽1280，S为RGB正文宽1280；迁移到此处RGB整页是明确的新条件，未按新OCR结果调参。

## 固定配置与评分

S取`shadow_removal/results/data/extension-frozen.json`的`config`（窗口倍数6，sigma3，gamma1，增益上限8），不是通用默认倍数8，也不是看留出结果另换固定窗口。B取`deblurring/configs/pilot_selected.json`（分块384/64、adaptiveRL自动PSF、35上限、TV.002）和精确TV查表。运行时只把查表路径解析到本轮冻结副本；不传合成真PSF。自适应窗口、PSF和停止会随顺序改变，完整保存；这是完整算法的顺序效应，不是固定滤波器交换律验证。

每个分支只把最终图像交给冻结自动检测器，不提供真实行数、人工角点/行框/正文ROI、文字或OCR。多检保留，0行计空页，1行用自身框；联合隔离失败给全部提议用统一矩形框。模块失败只传递给依赖分支，不默默改成原图；参考分母始终保留。

主CER/WER分别连接完整参考和全部预测行后计算，超过100%不截断。24条汇总是实拍11张/五倾斜/三张配对中等透视/三张新增混合各自六分支，不混算14张。分母分别4044/726、1838/328、1103/199、1103/199字符/词。固定本地TrOCR八文件、greedy、batch8、max_new_tokens96、CPU4线程；仅RGB完全一致且模型/识别源码/设置一致时复用缓存。

## 运行

从仓库根目录执行。新目录需已有`inputs/`、`configs/`、`manifest.json`、`historical-run.json`与`historical-ocr-cache.json`。本轮离线目录的`REPRODUCE.txt`含创建新目录的完整步骤，不覆盖原结果。

```bash
.venv/bin/python -m framework.combination_study --study NEW_STUDY_ROOT --prepare-only
.venv/bin/python -m framework.combination_report --study NEW_STUDY_ROOT --contacts-only
# 检查所有84组实际处理图和行图、冻结后识别；中断可续跑。
.venv/bin/python -m framework.combination_study --study NEW_STUDY_ROOT --resume
.venv/bin/python -m framework.combination_report --study NEW_STUDY_ROOT
```

`evaluation/run.json`记录数值源码、配置、输入/输出哈希、环境、OCR和运行时间；`plan.json`保留OCR前实际提议/裁图，`results.json`含完整预测/精确编辑数。报告保留全部成功与失败，行数一致不能证明保字。HTML使用离线链接/图像/结构核对，不声称实际浏览器渲染检查。

12项组合检查和全仓205项测试在真实推理前通过。结果、图、独立复算、补拍必要性及当前局限见本轮`COMBINATION_RESULTS.md`与离线报告：
`/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/pipeline-study-20261128/REPORT.html`。

是否追加真实混合图与当前实验独立：这轮不需补拍；若要进一步支持真实三退化泛化，可使用已有混合原图，或另外留出两页各清晰/倾斜/混合三张。不能因为本机旧模块照片尚未落地，就断言必须重拍。
