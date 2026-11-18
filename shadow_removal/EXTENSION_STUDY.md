# 四页手机扩展实验：运行与协议

用户于 2026-11-15 授权启动。本轮输出为 `outputs/shadow-extension-study-20261115/`，不覆盖此前 Sony 三页实验。

## 数据与固定划分

主实验包含 4 张清晰参考、10 张真实阴影图，共 14 张实拍。全部 20 张上传原图保留并记录 SHA-256。

| 页面 | 作者与设备 | split | 主实拍条件 | 实际文字行数 |
|---|---|---|---|---:|
| p06 | Qianli Ma，HUAWEI LIO-AN00 | tuning | clear、soft、hard | 10 |
| p07 | Qianli Ma，HUAWEI LIO-AN00 | tuning | clear、soft、hard | 11 |
| p08 | Qile Zhang，iPhone 16 Pro 页面组 | test | clear、soft、新 hard、新 hard_dark | 8 |
| p09 | Qile Zhang，iPhone 16 Pro 页面组 | test | clear、soft、新 hard、新 hard_dark | 8 |

设备依据前次 EXIF 和用户确认；四张新补拍仅有方向 EXIF，未独立从这四张的 EXIF 再确认机型。p06/p07 两张原有 hard_dark 来源不明，排除主真实实验；旧 p08/p09 hard/hard_dark 保留为辅助/追溯版本，不混用 sample_id，也不算新页面。

作者、手机、环境与纸张同时随 split 改变，因此这是跨场景留出，不能分离作者效应或设备效应。没有铅笔验证，真实边缘也不是理想阶跃。

## 输入审核

正式转录按物理行修正为 10/11/8/8 行；p07 的实际错拼 `lables` 保留。采集配置指向实际文件名，p08/p09 硬阴影优先使用无 `_p3`/`_p4` 后缀的新图。只调整元数据，不重命名或修改照片。

输入保留 RGB，按 EXIF 转正，裁取预定正文区域并统一到宽 1280。横线纸使自动行提议漏行、误纳空白横线和打孔；已在任何 OCR/恢复前根据原图审核固定矩形行框。辅助提议对横线纸使用垂直开运算抑制横线，随后人工检查，并不把这一步当作自动切行成绩。残余倾斜仍可能让矩形行框带入邻行角落。

正式输入仅使用 `prepared-final/` 与 `synthetic-final/`。早期 `prepared/`、`synthetic/` 和 `input-review/` 为源图审核过程证据，不用于正式调参或评测。所有方法共用最终输入和行框；禁止根据测试预测再修改行框。

## 选参与方法

每张清晰页生成 7 个单因素合成阴影，共 28 张；连同实拍，最终清单为 42 个输入。阴影条件为中心条件及两档暗度、覆盖和边缘软硬，没有额外加入模糊或透视。

本轮使用 `tune --objective real_cer`：仅在 p06/p07 的 4 张真实阴影图上比较四组完整改进配置，窗口倍数为 6/10、平滑 sigma 为 1.5/3。按逐行编辑计数汇总的真实 tuning CER 选参，平局时依次比较 WER、合成 tuning PSNR。测试页没有参与识别或评分。gamma 固定 1、最大增益 8。

已选定窗口倍数 6、sigma 3，真实 tuning CER 为 2.78%。固定窗口基础版独立固定为 window=31、sigma=3，不随改进版搜索变化。

两个 split 均运行以下 10 种预先声明的方法；四种核心方法为主结果，其余是诊断消融，不根据 test 重新选择部署方法：

- `none`：准备后的原图。
- `fixed`：固定窗口基础版。
- `stroke_aware`：完整改进版。
- `docres`：本地真实 DocRes 权重，最长边 1024、FP16 CUDA、全图背景 prompt 与照明场恢复。
- `adaptive_only`：仅窗口自适应，关闭文字保护、逐通道和增益上限。
- `adaptive_mask`：窗口自适应加文字保护，使用共享亮度增益、无增益上限。
- `no_adaptive_window`：只关闭完整版的窗口自适应，其余保持一致。
- `no_mask`：只关闭文字保护。
- `no_color`：只关闭逐通道校正。
- `gamma_095`：仅将 gamma 从 1 改为 0.95。

调参 split 20 个输入、200 个方法结果；test split 22 个输入、220 个方法结果。总计 420 个评测结果、3860 行评测预测；四组选参另有 168 行 tuning 预测，不合入正式评测平均值。

TrOCR 权重、greedy 解码、batch=8、max_new_tokens=96 固定，不训练或微调。主 CER/WER 使用小写、去标点、空白归一规则，保留 raw 指标与逐行参考/预测。真实图未配准，像素指标留空；合成严格配对计算 PSNR/SSIM。修复耗时不含 OCR/模型加载，未作独立计时重复试验。

## 复现

从当前已经审核的采集配置，在新的空目录完整重跑：

```powershell
.\shadow_removal\run_study.ps1 -CaptureDirectory data/shadow_capture_extension -OutputDirectory outputs/shadow-extension-rerun -TuningObjective real_cer -AllTestAblations -ReviewMetadataDirectory outputs/shadow-extension-study-20261115/audit
```

从保存的结果重新生成图文报告，不重跑模型：

```powershell
.\.venv\Scripts\python.exe -m shadow_removal.pilot_report --root outputs/shadow-extension-study-20261115
```

报告根据 `audit/report-context.json` 选择正式清单，记录实际人数、页面数、手机组和排除条件。旧三页报告仍有独立上下文，不混入本轮汇总。

代码检查本轮 81 项通过，包括清晰参考人工行框、单张照片独立 ROI、窗口消融隔离、真实 CER 调参不读取测试预测、未审核转录拒绝调参等检查。
