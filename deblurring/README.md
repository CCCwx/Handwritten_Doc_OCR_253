# 去模糊模块

本模块负责 Proposal 中 Qianli Ma 的工作包，可独立处理一张图、生成配对合成数据、批量评测，再通过公共接口接入整体框架。

完整真实手写试采的运行步骤见 [STUDY.md](STUDY.md)。本地试验报告输出到 `outputs/deblur-study/report/REPORT.html`；每项结果都与原始照片、冻结参数和逐行 OCR 对应。

## 研究问题与边界

要回答三个问题：固定 PSF/迭代数的传统方法能恢复多少；针对手写文档的自适应 PSF、迭代和 TV 改进是否有效；与 DocRes 预训练去模糊方法相比表现如何。最终主要看固定 OCR 的 CER/WER，而不是仅凭图片更锐利或 PSNR 提升。

支持全局 PSF 和带重叠融合的局部 PSF，覆盖 Gaussian 失焦近似和线性运动核。真实抖动可能不满足任一模型，不能保证恢复所有信息。本模块不承担去阴影/几何模块的研究工作；单独实验包含公共的方向/尺度/轻微去斜与固定行裁剪评测，不训练 OCR。

## 已实现的方法

| method | 行为 | 参数来源与限制 |
|---|---|---|
| `rl` | scikit-image Richardson–Lucy，固定迭代数 | 必须提供 sigma、运动参数或显式 PSF |
| `wiener` | scikit-image Wiener–Hunt，Laplacian 正则 | 提供 PSF，`balance` 控制正则强度 |
| `rl_tv` | 逐次 RL 更新加稳定化 TV 分母，固定迭代上限 | 显式 PSF；用于隔离 TV 的影响 |
| `adaptive_rl` | Gaussian 边缘宽度/校准、频谱运动核估计、auto 类型选择、残差停止、TV、可选 tuning 查表 | 支持 `psf_kind=auto` 和 `tile_size`；通用默认值与本批已校准配置分开 |
| `DocResModel.run` / CLI `docres` | 持久模型、真实权重、官方提示、重叠分块 | 本机 GPU 实际推理；分块改变上下文，需如实标明 |
| 配置 `method=docres` | 兼容保留的官方 CLI 子进程适配器 | 依赖单独配置的上游环境，不是本批推荐入口 |

传统算法统一在浮点 [0,1] 图像上计算，使用相同反射补边和最终裁剪。内部 FFT 对补边后的画布仍采用其自身边界假设，因此不声称实现了严格的反射边界伴随算子。默认不反转墨迹/背景、不自动缩放图像、不做额外锐化。

TV 更新采用 `f_next = f * (H^T(g/(Hf+eps))) / max(1-lambda*div(grad(f)/sqrt(|grad(f)|²+eps²)), 0.1)`，`lambda=0` 可作消融。数值离散、稳定化及边界处理是本项目实现，并非宣称逐项复现 Dey 原论文。自定义迭代返回残差最小的已计算结果；JSON 同时记录实际计算次数和选中次数。残差下降并不保证 PSNR 或 OCR 提升。

估核从强边缘法线方向的梯度剖面正半波估计宽度；笔画另一侧、格线、纸纹和噪声可能造成偏差。Laplacian 方差单独记录为清晰度特征，绝不直接当 Gaussian σ。`analysis.confidence` 只是有效边缘数量的覆盖启发式，并非校准概率。无足够边缘时给出 sigma=1 的明确警告，不自动跳过模块。

运动估计在文字纹理块的平均功率谱中匹配粗网格线核的零点模式，返回方向、长度及相关分数；`psf_kind=auto` 用可校准阈值区分 Gaussian/运动。空间变化、复杂抖动和纸纹可能使其失配。`tile_size` 可使各重叠块独立估核，再用正权窗融合。实际已知核合成测试与真实 OCR 对照在完整 study 中分别报告。

## Python 接口

在仓库根目录运行或安装本项目后：

