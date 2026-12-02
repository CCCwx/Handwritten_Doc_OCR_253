# Handwritten_Doc_OCR_253

## 组员快速审阅

- [最新 Geometry 六分支结果与限制](geometry_correction/CROSS_PAGE_V10_RESULTS.md)：先看三组结果表、纸角假行修复和仍未解决的孔洞/桌垫案例。
- [七幅实际对比图](geometry_correction/results/v10-margin-artifacts/figures)与[168 条完整评分及预测](geometry_correction/results/v10-margin-artifacts/records.json)。
- [Geometry 使用说明](geometry_correction/README.md)、[组合实验框架](framework/README.md)、[采集数据与标注](data/geometry_capture_pilot)。

审阅这些材料不需要下载模型。数 GB 的逐像素冻结执行包仍在本机归档；仓库保留紧凑结果、图像、来源和校验记录，记录中的本机运行路径是历史信息。新增的可选 MBD 检查点（约 713 MB）未加入本次上传；如需复跑 DocRes 几何对照，可按 `weights/model_sources.json` 的固定来源运行 `python -m deblurring.setup_models --sources weights/model_sources.json`。已有 Git LFS 权重保持不变。

## 进度记录

2026-12-01 V10纸边假行与孔洞背景开发回归完成：扩展14张CER Raw 2.62%→2.62%、G 2.62%→2.62%、G→S 2.93%→2.25%、G→B 2.26%→2.26%、G→S→B 1.81%→1.81%、G→B→S 5.66%→5.57%。494项目测试、单列14评测工具测试和19交付helper测试通过；168条结果/42汇总独立复核。三组分开计分，全部逐拍退化公开，残留与保守跳过见实际图像审计；七页全已见，不宣称新盲测。见[本轮完整结果](geometry_correction/CROSS_PAGE_V10_RESULTS.md)。下方V9及更早记录原字节保留。

2026-12-01 V9行首与纸张背景修复回归完成：扩展14张CER Raw 2.88%→2.62%、G 2.88%→2.62%、G→S 5.50%→2.93%、G→B 2.62%→2.26%、G→S→B 6.79%→1.81%、G→B→S 7.18%→5.66%。409项目测试及单列11报告辅助测试通过，168条结果/42汇总独立复核；三组分开计分，全部逐拍退化公开。柔影假行、桌垫/孔洞和部分跨行归属仍保留；七页全已见，不宣称新盲测。见[本轮完整结果](geometry_correction/CROSS_PAGE_V9_RESULTS.md)。下方V8及更早记录保留。

2026-11-30 阴影与暗字保护修复及六分支回归完成：扩展四页14张CER Raw 38.86%→2.88%、G 42.77%→2.88%、GS 23.62%→5.50%、GB 42.04%→2.62%、GSB 23.82%→6.79%、GBS 23.46%→7.18%。阴影误框改为保守跳过；扩展14张均未实际校正。旧11实拍五恢复分支CER不变；Raw总CER3.09%不变但两张退化、WER6.89%→7.44%。362测试、168结果与42汇总独立复核通过；纸角假行、个别行首/归属和S组合退化保留，七页现均属开发数据，不宣称新盲测。 见[最新修复结果](geometry_correction/CROSS_PAGE_V8_RESULTS.md)。下方为历史记录。

2026-11-29 固定 V7 跨页面验证完成：p06–p09 四张 Geometry 未见实体页、14 张既有实拍，未补拍或调参。CER 为 Raw 38.86%、G 42.77%、GS 23.62%、GB 42.04%、GSB 23.82%、GBS 23.46%；G 对 Raw 为 0 改善/13 相同/1 退化。阴影误框、亮度过滤引起的漏行/裁词、纸角假行及跨行归属仍明显；不能把旧三页成绩视为已泛化。页面曾用于 S，非全流水线盲测。见[跨页面结果与图](geometry_correction/CROSS_PAGE_V7_RESULTS.md)和[冻结协议](geometry_correction/CROSS_PAGE_V7_STUDY.md)。

2026-11-29 raw行首漏识修复完成：可信纸外前缀可触发原有安全源切片，新增两张raw裁图；I恢复且A前假字符消失。11实拍raw CER V6 3.19%→本轮3.09%，GS保持0.84%；84条相对V6 1改善/83不变/0退化。340tests与独立复核通过；诊断/最终预测分开，3已见页不证明新页面泛化，模糊/保守布纹失败保留。见[最新raw前缀结果](framework/COMBINATION_RAW_PREFIX_RESULTS.md)。

