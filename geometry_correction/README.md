# Geometry：近平面手写文档透视校正

2026-12-01 V10纸边假行与孔洞背景开发回归完成：扩展14张CER Raw 2.62%→2.62%、G 2.62%→2.62%、G→S 2.93%→2.25%、G→B 2.26%→2.26%、G→S→B 1.81%→1.81%、G→B→S 5.66%→5.57%。494项目测试、单列14评测工具测试和19交付helper测试通过；168条结果/42汇总独立复核。三组分开计分，全部逐拍退化公开，残留与保守跳过见实际图像审计；七页全已见，不宣称新盲测。见[本轮完整结果](CROSS_PAGE_V10_RESULTS.md)。下方V9及更早记录原字节保留。

2026-12-01 V9行首与纸张背景修复回归完成：扩展14张CER Raw 2.88%→2.62%、G 2.88%→2.62%、G→S 5.50%→2.93%、G→B 2.62%→2.26%、G→S→B 6.79%→1.81%、G→B→S 7.18%→5.66%。409项目测试及单列11报告辅助测试通过，168条结果/42汇总独立复核；三组分开计分，全部逐拍退化公开。柔影假行、桌垫/孔洞和部分跨行归属仍保留；七页全已见，不宣称新盲测。见[本轮完整结果](CROSS_PAGE_V9_RESULTS.md)。下方V8及更早记录保留。

2026-11-30 阴影与暗字保护修复及六分支回归完成：扩展四页14张CER Raw 38.86%→2.88%、G 42.77%→2.88%、GS 23.62%→5.50%、GB 42.04%→2.62%、GSB 23.82%→6.79%、GBS 23.46%→7.18%。阴影误框改为保守跳过；扩展14张均未实际校正。旧11实拍五恢复分支CER不变；Raw总CER3.09%不变但两张退化、WER6.89%→7.44%。362测试、168结果与42汇总独立复核通过；纸角假行、个别行首/归属和S组合退化保留，七页现均属开发数据，不宣称新盲测。 见[最新修复结果](CROSS_PAGE_V8_RESULTS.md)。下方为历史记录。

2026-11-29 固定 V7 跨页面验证完成：四张 Geometry 未见实体页、14 张既有实拍，未补拍或调参。CER 为 Raw 38.86%、G 42.77%、GS 23.62%、GB 42.04%、GSB 23.82%、GBS 23.46%；G 对 Raw 为 0 改善/13 相同/1 退化。13 次跳过中 11 张纸边出框、2 张完整页漏检；唯一接受项是阴影误框，造成零行。行首裁词、深阴影绝对亮度过滤、纸角假行及跨行归属仍需修复。页面曾用于 S，非全流水线盲测。见[跨页面结果与图](CROSS_PAGE_V7_RESULTS.md)和[冻结协议](CROSS_PAGE_V7_STUDY.md)。下方三页结果为历史开发记录。

2026-11-29 raw行首漏识修复完成：可信纸外前缀可触发原有安全源切片，新增两张raw裁图；I恢复且A前假字符消失。11实拍raw CER V6 3.19%→本轮3.09%，GS保持0.84%；84条相对V6 1改善/83不变/0退化。340tests与独立复核通过；诊断/最终预测分开，3已见页不证明新页面泛化，模糊/保守布纹失败保留。见[最新raw前缀结果](../framework/COMBINATION_RAW_PREFIX_RESULTS.md)。

2026-11-29 G→S清理退化修复完成：采用有图像证据的非文字边距切片，检测/隔离不变、裁图宽度改变。11实拍GS CER V5 1.36%→本轮0.84%（V4 1.09%）；84条相对V5 1改善/83不变/0退化。331测试和独立核验通过。两阶段开发性OCR与全部失败候选公开保留；仅3张已见页面，未验证新页面泛化，raw行首I和模糊问题仍在。见[最新OCR裁幅对比](../framework/COMBINATION_OCR_SAFE_RESULTS.md)。

