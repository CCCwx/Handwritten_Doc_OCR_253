# Handwritten_Doc_OCR_253

ECE 253：手机拍摄手写文档的模块化修复。目标是比较去模糊、去阴影、几何校正对固定 TrOCR 识别结果的影响。

去模糊核心模块与三页先导实验已完成，49 项测试通过。先看 [结果摘要与图表](deblurring/RESULTS.md)，完整运行步骤见 [试验复现说明](deblurring/STUDY.md)。

## 目录与协作方式

```text
deblurring/             去模糊：算法、配置、CLI、实验、测试、详细任务
shadow_removal/         去阴影：独立工作目录，目前待实现
geometry_correction/   几何校正：独立工作目录，目前待实现
framework/              公共接口、文件读写、最小流水线
TODO.md                 全项目任务清单
pyproject.toml          Python 包和依赖
data/                   本地数据，不提交 Git
weights/                本地模型权重，不提交 Git
external/               第三方代码/独立模型环境，不提交 Git
outputs/                本地实验产物，不提交 Git
```

各算法独立开发，通过 `run(image) -> RestorationResult` 接入框架。图像契约为 float32、[0, 1]、灰度或 RGB；详见 [公共接口](framework/README.md)。去模糊模块已有独立的真实模型、固定 OCR 与实验工具；去阴影/几何算法及公共多模块路由仍待实现。

## 安装与首次运行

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

采集步骤见 [采集说明](deblurring/COLLECTION.md)。本地 `data/deblur_capture_pilot/` 已收到三页/21 张照片，实际笔迹转录在 `deblurring/annotations/pilot.json` 单独审阅。完整试验结果由 `outputs/deblur-study/report/REPORT.html` 展示，重跑可使用 `deblurring/run_study.ps1`。