2026-11-29 G→S清理退化修复完成：采用有图像证据的非文字边距切片，检测/隔离不变、裁图宽度改变。11实拍GS CER V5 1.36%→本轮0.84%（V4 1.09%）；84条相对V5 1改善/83不变/0退化。331测试和独立核验通过。两阶段开发性OCR与全部失败候选公开保留；仅3张已见页面，未验证新页面泛化，raw行首I和模糊问题仍在。见[最新OCR裁幅对比](framework/COMBINATION_OCR_SAFE_RESULTS.md)。

2026-11-29 行框内桌垫/孔洞清理复测完成：固定648行框/尺寸，仅将有证据的非文字像素置白；12裁图变化，126保护与尾行/跨行检查通过。实拍CER raw3.19%、G0.91%、GS1.36%、GB0.94%、GSB/GBS均0.96%；CER1改善/81相同/2退化。318测试与独立复核通过；本轮GS退化，V5作为消融保留，暂不推荐默认启用，V4仍作OCR基线。三页已见，布纹/模糊失败仍在。见[最新固定行框清理对比](framework/COMBINATION_CLEANUP_RESULTS.md)。

2026-11-29 背景假行与跨行笔画复测完成：9条有图像依据的背景候选被拒，657→648裁图，1个1066像素连通块唯一分配。实拍11张CER为raw3.26%、G0.91%、GS1.09%、GB0.94%、GSB/GBS均0.96%；8改善/76相同/0CER退化。298测试和独立复核通过，三页均已见。见[最新背景与连通笔画对比](framework/COMBINATION_OWNERSHIP_RESULTS.md)。剩余行内背景、涂改及重模糊仍需保守处理和独立页面验证。

2026-11-29 曲线行与首词修订完成：同84份恢复图与固定OCR，实拍11张CER为G 0.91%、GSB 1.36%、GBS 1.16%；g03强透视G从12.60%降至3.84%。全部六分支统一复测，检测数与原行框不变，三页均已见。见[最新曲线行对比](framework/COMBINATION_CURVE_RESULTS.md)。后续重点为残余错误、保守路由与独立页面验证。

ECE 253：手机拍摄手写文档的模块化修复。目标是比较去模糊、去阴影、几何校正对固定 TrOCR 识别结果的影响。

去模糊核心模块与三页先导实验已完成，49 项测试通过。先看 [结果摘要与图表](deblurring/RESULTS.md)，完整运行步骤见 [试验复现说明](deblurring/STUDY.md)。

本仓库现为私有研究归档，包含原始采集数据、实验过程、处理结果、模型权重与第三方实现。大文件通过 Git LFS 管理；首次克隆请先安装 Git LFS，再执行 `git lfs pull`。下载说明与文件校验见 [DATA_ACCESS.md](DATA_ACCESS.md)。

## 目录与协作方式

```text
deblurring/             去模糊：算法、配置、CLI、实验、测试、详细任务
shadow_removal/         去阴影：三页相机先导与四页双作者手机扩展完成
geometry_correction/   几何校正：传统/V2/实际DocRes及背景/连通笔画切行复测完成；残余错误与独立页面验证待完善
framework/              公共接口、文件读写、最小流水线
TODO.md                 全项目任务清单
pyproject.toml          Python 包和依赖
data/                   原始采集数据、转录与采集清单；图片使用 Git LFS
weights/                已记录来源和校验值的模型快照；大文件使用 Git LFS
external/               第三方实现快照与原始许可证；不包含嵌套 .git
outputs/                冻结配置、逐行 OCR、指标、处理图和完整报告
reports/                英文 8 分钟 Project Update、可编辑 PPTX 和讲稿
```

各算法独立开发，通过 `run(image) -> RestorationResult` 接入框架。图像契约为 float32、[0, 1]、灰度或 RGB；详见 [公共接口](framework/README.md)。去模糊已完成三页先导实验；去阴影另完成四页双作者手机扩展。Geometry第五轮已用本机CPU和现有11张照片完成DocRes+MBD实际推理：四方法统一采样与自动切行后，整页CER为原图26.78%、V1 26.43%、V2 2.00%、DocRes 4.25%；五张中/强透视V2 3.43%、DocRes 7.83%，193项测试通过。V2与DocRes行数均11/11正确，但DocRes在g02清晰图裁首字母、g03强透视产生折叠，V2也仍有首词失败。见 [Geometry第五轮结果、图与局限](geometry_correction/RESULTS_V5.md)。三页全已见，属探索性对照；四方法本轮全部重采样，旧V4的1.81%不能与新DocRes拼表。自动切行完善、crop-only消融与路由仍待完成；组合首轮见下文。