2026-11-29 行框内桌垫/孔洞清理复测完成：固定648行框/尺寸，仅将有证据的非文字像素置白；12裁图变化，126保护与尾行/跨行检查通过。实拍CER raw3.19%、G0.91%、GS1.36%、GB0.94%、GSB/GBS均0.96%；CER1改善/81相同/2退化。318测试与独立复核通过；本轮GS退化，V5作为消融保留，暂不推荐默认启用，V4仍作OCR基线。三页已见，布纹/模糊失败仍在。见[最新固定行框清理对比](../framework/COMBINATION_CLEANUP_RESULTS.md)。

2026-11-29 背景假行与跨行笔画复测完成：9条有图像依据的背景候选被拒，657→648裁图，1个1066像素连通块唯一分配。实拍11张CER为raw3.26%、G0.91%、GS1.09%、GB0.94%、GSB/GBS均0.96%；8改善/76相同/0CER退化。298测试和独立复核通过，三页均已见。见[最新背景与连通笔画对比](../framework/COMBINATION_OWNERSHIP_RESULTS.md)。剩余行内背景、涂改及重模糊仍需保守处理和独立页面验证。

2026-11-29 曲线行与首词修订完成：同84份恢复图与固定OCR，实拍11张CER为G 0.91%、GSB 1.36%、GBS 1.16%；g03强透视G从12.60%降至3.84%。全部六分支统一复测，检测数与原行框不变，三页均已见。见[最新曲线行对比](../framework/COMBINATION_CURVE_RESULTS.md)。后续重点为残余错误、保守路由与独立页面验证。

负责人：Charles Zhang。传统 Geometry、公共接口、CLI、已知 Homography 合成及逐图评测已实现。

2026-11-29 正文区域与行框修订复测完成：同84份恢复图像、固定OCR、全部六分支。实拍11张CER为G 2.10%、GSB 2.18%、GBS 1.56%；半合成3张GSB/GBS为16.68%/16.86%，单列。248项测试通过；提取规则在新OCR前完成整批图像复核并冻结。原图像、G/S/B、参考和识别设置不变；全部失败、误检与漏检计分，三页全已见。见[切行修订结果](../framework/COMBINATION_REGION_RESULTS.md)与[协议](../framework/COMBINATION_REGION_STUDY.md)。

曲线行修订见上方最新结果。剩余重点是背景假行、跨行相连笔画、保守路由与独立页面验证；不把切行先导当作通用分割已完成。
2026-11-28 第五轮完成本机CPU的DocRes+MBD实际几何对照，193项测试通过。现有11张照片在四方法统一采样与自动切行后，整页CER为原图26.78%、V1 26.43%、V2 2.00%、DocRes 4.25%；五张中/强透视V2 3.43%、DocRes 7.83%。V2与DocRes行数均11/11正确，但DocRes在g02清晰图裁字、g03强透视产生局部折叠；V2也仍有自动首词/邻行失败。见 [第五轮结果、图和逐图表](RESULTS_V5.md)。三页全已见，均为探索性证据；不得用正确行数代替保字验证。

第三轮已修复人工引导下的行隔离与原图采样退化，原逐行口径V2全11张CER为0.50%，见 [第三轮记录](RESULTS_V3.md)。第四轮首次自动整页对照见 [RESULTS_V4.md](RESULTS_V4.md)；其V2 1.81%使用旧Homography快速采样，第五轮为公平比较稠密场已统一重跑四方法，不能跨表拼数。第二轮纸边检测见 [RESULTS_V2.md](RESULTS_V2.md)，首轮见 [RESULTS.md](RESULTS.md)。V2配合固定传统S/B的首轮组合已完成，见 [组合结果](../framework/COMBINATION_RESULTS.md)：新1280尺度实拍G-only 2.97%、GSB 18.00%、GBS 14.39%，混合变体单列。区域约束、自动切行完善和路由仍需推进；实验自动切行尚未替换其他模块默认评测。