```python
from deblurring import DeblurConfig, DeblurModule, restore
from framework.io import read_image, write_image

image = read_image("data/photo.png")  # RGB float32, [0,1]
module = DeblurModule(DeblurConfig(method="rl", sigma=1.2, iterations=30))
result = module.run(image)
write_image("outputs/restored.png", result.image)
print(result.elapsed_ms, result.diagnostics)

# 只需要图像时：
output = restore(image, DeblurConfig(method="adaptive_rl"))
```

传入 `DeblurModule(config, psf=kernel)` 可使用已知合成核或外部估计核。去模糊保持图像形状、通道含义和坐标，不原地修改输入。

## 独立命令行

以下命令均在仓库根目录执行；可用 `.venv/Scripts/python.exe` 替换 `python`。

```powershell
# 固定 Gaussian 核的基础 RL
python -m deblurring restore --input data/blur.png --output outputs/rl.png --method rl --sigma 1.2 --iterations 30

# 已知方向/长度的运动核
python -m deblurring restore --input data/blur.png --output outputs/motion.png --config deblurring/configs/rl_motion.json

# 实验性 Gaussian 自动估核 + TV + 残差停止
python -m deblurring restore --input data/blur.png --output outputs/adaptive.png --config deblurring/configs/adaptive_rl.json

# 可复现的人工笔画 sanity check
python -m deblurring.smoke --output outputs/deblur-smoke
```

`restore` 输出新的 PNG 和 JSON；JSON 含配置、PSF、估计来源、警告、迭代残差、停止原因、选中迭代及耗时。文件输入输出有 8-bit 量化，Python 数组接口保留浮点。完整配置字段见 `api.py` 中的 `DeblurConfig`；命令行提供的字段覆盖 JSON 字段。JSON 中的路径相对当前工作目录解释。

## 数据格式与可控实验

新建采集批次时可使用 [人工采集说明](COLLECTION.md)。`python -m deblurring.collection` 提供三页/21 张照片模板、缺项/重复检查和清单导出。本批照片已放入本地 `data/deblur_capture_pilot/`，实际转录在 `annotations/pilot.json` 经图像审阅，不能沿用未核对的抄写模板。第 2 页已按用户回复从 pencil 默认值纠正为 pen。

首先在页面级划分 tuning/test，再建立 clean manifest，每行一个 JSON 对象；`clean/input` 相对该 manifest 所在目录解析：

```json
{"page_id":"writer1-page01","split":"tuning","clean":"clean/page01.png"}
{"page_id":"writer2-page01","split":"test","clean":"clean/page02.png"}
```

`page_id` 关联同页所有变体。可指定独立 `sample_id`；用于文件名的 ID 只含 ASCII 字母、数字、点、下划线和连字符。每份 manifest 内拒绝重复 sample_id 和同页跨 split。不同文件间的划分仍须团队维护统一注册表，不能依靠重命名绕过。

```powershell
python -m deblurring synthesize --manifest data/clean.jsonl --output outputs/blur-pairs --sigmas 0.7 1.2 2.0 --motion-lengths 5 9 --motion-angles 0 45 --noise-std 0.003 --seed 253
```

生成灰度 PNG、真实 PSF 参数、独立随机种子、同页 split 以及配对 manifest。Gaussian 与 motion 是独立单退化样本；本命令不合成阴影/透视。默认 7 个条件/页。合成结果有 8-bit 量化，不是未量化的理想卷积。

批量比较始终包含 `none` 无处理基线：

```powershell
# 已知真实核：隔离求解器本身的能力，结果不能当作盲估核性能
python -m deblurring benchmark --manifest outputs/blur-pairs/manifest.jsonl --output outputs/bench-oracle --psf-source oracle --split tuning

# 所有传统方法使用同一个 Gaussian 启发式估计，公平比较求解器
python -m deblurring benchmark --manifest outputs/blur-pairs/manifest.jsonl --output outputs/bench-estimated --psf-source estimated --split tuning

# 所有图使用同一固定 Gaussian 核，得到固定参数基线
python -m deblurring benchmark --manifest outputs/blur-pairs/manifest.jsonl --output outputs/bench-fixed --psf-source fixed --sigma 1.2 --split tuning
```