三模块组合首轮也已完成：V2 G配合已选传统S/B，在统一1280尺度直接处理并重新找行。实拍11张CER为G-only 2.97%、G→S→B 18.00%、G→B→S 14.39%；另3张半合成混合样例分别89.30%、21.12%、16.95%，单独统计。84条结果/700个检测位置及全部失败保留，205项测试和独立复核通过。当前不能默认所有图全开三个模块，顺序汇总还受个别g03误检显著影响。详见 [组合结果与图](framework/COMBINATION_RESULTS.md) 和 [复现说明](framework/COMBINATION_STUDY.md)。本轮直接1280网格与上面的native采样不同，控制已重跑；区域约束、切行完善、路由、更多组合及独立真实混合验证仍待完成。

2026-11-29 正文区域与行框修订复测完成：同84份恢复图像、固定OCR、全部六分支。实拍11张CER为G 2.10%、GSB 2.18%、GBS 1.56%；半合成3张GSB/GBS为16.68%/16.86%，单列。248项测试通过；提取规则在新OCR前完成整批图像复核并冻结。原图像、G/S/B、参考和识别设置不变；全部失败、误检与漏检计分，三页全已见。见[切行修订结果](framework/COMBINATION_REGION_RESULTS.md)与[协议](framework/COMBINATION_REGION_STUDY.md)。

## 安装与首次运行

先取得私有研究文件：

```powershell
git lfs install
git clone https://github.com/CCCwx/Handwritten_Doc_OCR_253.git
cd Handwritten_Doc_OCR_253
git lfs pull
```

Python 3.11+，传统方法不需要 GPU。以下为仓库根目录中的 PowerShell 命令：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m deblurring --help
.\.venv\Scripts\python.exe -m deblurring.smoke --output outputs/deblur-smoke
```

当前Mac工作区已创建 `.venv`，安装传统方法、CPU研究依赖和本地模型。其他机器按各模块复现说明建立对应环境。Smoke 命令是人工笔画数值检查；真实手写实验、DocRes、固定 TrOCR 和图文报告见 [完整试验说明](deblurring/STUDY.md)。

处理自己的照片：

```powershell
.\.venv\Scripts\python.exe -m deblurring restore --input data/photo.png --output outputs/restored.png --config deblurring/configs/adaptive_auto.json
```

输出图像及同名 JSON 诊断文件。输出路径必须是新的 PNG，不覆盖原图或已有结果。上述是通用未校准起点；本批手写结果使用独立记录的 tuning 标定和冻结配置，不能将作者/尺度特定的参数自动视为所有照片通用。

测试（将临时目录放在工作区内）：

```powershell
New-Item -ItemType Directory -Force .tmp | Out-Null
.\.venv\Scripts\python.exe -m pytest -q --basetemp .tmp/pytest-local
```

去模糊详细设计、数据清单格式、批量评测与剩余任务见 [deblurring/README.md](deblurring/README.md) 和 [deblurring/TODO.md](deblurring/TODO.md)。

去阴影两轮完整报告见 [shadow_removal/README.md](shadow_removal/README.md)，包含相机先导与手机扩展的方法、数据划分、真实/合成结果、消融、失败案例和 10 张可用于 final report 的配图。两轮按组统计，不混算总分；图和数值快照保存在 `shadow_removal/results/`。独立接口与运行说明也在该报告中，任务清单见 [shadow_removal/TODO.md](shadow_removal/TODO.md)。

去阴影最新四页手机扩展已完成：14 张主实拍、28 张合成图、420 个方法结果。两张留出页/6 张阴影图 CER 为原图 2.71%、固定窗口 2.05%、改进版 2.24%、DocRes 2.31%；深阴影收益较大，部分普通条件会误处理。见 [扩展结果与局限](shadow_removal/EXTENSION_RESULTS.md)，报告为 `outputs/shadow-extension-study-20261115/report/REPORT.html`，重跑见 [扩展复现说明](shadow_removal/EXTENSION_STUDY.md)。作者、手机和环境共变，无铅笔验证；本轮 81 项检查通过。

首轮三页 Sony 实验单独保留，不与扩展混算。旧结果见 [RESULTS.md](shadow_removal/RESULTS.md)，旧报告为 `outputs/shadow-study-20261114/report/REPORT.html`。拍摄和验证见 [采集说明](shadow_removal/COLLECTION.md) 与 [VALIDATION.md](shadow_removal/VALIDATION.md)。

采集步骤见 [采集说明](deblurring/COLLECTION.md)。本地 `data/deblur_capture_pilot/` 已收到三页/21 张照片，实际笔迹转录在 `deblurring/annotations/pilot.json` 单独审阅。完整试验结果由 `outputs/deblur-study/report/REPORT.html` 展示，重跑可使用 `deblurring/run_study.ps1`。