## 方法与边界

| 方法 | 行为 |
|---|---|
| `none` | 保留完整原图与单位变换 |
| `contour` | Canny、边缘单像素膨胀连通、最大轮廓、固定 0.02 周长多边形逼近、Homography |
| `confidence_guided` | 多轮廓/多逼近尺度候选，边缘支持主导的评分，低可靠性时 Hough/RANSAC 回退 |
| `no_fallback` | benchmark 消融：与完整版完全相同配置，仅关闭 Hough/RANSAC |

所有修复方法共享画布、bicubic 插值和纸张比例设置。输入中角点触边、面积极小、退化角度或边缘支持不足的候选被拒绝。
置信度为 **启发式**：`0.7 × 平均有效边界支持 + 0.15 × 面积项 + 0.15 × 宽松角度项`。传统轮廓/Hough使用Canny支持；只有独立区域候选可采用Canny与像素过渡支持的较大值，原始支持另存。逐边门槛、区域匹配、明暗过渡、纸内纹理、邻边延伸和紧凑标记保留分别检查，阈值与证据均写入diagnostics。分数不能跨版本直接当作标定概率比较。
角度项只排除极端形状，不把接近 90° 当作更需要/更不需要修复的证据。
该分数不是概率，也不是透视强度。纸张、屏幕、桌面矩形仍可能混淆；任何照片都能可靠判断页面身份并未得到验证。

第二轮另加入最多四个中心种子纸面区域候选和弱边缘轮廓；区域支持下可以使用较弱的真实边界对比，并检查紧凑暗笔画不被任何改进候选排除。原轮廓基线保持不变。`no_fallback`只关闭Hough，区域候选仍启用。当前纸边恢复改善与OCR改善并不等价，映射后的矩形行框可混入相邻行。

传统流程使用现有 NumPy/SciPy/scikit-image，不需要 OpenCV；DocRes另使用OpenCV、einops和Torch。近平面 Homography 不消除页面卷曲，也不判断文字的语义朝向。
角点顺序适用于大致正向页面：绕凸包排列，以 x+y 最小点为起点；严重旋转可能需要采集侧先统一朝向。

## 公共接口

```python
from framework import Pipeline
from geometry_correction import GeometryConfig, GeometryModule, map_points

module = GeometryModule(GeometryConfig(aspect_ratio=210 / 297))
result = module.run(image)
output, steps = Pipeline([module]).run(image)
mapped = map_points(line_polygon, result.diagnostics['H_input_to_output'])
```

输入为 EXIF 校正后的 RGB 或灰度 float32 `[0,1]`，不原地修改输入。
`run_with_artifacts` 另返回 `overlay`、`detection_edges`、`valid_mask`。
diagnostics 包含正逆矩阵、输入输出尺寸、候选来源、评分、回退、警告，以及映射后的输入有效边界；均可严格 JSON 序列化。
坐标是 `(x,y)` 像素中心，范围 `0..W-1 / 0..H-1`，矩阵方向是 **输入→输出**。
有效掩码表示源像素中心可用区域，不保证 bicubic 全部邻域都在图内。

检测不可靠时默认明确返回 `status=skipped`、单位变换和原图副本，不计作成功修复。
`on_failure=raise` 可改为严格报错。输入错误和运行错误仍抛异常，不会伪装成功。

已知纸张比例使用宽/高，例如 A4 竖向 `210/297`。未知比例按投影后的对边长度近似；不能解释为恢复了真实物理比例。
输出最长边默认 1280，可统一配置；算法不会使用测试真值角点帮助检测或对齐。

## 单图运行

以下命令从仓库根目录执行。当前 Mac 的 `.venv` 复用已有科学计算库，并已安装jiwer、固定TrOCR与DocRes所需依赖。
其他机器可使用独立环境和 `pip install -e '.[dev]'`。