这个早期 `benchmark --psf-source estimated` 入口仍固定使用 Gaussian 启发式，以保持其原始对照语义；完整的 auto 运动估核、分块与 OCR 实验使用 `study` 入口。`oracle` 给算法真实核，必须与未知核实验区分。DocRes 不接收传统 PSF 设置。

早期 benchmark 结果包括逐图 PNG/诊断 JSON、`results.csv` 和 `run.json`；PSNR/SSIM 按保存后再读取的灰度 PNG 计算，data_range=1，不静默 resize 或配准。完美匹配时 PSNR 留空并置 `exact_match=True`。完整 study 另行接入固定 TrOCR，输出 CER/WER、原始预测、探索性真实配准和图文报告。

真实配对 manifest 的记录需要 `input`、`clean` 和 `aligned:true`。这个标记是数据提供者确认已配准，并不是软件验证了配准正确；未配准照片不能据此计算可信 PSNR/SSIM。

## tuning 迭代数查表

准备只含 Gaussian、已对齐、**仅 tuning 页面**的 manifest。可通过生成时 `--motion-lengths` 传空列表，只生成 Gaussian 样本。校准工具拒绝任何含 test 页面的清单。

```powershell
python -m deblurring calibrate --manifest data/gaussian-tuning.jsonl --output outputs/iteration-table.json --sigma-bounds 1.0 2.0 4.0 --candidates 10 20 30 50 --config deblurring/configs/adaptive_rl.json
```

sigma 分箱依据输入图估计值而非真实 PSF；用每页平均 PSNR 增益选择迭代上限。空分箱会报错，需要增加数据或调整分箱。保存 tuning 页 ID、参数、候选分数及清单哈希。该目标仍未经过 OCR 验证。

将生成文件的路径写入配置的 `iteration_table`；保持相同的 TV 和停止设置。调用测试评测时检查测试页面与查表使用的页面不重叠。相同页面的不同拍摄/合成变体不允许跨集合。工具逐图读取，不把所有高分辨率 tuning 图同时留在内存。

## DocRes 适配与当前状态

上游：[官方仓库](https://github.com/ZZZHANG-jx/DocRes)、[推理入口](https://github.com/ZZZHANG-jx/DocRes/blob/master/inference.py)。本批固定 commit 为 `d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560`，源码快照位于 `external/DocRes` 并保留原始许可证；嵌套 `.git` 元数据不上传。

环境和模型设置见 STUDY.md。推荐实际推理入口：

```powershell
python -m deblurring docres --input data/blur.png --output outputs/docres.png --grayscale
```

`DocResModel` 创建一次后可多次 `run`，使用原始架构、对应 state dict 和官方去模糊提示，处理 RGB/BGR、八倍补边及 8-bit 输出；512/64 重叠分块控制显存。模型已在本批手写输入实际运行。保留的旧 `method=docres` 子进程入口仍逐次加载，不用于本批计时。

本机实际环境为 Python 3.13、PyTorch 2.9.1+cu128、torchvision 0.24.1、RTX 5060 Laptop 8 GiB，未照搬旧依赖。DocRes 使用 FP16，TrOCR 使用 FP32。权重镜像来源、revision 和 SHA-256 在 `weights/model_sources.json`，不声称已与原始 OneDrive 独立字节核对。

另外，所核查上游 `end2end` 实际串联 dewarping、deshadowing 和 appearance，未调用 deblurring。后续全系统基线必须按真实处理步骤命名，不能默认包含本模块。

## 验证与剩余工作

当前已跑通数值测试、独立 CLI、合成/评测闭环和框架集成，详见 `VALIDATION.md`。算法分工和逐项状态见 `TODO.md`。

本批已包含真实数据、运动方向/长度与类型估计、手写 tuning 标定、迭代查表、实际 ML、固定 OCR 和独立消融。它们的效果以报告为准，不能从代码存在推断有效。仍待项目级扩展：更多作者/设备/页面、真实铅笔样本、HCCD/IAM 外部验证，以及三模块组合和顺序实验。

算法 API 参考：[scikit-image restoration 官方文档](https://scikit-image.org/docs/stable/api/skimage.restoration.html)。
