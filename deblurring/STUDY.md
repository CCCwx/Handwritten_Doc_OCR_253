# 完整去模糊试验的复现步骤

本模块包含传统方法、自动估核、TV/停止/估核消融、重叠分块、实际 DocRes、固定 TrOCR 和图文报告。以下命令在仓库根目录运行；Python 可以替换为 `.venv/Scripts/python.exe`。

## 环境与模型

本机实际验证环境为 Python 3.13.7、Windows、RTX 5060 Laptop 8 GiB。CUDA 模型环境使用 PyTorch 2.9.1 + CUDA 12.8 / torchvision 0.24.1；研究依赖见 `pyproject.toml` 的 `research` extra。其他设备可以选择兼容的 PyTorch 发行包，但应记录版本；CPU 可以运行，耗时不同。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -e ".[dev,research]"
git clone --depth 1 https://github.com/ZZZHANG-jx/DocRes.git external/DocRes
.\.venv\Scripts\python.exe -m deblurring.setup_models --output weights
```

本次实际的 DocRes source commit 与模型 snapshot revision / SHA-256 均保存在 `weights/model_sources.json` 及报告 provenance。复现已有实验应检出报告中记录的上游 commit，而不是盲目使用以后变化的 master。下载脚本会固定本次取得的 HF revision；以后重新下载时要使用已有来源记录中的 revision 才是相同快照。

有来源清单时可执行 `python -m deblurring.setup_models --sources weights/model_sources.json --output weights`，重放精确 URL/revision 并检查 SHA-256，而不是获取之后可能变化的最新版本。

DocRes 权重来自声明为原始权重的社区镜像，脚本校验其 HF LFS SHA-256；未声称与上游 OneDrive 做过独立字节比较。TrOCR 使用 Microsoft 模型快照。所有照片推理在本机进行，不上传图像。当前环境从网络下载的主要是依赖和权重。

## 输入准备

原始照片保存在 `data/deblur_capture_pilot`，清晰参考命名 `clear.jpg` 已在 collection 清单中对应。保留所有原始字节，不根据 S1/S2/S3 重新命名或强行排序。第 2 页原模板的 pencil 元数据已按用户回复纠正为 pen。

`annotations/pilot.json` 是按实际清晰照片审阅的转录与阅读顺序，不把未核对的抄写模板自动确认为真值。公共输入准备会执行相同的方向校正、灰度、固定缩放、轻微去斜和文字区域裁剪。文本行框每张输入确定一次，之后所有方法共用；部分定位使用已知行数，这不是完整自动行切分的性能测试。

```powershell
python -m deblurring.preparation --root data/deblur_capture_pilot --output outputs/deblur-study/prepared --annotations deblurring/annotations/pilot.json --width 1280
python -m deblurring.study samples
```

生成 21 个真实输入记录（3 clear + 18 blurred），另有 18 个合成条件：每页 Gaussian σ=0.8/1.4/2.0 与 motion (length,angle)=(5,0)/(9,40)/(13,80)，加 σ=0.001 的噪声。角度与长度同时变化，所以不能将 motion 图解读为单独控制长度的实验。每个页面的所有变体保持同一 split。

## 先参数选择，再测试

**顺序有意义，不能看第三页 CER 后反复调参。**

```powershell
# 仅前两页：生成冻结的参数、估核校准、迭代查表
python -m deblurring.study tune

# 先运行两页 tuning 的所有方法和固定 OCR
python -m deblurring.study restore --split tuning
python -m deblurring.study evaluate --split tuning

# 按 tuning 的真实 CER 选定候选，写入 method_selection.json
python -m deblurring.study select

# 最后评测第三页；完整显示全部候选和消融
python -m deblurring.study restore --split test
python -m deblurring.study evaluate --split test

# 生成 PNG、SVG、CSV、中文 Markdown 与独立 HTML
python -m deblurring.report
```

环境与数据已准备时，也可以执行 `deblurring/run_study.ps1`，它按上述顺序运行并在失败时停止，不删除已有结果。完整报告生成时还会把汇总图和表归档到模块目录的 `RESULTS.md` / `results/`，并导出可供框架读取的 `configs/pilot_selected.json`；原始字迹预览位于 `outputs/`，现随私有研究归档分发，图片使用 Git LFS。

参数选择首先用前两页 12 个合成条件的中央文字块 PSNR，避免大范围全图搜索的额外耗时；部署候选再通过前两页真实照片 CER 选择。`frozen_parameters.json` 已存在时，tune 不会自动覆盖。要进行新的探索实验，使用新的输出目录并记录新的方案，不能覆盖既有测试结果伪装成第一次测试。

无 TV、固定 PSF、无提前停止分别作为消融。无停止版本仍保留“已计算迭代中取最低残差”的结果选择，仅禁用提前退出。本批两个 Gaussian 迭代分箱都选择 35，不能据此宣称强度查表已经证明有增益。

## 结果文件与解释

```text
outputs/deblur-study/
  prepared/                 输入图、文本行预览、源照片哈希与变换
  synthetic/                已知额外退化的图片
  samples.json              真实/合成与页面级 split
  tuning/                   估核校准、参数搜索、迭代表、冻结配置
  restored/<sample>/        各方法图像及参数/耗时/缓存哈希
  ocr/<sample>/             原始预测、实际转录、固定行框
  method_selection.json     测试前按 tuning CER 选择的候选
  metrics_tuning/test.*     逐图图像和识别指标
  registration_*.json       探索性真实配准质量检查
  quality_*.json            各行清晰度代理，不是物理强度真值
  report/REPORT.html        含全部图像的独立图文报告
  report/REPORT.md          可编辑 Markdown 报告
  report/summary.csv        汇总表
  report/figures/           可导出 PNG 与 SVG 图
```

主 CER/WER 为小写、去标点、合并空白后的逐行编辑距离计数加权；同时保留原始 CER/WER。固定 TrOCR 不训练、不采样、beam=1、最多 96 新 token。合成 PSNR/SSIM 对保存后的 8-bit PNG 计算。真实配准仅用于指标，所有方法共用输入估出的同一个变换，不用于改善某一个方法的 OCR。

实际模型推理初始化可能打印 TrOCR encoder pooler 参数缺失的 warning。该模型的识别解码使用 encoder 的序列隐藏状态，未使用 pooler 输出；实验没有因此训练或修改识别器。

恢复与 OCR 都可缓存续跑；恢复缓存包含输入、参数和算法文件哈希，OCR 缓存包含图像、行框和固定解码设置。不要直接编辑实验中间图片或冻结配置后继续沿用旧结果。

## 框架与单图调用

```python
from framework import Pipeline
from deblurring import DeblurConfig, DeblurModule, DocResModel

classical = DeblurModule(DeblurConfig(method="adaptive_rl", psf_kind="auto"))
output, steps = Pipeline([classical]).run(image)

# 实际模型，创建一次，多次复用；不依赖另外两个修复模块。
learned = DocResModel(repo="external/DocRes", weights="weights/docres/docres.pkl")
result = learned.run(image)
```

```powershell
# 实际 DocRes 分块单图入口，输出必须是新路径
python -m deblurring docres --input data/photo.jpg --output outputs/docres-photo.png --grayscale
```

默认 auto 的阈值是未经本批手写数据标定的通用起点；本批结果使用冻结的已标定配置。不要将这组作者/尺度上的校准参数自动当作任意相机、任意分辨率均适用的参数。完整三模块框架中的输出尺度变化后需要重新验证。