```bash
.venv/bin/python -m geometry_correction restore \
  --input data/photo.jpg --output outputs/geometry/photo.png \
  --config geometry_correction/configs/confidence_guided.json \
  --aspect-ratio 0.7070707071 --artifacts
```

输出新 PNG、同名 JSON 和可选 artifacts；拒绝覆盖原图、已有结果或已有诊断文件。
不自动拉取源码、权重和数据，也不自动启用 ML。

## 数值检查与合成

```bash
.venv/bin/python -m geometry_correction smoke --output outputs/geometry-smoke-NEW
.venv/bin/python -m pytest geometry_correction/tests -q
```

Smoke 使用一页人工重复折线：正面、左右透视、强透视、断边、角点出框，加上两张空白负例。
输出32个方法–输入记录、逐图诊断、CSV、JSON和可独立打开的 `evaluation/REPORT.html`。
断边/出框是开发用困难样例，不能称为独立测试集；参数默认值未经真实数据标定。

真实清晰参考图也可用于已知变换合成。先建立 manifest：

```json
{"records":[{"sample_id":"charles-p01","page_id":"charles-p01","split":"tuning","input":"charles-p01/clear.jpg"}]}
```

```bash
.venv/bin/python -m geometry_correction synthesize \
  --manifest data/geometry/clean.json --output outputs/geometry-synthetic-NEW --long-side 600
.venv/bin/python -m geometry_correction benchmark \
  --manifest outputs/geometry-synthetic-NEW/manifest.json \
  --output outputs/geometry-benchmark-NEW --split tuning \
  --aspect-ratio 0.7070707071 --long-side 600
```

`mild/moderate/strong` 是生成器定义的图像平面四边形，不是相机实测角度；生成矩阵、角点和页面 split 全部保存。
像素指标仅在修复结果与合成来源清晰图具有相同已知比例画布、尺寸和完整有效区域时计算。
原图/跳过图不强行缩放为“配对”图；真实照片也不强行计算 PSNR/SSIM。
清晰参考图须事先裁为页面且具有声明的纸张比例。不同纸张比例分组运行。

## 实拍及 OCR 评测

采集步骤见 [COLLECTION.md](COLLECTION.md)。manifest 支持 JSON `records` 或 JSONL；图片路径相对 manifest。
每条记录必须提供唯一 `sample_id`、原始 `page_id`、`split=tuning/test`、`input`。
可附 `corners`（输入图四角）用于角点误差；出框角点不填虚构真值。
同页全部拍摄、清晰参考和合成变体保持同一 split；工具检查单份 manifest 内的页面泄漏，跨文件统一页面注册仍需团队维护。

```bash
.venv/bin/python -m geometry_correction benchmark \
  --manifest data/geometry/manifest.json --output outputs/geometry-real-NEW \
  --split test --config geometry_correction/configs/confidence_guided.json \
  --aspect-ratio 0.7070707071 --ocr-path /absolute/path/to/local/trocr
```

OCR 是可选研究功能，必须已有 torch、transformers、jiwer 和本地模型目录；不会下载模型。
需额外提供 `transcript_verified=true`、逐行 `lines` 和输入坐标中的逐行四点 `line_polygons`。
相同行多边形随每个结果的矩阵映射，再取轴对齐包围框；不会对原图文字行另做透视拉正。
包围框包含邻行仍可能造成误差，这只是固定标注诊断协议，不是完美单行识别。即使不开OCR，提供行多边形时也记录完整行框裁剪可用数，以暴露裁字/缺行风险。
不完整/不可用行保留参考文本并计空预测；图像/算法失败同样保留记录和 OCR 分母。
主 CER/WER 复用公共评分规则，按字符/词编辑计数汇总；本机现已用校验后的固定TrOCR完成首轮真实推理。

自动行切分、人工多边形诊断与多模块整页识别应分别评测。此入口没有把人工行框结果包装成自动切行结果。

