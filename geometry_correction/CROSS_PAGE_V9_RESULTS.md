# p09行首与S分支纸张背景修复：V9开发回归

2026-12-01完成固定V8恢复像素上的重新切行、识别和独立核对。扩展14张的CER为Raw 2.88%→2.62%、G 2.88%→2.62%、G→S 5.50%→2.93%、G→B 2.62%→2.26%、G→S→B 6.79%→1.81%、G→B→S 7.18%→5.66%。七张实体页全部已见，未补拍，本轮不是新盲测。

三组主结果分别计分，不池化总CER；同页多拍相关。完整参考与全部预测按实际顺序连接，额外行、漏行、缺失裁图、零行和失败均保留，不根据文件名、转录、OCR文本或预期行数筛选，也不逐图挑选最优分支。

## 实现与固定控制

共享行首延展改为逐组件保留有效前缀；新增仅供切行的显式raster/polygon纸张区域，用跨尺度可见边界和独立强弱字覆盖判定，证据不足则跳过。保护一直传到proposal、白化和gutter裁切。新增受限的纸边/纹理假行检查，并移除曲线归属中的第三处绝对亮度否决，保留距离、形状、行序与归属约束。

28份输入、H/output shape、168份G/S/B恢复PNG/float、S/B配置及固定八文件TrOCR控制继承V8；Raw也使用同一套当前切行、隔离与清理。新增/变化源以冻结run为准：geometry_correction/automatic_lines_v3.py, geometry_correction/curved_lines.py, geometry_correction/line_extent.py, geometry_correction/paper_domain.py, geometry_correction/row_cleanup.py, geometry_correction/text_region.py。

## 三组主结果

旧真实11张来自3页，4044字符/726词/92参考行；扩展真实14张来自4页，6449字符/1147词/127参考行；半合成3张仍来自旧3页，1103字符/199词/25参考行，不新增实体页。

### 旧三页：11张真实照片

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 3.09%→3.09% | 7.44%→7.44% | 125→125/4044 | 54→54/726 | 92→92/92 | 0→0 | 0/11/0 |
| G | 0.91%→0.91% | 3.03%→3.03% | 37→37/4044 | 22→22/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→S | 0.84%→0.84% | 3.17%→3.17% | 34→34/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→B | 0.94%→0.94% | 3.31%→3.31% | 38→38/4044 | 24→24/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→S→B | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |
| G→B→S | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 92→92/92 | 0→0 | 0/11/0 |

### 扩展四页：14张真实照片

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 2.88%→2.62% | 7.76%→7.06% | 186→169/6449 | 89→81/1147 | 127→127/127 | 0→0 | 3/10/1 |
| G | 2.88%→2.62% | 7.76%→7.06% | 186→169/6449 | 89→81/1147 | 127→127/127 | 0→0 | 3/10/1 |
| G→S | 5.50%→2.93% | 10.37%→7.41% | 355→189/6449 | 119→85/1147 | 133→129/127 | 0→0 | 4/9/1 |
| G→B | 2.62%→2.26% | 7.41%→6.45% | 169→146/6449 | 85→74/1147 | 127→127/127 | 0→0 | 3/11/0 |
| G→S→B | 6.79%→1.81% | 12.73%→5.93% | 438→117/6449 | 146→68/1147 | 133→127/127 | 0→0 | 6/8/0 |
| G→B→S | 7.18%→5.66% | 11.77%→9.94% | 463→365/6449 | 135→114/1147 | 135→132/127 | 0→0 | 3/10/1 |

### 旧三页派生：3张半合成输入

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 66.82%→66.82% | 83.92%→83.42% | 737→737/1103 | 167→166/199 | 20→20/25 | 0→0 | 1/1/1 |
| G | 60.20%→61.74% | 79.40%→80.90% | 664→681/1103 | 158→161/199 | 25→25/25 | 0→0 | 0/2/1 |
| G→S | 15.96%→15.96% | 25.63%→25.63% | 176→176/1103 | 51→51/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B | 30.83%→31.10% | 45.73%→44.72% | 340→343/1103 | 91→89/199 | 25→25/25 | 0→0 | 1/1/1 |
| G→S→B | 13.33%→13.33% | 22.61%→22.61% | 147→147/1103 | 45→45/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B→S | 13.60%→13.60% | 22.61%→22.61% | 150→150/1103 | 45→45/199 | 25→25/25 | 0→0 | 0/3/0 |

旧11张真实照片六分支的规范化CER/WER汇总均不变；这不代表每条预测、raw指标或裁图均不变，逐拍变化仍完整保留。

## 预声明次要子集

以下四个子集另列，不作为额外独立页面。

