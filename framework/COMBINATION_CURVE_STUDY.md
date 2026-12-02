# 曲线行复测协议

本文保留曲线行修订的历史协议。当前入口进一步使用候选背景复核和 `connected_lines.py`；重放本轮须用其冻结源码，最新入口见 [COMBINATION_OWNERSHIP_STUDY.md](COMBINATION_OWNERSHIP_STUDY.md)。

本轮使用现有三页的11张实拍和3张既有半合成混合变体，不补拍。直接比较上一轮正文区域/行框版本和新版曲线隔离，实拍、半合成分开，五倾斜和三中等是重叠子集。所有页面已用于开发，没有新留出页面。

## 变化范围

`automatic_lines_v2.py`、`text_region.py`、`line_extent.py`及历史`line_extraction.py`不变。组合入口改用`curved_lines.py`：正文支持锚点向两端连续追踪，限制相邻窗口跳行；无原始墨迹支持时不用邻行平滑尾部充当证据；重复边缘实心孔洞只影响分析掩码。以曲线确定像素归属后恢复有界行首范围。截断于分析ROI/实际源图边界的分量不能成为新扩框锚点，孤立小点需要行内字高支持；原行框不因此缩小。

API只有最终处理图及自动提议的有序行框。页名、转录、预期行数、人工ROI、OCR和CER均不参与数值决策。检测数和原行框完全沿用上一轮，行标识/顺序不变。最终裁图像素为处理后页同位置RGB或白色；不做曲线重采样，也不从未经S/B的原图取像素。全局正文ROI外的词仍不保证找回。

## 固定内容

复制首轮组合的全部84份处理float数组、PNG和154条阶段记录，不重跑或调参G/S/B。G为已有V2 H和画布，S/B仍为既选传统配置。半合成沿用加退化前的G，不验证联合退化下找纸边。B灰度正文参数用于RGB整页的迁移局限保留。历史V5原生采样G=2.00%不拼入本轮1280整页结果。

固定本地TrOCR八文件、处理器/识别源码、CPU4线程、greedy、batch8、max_new_tokens96。只有相同RGB形状/字节以及模型/设置完全相同才命中上一轮2,383条兼容缓存。

按阅读顺序连接全部参考与全部预测，统一小写、去标点、合并空白，计算完整页CER/WER，CER不截到100%。额外行、零行、缺失裁图、空预测和回退/错误均保留。0行为空页预测，1行用自身矩形框；联合隔离拒绝时全部行统一bbox回退，不根据参考清理行或逐图选最好方法。

## 顺序与复现

每次使用未占用的输出目录。复制原输入/配置/来源，以及上一轮run、results、兼容cache；恢复父目录是首轮组合，比较父目录是正文区域修订版，两者身份分开记录。

```bash
.venv/bin/python -m framework.combination_study --study NEW \
  --reuse-restoration-from ORIGINAL --prepare-only
.venv/bin/python -m framework.combination_curve_report --study NEW --contacts-only
```

先检查全部84份提议/隔离图和14张六分支实际裁图联系表，检查预先定义的57个首词窗、18个词尾/短行保护窗、12个完整尾行代理。坐标只作为QA，不给数值模块。开发草稿若有新增裁字/背景误接则保留为未评分HOLD，按图像证据修复后重新准备整批；不能运行新OCR后追分调参。

独立检查所有恢复字节相同、源图/白色像素、曲线及分隔线逐列有序、完整行槽、输入/配置/模型/源码冻结。图像复核允许完整计分后，冻结QA、测试、裁图、图表证据及来源，再运行：

```bash
.venv/bin/python -m framework.combination_study --study NEW --resume
.venv/bin/python -m framework.combination_curve_report --study NEW
```

随后独立复算全部84页CER/WER、657个检测/预测位置及24条微平均，并验证缓存恰为历史键与新RGB键的并集。旧档案保存性采用之前已核验SHA加当前元数据检查，元数据漂移才重新读SHA；不声称重新读取了所有冷存储旧图。记录中的恢复耗时是继承值；新提取和OCR耗时单列，均不是完整系统延迟。

完整本机研究目录为`outputs/pipeline-v3-curve-20261129`（位于当前Codex聊天目录），其中`REPRODUCE.txt`记录绝对路径，`evaluation/frozen-source/`保存数值版本，`replay/`保存独立验证/缓存来源，`REPORT.html`展示全部失败与预测。HTML只做离线链接/图片检查，未验证浏览器渲染。最终数值和残余问题见[结果](COMBINATION_CURVE_RESULTS.md)。