## 校正后的行隔离与原始像素采样

`line_extraction.isolate_lines` 将已有四边形作为行数、顺序和宽泛区域的指引，从图像寻找有序文字脊线与行间空白。每行仅在自己的横向引导范围内寻找局部脊线，范围外保持该行全局脊线，避免较短末行误取上一行末尾文字。相邻行在原坐标网格上隔离；小连通墨迹整体归属，不旋转、不逐行透视拉正，也不以参考文本修改图像。输出仍为灰度/RGB原像素或白色填充。没有墨迹支持的行保留原位置并写入 `missing_line_indices`；大连通域跨行的情况另记入诊断，不保证所有淡笔画均被保留。

`line_sampling.sample_body` 将原始照片→准备图→整页Homography→统一密度→文字区域平移合并为一次图像采样。只分配正文及边距，并检查源支持、投影地平线与内存上限。默认密度为原始/准备尺寸比例的最大值、上限4；因此同时改变采样与分辨率。提高分辨率还会改变图像派生的隔离掩码，不能称为纯插值消融。`density_mode="samegrid"` 可固定准备图网格做诊断，其降采样没有抗混叠预滤波。

已有框架的图像与矩阵接口可以直接接入这两个辅助函数：

```python
from framework.io import read_image
from geometry_correction.line_sampling import sample_body
from geometry_correction.line_extraction import isolate_lines

# prepared_image、result 和 manual_guides 使用同一准备图坐标。
native = read_image(original_photo_path)  # 含 EXIF 朝向处理
tile, guides, sampling, support = sample_body(
    native, result.diagnostics['H_input_to_output'],
    (prepared_image.shape[1], prepared_image.shape[0]), manual_guides,
)
crops, diagnostics, overlay = isolate_lines(tile, guides)
# 送入固定OCR时保持所有行的位置；缺失行计空预测，保留参考分母。
```

准备图必须是原照片完整画面的缩放；如果之前还裁剪或旋转，应另外组合对应坐标变换。人工行数、顺序与区域仍是必需输入，这两个函数没有接管自动整页切行或默认流水线路由。

`python -m geometry_correction.line_study --manifest MANIFEST --output NEW --model LOCAL_TROCR` 固定旧版/新版整页矩阵，对原图、V1、V2分别运行准备图矩形框、准备图隔离、原始密度矩形框、原始密度隔离四种协议。旧矩形框预测仅在RGB像素及模型/识别源码校验一致时复用；新预测按相同RGB字节缓存。`--resume` 可续跑冻结裁切后的识别。输入、源码、模型、逐行图片及错误计数均保存，新目录不能覆盖旧结果。

## 自动找行与整页OCR入口

`automatic_lines.propose_guides(image)`从完整页图估计有序行数与四边形范围，不接收文字、真实行数、人工行框/页面角点或ROI。浅色纸、单列、大致正向英文手写是当前范围；横线、桌布、卷曲及首词轨迹仍可能误检或截字。方向估计只调整分析投影，实际OCR仍使用源RGB像素和固定页H。

```python
from geometry_correction.automatic_lines import propose_guides

guides_page_xy, diagnostics, overlay = propose_guides(page_result.image)
```

四点范围通过该页H的逆矩阵还原到输入坐标，再进入上面的`sample_body`与`isolate_lines`。0行保留空整页预测；1行使用自身矩形框。联合隔离拒绝整个自动提议集时，对全部提议统一取矩形框并记录原因，保留多检，不使用真实行数筛掉候选。

```bash
.venv/bin/python -m geometry_correction.automatic_study --study NEW_STUDY_ROOT --prepare-only
.venv/bin/python -m geometry_correction.automatic_report --study NEW_STUDY_ROOT --contacts-only
# 检查行图、冻结后运行；中断可用同一命令续跑。
.venv/bin/python -m geometry_correction.automatic_study --study NEW_STUDY_ROOT --resume --model weights/trocr
.venv/bin/python -m geometry_correction.automatic_report --study NEW_STUDY_ROOT
```