### legacy_five_tilts

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 6.15%→6.15% | 13.41%→13.41% | 113→113/1838 | 44→44/328 | 42→42/42 | 0→0 | 0/5/0 |
| G | 1.20%→1.20% | 3.05%→3.05% | 22→22/1838 | 10→10/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→S | 0.92%→0.92% | 3.35%→3.35% | 17→17/1838 | 11→11/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→B | 1.14%→1.14% | 3.35%→3.35% | 21→21/1838 | 11→11/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→S→B | 1.31%→1.31% | 3.96%→3.96% | 24→24/1838 | 13→13/328 | 42→42/42 | 0→0 | 0/5/0 |
| G→B→S | 1.14%→1.14% | 3.66%→3.66% | 21→21/1838 | 12→12/328 | 42→42/42 | 0→0 | 0/5/0 |

### legacy_medium3

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 5.71%→5.71% | 12.56%→12.56% | 63→63/1103 | 25→25/199 | 25→25/25 | 0→0 | 0/3/0 |
| G | 0.45%→0.45% | 2.01%→2.01% | 5→5/1103 | 4→4/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S | 0.73%→0.73% | 3.02%→3.02% | 8→8/1103 | 6→6/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B | 0.45%→0.45% | 2.01%→2.01% | 5→5/1103 | 4→4/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→S→B | 1.00%→1.00% | 3.52%→3.52% | 11→11/1103 | 7→7/199 | 25→25/25 | 0→0 | 0/3/0 |
| G→B→S | 1.18%→1.18% | 4.02%→4.02% | 13→13/1103 | 8→8/199 | 25→25/25 | 0→0 | 0/3/0 |

### extension_clear4

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 1.90%→1.14% | 6.12%→3.98% | 35→21/1842 | 20→13/327 | 37→37/37 | 0→0 | 1/3/0 |
| G | 1.90%→1.14% | 6.12%→3.98% | 35→21/1842 | 20→13/327 | 37→37/37 | 0→0 | 1/3/0 |
| G→S | 5.97%→1.25% | 10.70%→4.28% | 110→23/1842 | 35→14/327 | 39→37/37 | 0→0 | 2/2/0 |
| G→B | 1.90%→0.92% | 6.42%→3.67% | 35→17/1842 | 21→12/327 | 37→37/37 | 0→0 | 1/3/0 |
| G→S→B | 6.19%→1.52% | 11.62%→4.89% | 114→28/1842 | 38→16/327 | 39→37/37 | 0→0 | 2/2/0 |
| G→B→S | 7.44%→2.71% | 12.54%→6.73% | 137→50/1842 | 41→22/327 | 41→38/37 | 0→0 | 1/2/1 |

### extension_shadow10

| 分支 | CER V8→V9 | WER V8→V9 | 字符错误/分母 | 词错误/分母 | 行数/参考 | 失败数 | CER改善/相同/退化 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Raw | 3.28%→3.21% | 8.41%→8.29% | 151→148/4607 | 69→68/820 | 90→90/90 | 0→0 | 2/7/1 |
| G | 3.28%→3.21% | 8.41%→8.29% | 151→148/4607 | 69→68/820 | 90→90/90 | 0→0 | 2/7/1 |
| G→S | 5.32%→3.60% | 10.24%→8.66% | 245→166/4607 | 84→71/820 | 94→92/90 | 0→0 | 2/7/1 |
| G→B | 2.91%→2.80% | 7.80%→7.56% | 134→129/4607 | 64→62/820 | 90→90/90 | 0→0 | 2/8/0 |
| G→S→B | 7.03%→1.93% | 13.17%→6.34% | 324→89/4607 | 108→52/820 | 94→90/90 | 0→0 | 4/6/0 |
| G→B→S | 7.08%→6.84% | 11.46%→11.22% | 326→315/4607 | 94→92/820 | 94→94/90 | 0→0 | 2/8/0 |

## 全部逐拍退化

此处列出CER、WER、raw CER或raw WER任一变差的配对；主表改善/相同/退化按CER计数。未归一化指标保留全部原始文本差异；规范化评分可能掩盖大小写/标点，也可能因不同识别错误相抵而保持同一错误数，不能把raw-only变化全部解释为格式差异。

168个分支配对中，8条规范化CER或WER退化，另12条仅未归一化指标退化（部分是标点，部分是不同错误相抵）。完整前后预测保存在退化明细JSON；不同分支是不同配对，不冒充独立实体页。

