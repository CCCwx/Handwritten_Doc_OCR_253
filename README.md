# Handwritten_Doc_OCR_253

ECE 253：手机拍摄手写文档的模块化修复。目标是比较去模糊、去阴影、几何校正对固定 TrOCR 识别结果的影响。

去模糊核心模块与三页先导实验已完成，49 项测试通过。先看 [结果摘要与图表](deblurring/RESULTS.md)，完整运行步骤见 [试验复现说明](deblurring/STUDY.md)。

本仓库现为私有研究归档，包含原始采集数据、实验过程、处理结果、模型权重与第三方实现。大文件通过 Git LFS 管理；首次克隆请先安装 Git LFS，再执行 `git lfs pull`。下载说明与文件校验见 [DATA_ACCESS.md](DATA_ACCESS.md)。

## 目录与协作方式

```text
deblurring/             去模糊：算法、配置、CLI、实验、测试、详细任务
shadow_removal/         去阴影：三页相机先导与四页双作者手机扩展完成
geometry_correction/   几何校正：独立工作目录，目前待实现
framework/              公共接口、文件读写、最小流水线
TODO.md                 全项目任务清单
pyproject.toml          Python 包和依赖
data/                   原始采集数据、转录与采集清单；图片使用 Git LFS
weights/                已记录来源和校验值的模型快照；大文件使用 Git LFS
external/               第三方实现快照与原始许可证；不包含嵌套 .git
outputs/                冻结配置、逐行 OCR、指标、处理图和完整报告
reports/                英文 8 分钟 Project Update、可编辑 PPTX 和讲稿
```

各算法独立开发，通过 `run(image) -> RestorationResult` 接入框架。图像契约为 float32、[0, 1]、灰度或 RGB；详见 [公共接口](framework/README.md)。去模糊已完成三页先导实验；去阴影另完成四页双作者手机扩展；几何算法与多模块路由仍待实现。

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

当前工作区已创建 `.venv`，安装传统方法、CUDA 模型和研究依赖。Smoke 命令是人工笔画数值检查；真实手写实验、DocRes、固定 TrOCR 和图文报告见 [完整试验说明](deblurring/STUDY.md)。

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
