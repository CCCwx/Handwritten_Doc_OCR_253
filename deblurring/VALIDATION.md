# 验证记录

## 当前完整模块

当前 49 项测试通过，除下述基础验证外，还覆盖频谱运动估计、auto 类型选择、局部融合覆盖、去斜和行框、OCR 规范化/编辑计数、冻结参数与数据清单一致性、测试页面泄漏拒绝、测试前必须冻结选择、报告的计数加权汇总，以及模型来源快照重放/校验和拒绝损坏文件。

实际模型已运行：PyTorch 2.9.1+cu128 / torchvision 0.24.1、RTX 5060 Laptop。DocRes 使用上游 commit `d3e3a18c7c7ad10e4615ca2eb6a10f83128d8560` 的架构，真实 state dict 和官方任务提示；TrOCR 使用本地 Microsoft 预训练快照、FP32 固定 greedy 解码。

单块上游等价性验证命令：`python -m deblurring.verify_model`。257×389 的非八倍尺寸输入，原上游 FP16 NumPy 写回与本地 FP32 写回最大相差 1 个 8-bit 灰度级；上游仅统一为 FP32 写回后与本地逐像素一致。这验证通道、补边、提示和真实权重调用，不把分块与整页注意力上下文说成相同。

还通过真实 CLI 跑通上游 `input/for_debluring.png` 的 200×200 RGB 示例，输出 `outputs/deblur-study/verification/official_example_docres.png`。它是推理复现检查，没有对应真值，未捏造该样例的 PSNR/CER。

框架交付配置的真实 CLI 验证：用 `configs/pilot_selected.json` 处理同一留出图，输出与 study 的分块自适应结果逐像素一致（`verification/public_interface_equivalence.json`）。最终采集清单校验 21/21、READY；所有 21 张原始照片 SHA-256 与准备阶段一致，原始转录模板保留，审阅转录单独保存。

完整实验覆盖本地 3 页/21 张真实照片及 18 个额外已知退化合成样本，包含无处理、固定 RL/Wiener/RL-TV、固定核/无 TV/无提前停止消融、自适应全局/分块、实际 DocRes，以及合成已知核 RL 控制。前两页选参数并冻结，再评测第三页。实际逐图指标、OCR 文本、哈希和图文报告位于 `outputs/deblur-study/`；复现步骤见 `STUDY.md`。

## 第一版基础验证（历史数值检查）

环境：Windows，Python 3.13.7；具体数值/图像/测试依赖见根目录 `requirements-lock-py313.txt`。本记录只描述已实际运行的验证。

## 自动测试

```powershell
New-Item -ItemType Directory -Force .tmp | Out-Null
.\.venv\Scripts\python.exe -m pytest -q --basetemp .tmp/pytest-local
```

第一版曾有 35 项测试（原有 31 项，加采集工具 4 项），覆盖：

- Gaussian/motion 核的非负性、归一化、中心和白场保持；非法 PSF 拒绝。
- 四种传统方法在已知核人工笔画样本上的恢复，输入不可变、输出范围与类型。
- 运动模糊已知核恢复、RGB 通道隔离、低纹理回退和残差停止。
- Gaussian 边缘估计随合成模糊增强而增长。
- TV 散度与 TV 数值梯度的符号一致；TV=0 时自定义迭代与基础 RL 对齐。
- 清单路径、合成可复现、批量指标、独立 CLI 和防覆盖。
- 拒绝同页跨 split、拒绝 test 校准、查表参数兼容性与 tuning/test 页面重叠。
- 公共 Pipeline 的真实模块集成、顺序和恒等流程。
- DocRes 子进程协议与失败传播。**这两项使用 dummy CLI，只验证路径/参数/文件传输，未运行真实模型。**
- 采集模板不覆盖文件、人工转录未确认时禁止导出、真实图保持未配准、重复照片与越界路径拒绝、合成清单保留转录及页面 split。采集测试使用临时随机图片，不是实际收集的数据。

已实际执行 `pip install -e ".[dev]"`，验证安装成功、`deblur --help` 可用。

## 可复现实验

```powershell
.\.venv\Scripts\python.exe -m deblurring.smoke --output outputs/deblur-smoke
```

96×128 灰度人工笔画，Gaussian σ=1.2，无额外噪声，20 次迭代上限，TV 权重 0.005。按落盘后的 8-bit 图像计算，得到：

| 方法 | 已知核 PSNR (dB) | 已知核 SSIM |
|---|---:|---:|
| 模糊输入 | 21.58 | 0.9096 |
| 固定 RL | 25.50 | 0.9322 |
| Wiener–Hunt | 23.95 | 0.9428 |
| RL-TV | 26.35 | 0.9453 |
| adaptive_rl | 26.35 | 0.9453 |

此次实际产物目录为 `outputs/deblur-smoke-v2/`，包括 `comparison.png`、已知核/估计核的 CSV 与逐方法 JSON。该目录现随私有研究归档分发，命令也可重新生成。

这里 adaptive_rl 传入已知核，没有启用已标定查表，20 步内也未触发提前停止，因此与固定 RL-TV 相同。这组结果不能证明自动估核、自适应停止、真实手写识别或任意图像的收益。

还实际执行了 `calibrate` CLI：以该人工样本为 tuning-only 输入、单个 sigma 分箱、候选 5/10，确认能够生成查表。这只是工具运行验证，不是正式手写数据标定。

## 结论边界

人工笔画检查不代表真实手写性能；当前真实结果以完整报告为准。本批仅有一个作者标签、一个设备标签、两个 tuning 页与一个独立测试页，不足以声明跨作者/设备泛化或统计显著性。Gaussian 查表两个分箱都选中 35，不能宣称分箱本身已有强度自适应增益。真实运动未必是全局直线核，局部分块只是近似。HCCD/IAM 外部验证和三模块组合尚未完成。