| 输入 | 组 | 分支 | 退化指标 | CER | WER | 字符错误 | 词错误 | 行数/参考 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| charles-g02-tilt-medium | legacy_real11 | G→S→B | raw_wer | 2.45%→2.45% | 8.57%→8.57% | 9→9 | 6→6 | 8→8/8 |
| charles-g03-tilt-medium | legacy_real11 | G | raw_cer | 0.00%→0.00% | 0.00%→0.00% | 0→0 | 0→0 | 8→8/8 |
| charles-g03-tilt-medium | legacy_real11 | G→B | raw_cer | 0.00%→0.00% | 0.00%→0.00% | 0→0 | 0→0 | 8→8/8 |
| charles-g03-tilt-strong | legacy_real11 | G→B | raw_wer | 3.56%→3.56% | 9.52%→9.52% | 13→13 | 6→6 | 8→8/8 |
| charles-g01-tilt-medium-added-mixed | mixed3 | Raw | cer,raw_cer | 82.97%→83.51% | 92.42%→90.91% | 307→309 | 61→60 | 4→4/9 |
| charles-g01-tilt-medium-added-mixed | mixed3 | G | cer,wer,raw_cer,raw_wer | 54.59%→59.19% | 72.73%→78.79% | 202→219 | 48→52 | 9→9/9 |
| charles-g02-tilt-medium-added-mixed | mixed3 | Raw | wer,raw_wer | 70.92%→70.38% | 88.57%→90.00% | 261→259 | 62→63 | 8→8/8 |
| charles-g02-tilt-medium-added-mixed | mixed3 | G→B | cer,wer,raw_cer,raw_wer | 68.75%→70.92% | 90.00%→91.43% | 253→261 | 63→64 | 8→8/8 |
| writer1-p08-clear | extension_real14 | G→B→S | cer,wer,raw_cer,raw_wer | 3.84%→5.87% | 10.84%→13.25% | 17→26 | 9→11 | 9→9/8 |
| writer1-p08-shadow-hard-dark | extension_real14 | Raw | cer,wer,raw_cer,raw_wer | 6.55%→7.00% | 15.66%→16.87% | 29→31 | 13→14 | 8→8/8 |
| writer1-p08-shadow-hard-dark | extension_real14 | G | cer,wer,raw_cer,raw_wer | 6.55%→7.00% | 15.66%→16.87% | 29→31 | 13→14 | 8→8/8 |
| writer1-p09-shadow-soft | extension_real14 | G→S | cer,wer,raw_cer,raw_wer | 9.58%→12.29% | 10.84%→16.87% | 46→59 | 9→14 | 9→9/8 |
| writer1-p09-shadow-soft | extension_real14 | G→B→S | raw_wer | 6.88%→6.25% | 9.64%→9.64% | 33→30 | 8→8 | 9→9/8 |
| writer1-p09-shadow-hard | extension_real14 | Raw | raw_cer | 2.92%→2.92% | 8.43%→8.43% | 14→14 | 7→7 | 8→8/8 |
| writer1-p09-shadow-hard | extension_real14 | G | raw_cer | 2.92%→2.92% | 8.43%→8.43% | 14→14 | 7→7 | 8→8/8 |
| writer1-p09-shadow-hard | extension_real14 | G→B | raw_cer,raw_wer | 3.12%→3.12% | 7.23%→7.23% | 15→15 | 6→6 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | Raw | raw_cer,raw_wer | 6.46%→6.46% | 14.46%→14.46% | 31→31 | 12→12 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | G | raw_cer,raw_wer | 6.46%→6.46% | 14.46%→14.46% | 31→31 | 12→12 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | G→B | raw_cer,raw_wer | 5.21%→5.21% | 10.84%→10.84% | 25→25 | 9→9 | 8→8/8 |
| writer1-p09-shadow-hard-dark | extension_real14 | G→B→S | raw_cer,raw_wer | 7.50%→7.50% | 14.46%→14.46% | 36→36 | 12→12 | 9→9/8 |

实际退化解释：p09柔影GS的无正文纸顶假行仍在，其预测从THE COOPERATIONAL REPORT变为THE BITS…（BITS共7次），整页净增+13字符/+5词；Several正文字形仍在，不能当作新裁掉Several。p08-clear GBS的After正文可见，但大空白、第9纸/孔洞假行和正文错识均保留，整页净增+9字符/+2词，不能把全部退化只归给额外假行。p08最深阴影Raw/G两版均看得见Fresh rain正文，新预测出现不同错误前缀，各增+2字符/+1词；两分支使用同一图像/控制，不是两个独立照片失败，具体原因未由消融分离。另4条规范化退化配对来自重模糊半合成输入：恢复图控制固定、行数不变，但裁图尺寸/空白改变；没有消融，不能宣称精确原因或证明无微小笔画损失。