`NEW_STUDY_ROOT`需要固定输入、页H与人工对照；本轮离线目录`REPRODUCE.txt`提供从已有实验创建新输入目录的完整步骤，不覆盖旧评测。主指标把完整参考和所有预测按阅读顺序连接为整页，额外行产生的文本不删除；行数不相等也能评分。人工引导框只在生成/识别后计算几何一致性与补充逐行指标，不参与提议或主评分配对。相同模型/识别源码/设置且RGB字节完全一致时才复用缓存。

第四轮有66条方法–照片记录，276个固定人工行与293个自动行均保留。图、紧凑逐图数据和结论见 [RESULTS_V4.md](RESULTS_V4.md) 与 [summary.json](results/v4-automatic/summary.json)。这不是带独立留出的自动整页产品验证。

## DocRes 与剩余工作

`docres_geometry.DocResGeometry`已接入固定上游源码与DocRes/MBD两份checkpoint，CPU FP32实测完成。模型对象只加载一次，严格核对权重大小/SHA，安全加载模型state。当前只验证CPU；固定上游前/后处理在构造fixture及11个实际网络输出数组上逐像素一致，未建立官方CUDA神经网络输出等价性。社区镜像权重与官方OneDrive的逐字节等价性未独立确认。

```python
from geometry_correction.docres_geometry import DocResGeometry

module = DocResGeometry()  # 仓库根目录，已有本地源码/权重；不自动下载。
result, artifacts = module.run_with_artifacts(image)
grid = artifacts['backward_grid']  # [y_out,x_out] = (x_input,y_input)
```

`run`返回遵循固定上游线性采样/黑色边界的canonical图，符合公共`RestorationResult`接口。坐标为稠密输出→输入场，没有可供`map_points`使用的页H；后续需要坐标的步骤使用导出的场。模型有限折叠只诊断，不擅自修复。

第五轮主对照显式用`dense_sampling`给raw/V1/V2/DocRes统一渲染、原图一次采样，再使用冻结V4检测/V3隔离；canonical仅作一致性/失败定位。实际44组/385裁图全部保留，198个唯一新裁图由固定TrOCR识别，完整参考与全部预测按整页评分。

```bash
.venv/bin/python -m geometry_correction.docres_study --study NEW_STUDY_ROOT --prepare-only
.venv/bin/python -m geometry_correction.docres_report --study NEW_STUDY_ROOT --contacts-only
# 检查全部实际行图并冻结；保留误检、折叠和失败。
.venv/bin/python -m geometry_correction.docres_study --study NEW_STUDY_ROOT --resume
.venv/bin/python -m geometry_correction.docres_report --study NEW_STUDY_ROOT
```

新目录需要复制固定输入、页H/manifest、旧OCR元数据与精确RGB缓存；第五轮完整输出中的`REPRODUCE.txt`给出完整步骤、精确版本和选择性资源获取脚本。权重来源另见`configs/docres_model_sources.json`，只含两份必要几何模型；不要用这个两模型列表覆盖已有含TrOCR的全局来源清单。最新表与紧凑44条预测见 [RESULTS_V5.md](RESULTS_V5.md) 和 [summary.json](results/v5-docres/summary.json)。

五轮几何先导及两种G/S/B顺序的组合、正文区域和曲线切行修订已完成，传统基础/改进/实际ML具备同集比较。曲线行和主要首词得到改善，但增强后的背景假行、跨行相连笔画及重模糊仍有失败；后续可做crop-only消融、保守跳过/路由与独立页面验证。三页均已用于开发，后续复测继续标为探索；独立泛化结论需要另外留出页面。
目前只有 `no_fallback` 是独立受控消融，基础版还改变候选搜索与可靠性策略；不能把两者差异全部归因于评分。
去掉评分、去掉跳过、自动切行及混合退化实验仍需补充。
