# 去阴影：运行与复现

以下命令在仓库根目录的 PowerShell 执行。所有实验阶段要求新的空输出目录，防止覆盖原图和混用旧结果。2026-11-14 已收齐三页墨水笔的 9 张阴影照片；连同既有参考共 12 张，原图与转录已核对，采集配置与行框已审核。

本轮结果根目录为 `outputs/shadow-study-20261114/`：`prepared-reviewed/` 保存审核输入和行框，`synthetic/` 保存 21 张合成图，`tuning-final/frozen.json` 保存最终冻结配置。先前 `prepared/` 和 `tuning/` 保留作审核过程证据，不用于正式评测。综合报告为 `report/REPORT.html`，分组原始结果为 `eval-tuning/`、`eval-test/`。

当前采集配置已经包含宽 1280 下的审核行框。可以使用新目录完整重跑；不要将旧目录作为输出：

```powershell
.\shadow_removal\run_study.ps1 -OutputDirectory outputs/shadow-study-rerun
```

仅从保存的评测结果重新生成综合报告（不重新调参或运行 OCR）：

```powershell
.\.venv\Scripts\python.exe -m shadow_removal.pilot_report --root outputs/shadow-study-20261114
```

## 环境

传统 API 依赖项目基础包；评测、图表、OCR 和 DocRes 使用 research 依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,research]"
.\.venv\Scripts\python.exe -m shadow_removal --help
.\.venv\Scripts\python.exe -m pytest -q --basetemp .tmp/pytest-shadow-local
```

当前机器已有 CUDA 环境与本地模型，无需重新下载或重装。不要用普通 CPU torch 覆盖当前 CUDA 安装。权重和源码沿用 `weights/model_sources.json`、`external/DocRes`；上游来源说明见 [README.md](README.md)。

## 正式流程

先按 [COLLECTION.md](COLLECTION.md) 收齐照片，核对实际转录并在 `collection.json` 标记 `transcript_verified`。用户不必自己编辑这些标记，可在照片审核阶段处理。

```powershell
.\.venv\Scripts\python.exe -m shadow_removal inspect --output outputs/shadow-audit.json
.\.venv\Scripts\python.exe -m shadow_removal prepare --output outputs/shadow-study/prepared
.\.venv\Scripts\python.exe -m shadow_removal synthesize --manifest outputs/shadow-study/prepared/records.json --output outputs/shadow-study/synthetic
```

准备步骤保留 RGB，按照采集配置旋转、裁剪并缩放到宽 1280，不使用恢复结果重新选 ROI。请先查看 `prepared/line-previews/`：阴影可能干扰投影切行，自动框或已知行数回退需要人工检查，不能把已知行数辅助当作完全自动切分成绩。可在准备好的 manifest 修正 `line_boxes`，然后重新生成合成数据。实际错误应在冻结前修正。

```powershell
.\.venv\Scripts\python.exe -m shadow_removal tune --manifest outputs/shadow-study/synthetic/records.json --output outputs/shadow-study/tuning
.\.venv\Scripts\python.exe -m shadow_removal benchmark --manifest outputs/shadow-study/synthetic/records.json --frozen outputs/shadow-study/tuning/frozen.json --split tuning --output outputs/shadow-study/eval-tuning --ocr --methods none fixed adaptive_only adaptive_mask no_mask no_color gamma_095 stroke_aware docres
.\.venv\Scripts\python.exe -m shadow_removal benchmark --manifest outputs/shadow-study/synthetic/records.json --frozen outputs/shadow-study/tuning/frozen.json --split test --output outputs/shadow-study/eval-test --ocr
```

`tune` 默认按合成 tuning PSNR 搜索并冻结参数，旧三页结果采用此协议。新增 `--objective real_cer` 可只按已审核的真实 tuning 页 CER 选参，平局依次比较 WER 与合成 PSNR；四页手机扩展实验使用该协议，见 [EXTENSION_STUDY.md](EXTENSION_STUDY.md)。测试默认报告原图、基础版、冻结改进版和 DocRes；若增加测试消融，须提前记录方法清单，不能看完 test 再选参数。固定窗口基础版独立保持 window=31、sigma=3；gamma 默认关闭，`gamma_095` 仅是独立对照。

先按页面 split，再生成每页 7 个单因素合成条件：中心条件、两档暗度、两档覆盖和两档边缘软硬。保存照明场、mask 和参数。清晰图、实拍图、合成图分组报告，不合在一起算平均性能。

为避免误算，未严格对齐的真实照片当前不计算 PSNR/SSIM，只报告 OCR；合成图严格配对计算。真实图同一配准变换和有效区域的附加像素评测仍是后续任务。CER/WER 按逐行编辑计数汇总，同时保存原始大小写/标点口径。

`metrics.json` 保存配置、清单及照片哈希、模型信息、源文件哈希和结果；`restored/` 保存逐图输出、诊断及 OCR 文本。`REPORT.html` 离线打开即可看图；还有 `REPORT.md`、CSV、汇总 JSON。配置或输入改变后应创建新的调参/评测目录。`--split test` 必须带匹配的 `--frozen`。

报告可从已保存结果重新生成：

```powershell
.\.venv\Scripts\python.exe -m shadow_removal report --output outputs/shadow-study/eval-test
```

## 不等新照片的开发验证

```powershell
.\.venv\Scripts\python.exe -m shadow_removal.verify_model
.\.venv\Scripts\python.exe -m shadow_removal.smoke --ocr --docres
```

模型核对使用官方样例的小块，检查全图背景 prompt、RGB/BGR、padding、真实权重及量化。另检查大图低分辨率恢复路径的尺寸与数值，不宣称该适配路径与官方大图推理等价。

`smoke` 使用旧去模糊准备结果中的第 1 页 tuning 图，仅生成软边/硬边两种合成阴影，运行三种修复对照与 OCR，生成 `outputs/shadow-development-smoke/evaluation/REPORT.html`。该图原本已灰度化，因此此验证不证明真实 RGB 色彩表现、铅笔效果或未见页面泛化。