完整解释与图像来源：[paired-analysis.json](results/v9-prefix-paper-domain/audit/paired-analysis.json) · [regression-interpretation.json](results/v9-prefix-paper-domain/audit/regression-interpretation.json)。

完整逐拍参考、旧/新预测和规范化/raw评分见[168条记录](results/v9-prefix-paper-domain/records.json)；全部退化的完整预测见[退化明细](results/v9-prefix-paper-domain/paired-regressions.json)。未从识别文本推断缺字发生在哪一处理层。

## 实图成功证据与剩余失败

p09柔影Raw的The、p09最深阴影GS的Several首S、p09清晰GBS末行We在最终actual crop中可见；局部图像保留与整页OCR评分是两项证据，不能据此宣称普遍墨迹完整。

- p08-clear GBS仍保留巨大空白尾部和额外纸张/孔洞假行。
- p08/p09柔影GS与GBS仍有纸顶假行、桌垫和孔洞；不可靠纸张域保守跳过。
- p08最深阴影GBS仍有顶边假行，以及V8已存在的stands首s进入下一Fresh行的归属问题。
- p09最深阴影GBS仍有顶边假行与背景碎片；纸张域通过不等于假行全部清除。
- 旧Raw强透视残缺、跨行碎片和半合成重模糊识别失败仍需结合完整预测与actual crops解释。规范化CER/WER相同不代表预测或raw指标全部相同；大小写、标点与格式变化可能仅反映在raw指标中。正确行数、原RGB身份和审计通过均不证明所有字完好。

## 七幅保存结果图

![旧真实11张CER](results/v9-prefix-paper-domain/figures/01-legacy_real11-cer.png)

![扩展真实14张CER](results/v9-prefix-paper-domain/figures/02-extension_real14-cer.png)

![半合成3张CER](results/v9-prefix-paper-domain/figures/03-mixed3-cer.png)

![p09柔影Raw行首前后](results/v9-prefix-paper-domain/figures/04-p09-prefix.png)

![S目标完整proposal](results/v9-prefix-paper-domain/figures/05-S-full-proposals.png)

![S目标全部当前行图](results/v9-prefix-paper-domain/figures/06-S-all-current-crops.png)

![旧I及深阴影保护例](results/v9-prefix-paper-domain/figures/07-old-I-deep-guards.png)

## 执行、核对与存储

409项项目测试通过；另有11项报告存储辅助测试，两者单列。独立实现重算168条规范化/raw整页评分与42组汇总，核对冻结来源、配置、恢复、裁图键、缓存和实际模型路径。冻结数值源55份，实际裁图RGB键检查1466次。4096历史缓存值保持不变，本轮新识别212个键，仅一次最终识别运行。审计一致不等于算法全部成功。

完整持久冻结执行目录是 /Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/geometry-crosspage-v9-20261130/verified-execution；顶部目录 /Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/geometry-crosspage-v9-20261130 仅存展示报告及原prepared历史，不称其原PNG编码全部属于新执行。报告图片从已核验执行目录逐字节复制。若存储恢复使用相同decoded shape/RGB但不同PNG编码的别名，只主张经记录的像素身份，不主张原文件编码身份。原V8历史目录和来源声明保持不变。

识别receipt记录的真实模型/库位置：/private/tmp/ece253-crosspage-v7-local-model；/private/tmp/ece253-crosspage-v7-torch/torch/__init__.py；/private/tmp/ece253-transformers-identical-y02hocnv/site-packages/transformers/__init__.py。这些实际运行路径与后续持久交付位置分别记录，未重写历史receipt。

计时原值：识别主体perf_counter 158.45秒，内部读取/解码/缓存/计分 141.26秒，UTC跨度 158.45秒。范围：After initial freeze/model-file checks and Torch import; includes combo model construction, OCR loop and final verification; excludes process startup/preflight。若UTC与perf不符，原因未确定，不推测；恢复阶段继承时钟不冒充本轮实测，也不报告端到端延迟。

七幅图的SHA与人工检查记录已核对；离线HTML链接/PNG CRC检查通过。浏览器渲染检查状态：False。没有独立角点/墨迹像素真值，也没有未见作者/设备泛化验证。

[完整图文报告](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/geometry-crosspage-v9-20261130/REPORT.html) · [完整持久结果](/Users/charleszhng/Documents/Codex/2026-11-18/referenced-chatgpt-conversation-this-is-an/outputs/geometry-crosspage-v9-20261130/verified-execution/evaluation/results.json) · [冻结协议](CROSS_PAGE_V9_STUDY.md) · [独立POST](results/v9-prefix-paper-domain/audit/postflight-review.json) · [全部42汇总](results/v9-prefix-paper-domain/report-summary.json)
