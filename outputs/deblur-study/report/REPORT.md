# 去模糊模块：真实手写试采与可控合成实验

## 结论与适用范围

本批照片合格，可以用于独立去模糊试验。共 3 个不同手写页面、21 张原始照片（3 清晰 + 18 模糊），按采集清单归为同一作者 writer1 和一个设备标签 phone1；实际设备型号尚未提供，不能仅凭标签断言具体手机型号。用户已确认第 2 页也是墨水笔，本批不作为铅笔对照。前两页用于选择参数，第三页留出测试。另从清晰参考生成 18 个已知退化样本。**这是小规模先导实验，不是 Proposal 的全量数据集或跨作者泛化结论。**

第三页真实拍摄的无去模糊基线 CER 为 **40.07%**；训练页选出的传统方法是 **分块自适应**，留出 CER 为 **32.18%**；DocRes 留出 CER 为 **21.72%**。下面完整展示所有方法，包括没有改善的结果。

![主要留出结果](figures/08_key_result.png)

相对基线，调参页选定传统方法降低 CER 7.88 个百分点，DocRes 降低 18.35 个百分点。这些是本页的描述性差值，不是统计显著性声明。

同一测试页的清晰参考图 CER 为 1.97%，说明识别器在清晰输入上仍有误差，也说明模糊后的损失没有被完全消除。它是实际清晰参照，不是理论性能上界。

## 1. 照片检查与 S2/S3 问题

![真实样本检查](figures/01_capture_quality.png)

所有原图均保留。清晰参考实际名为 `clear.jpg`，清单已适配。照片横置，实验统一逆时针旋转 90°、转换灰度、统一图像尺度，并进行相同的轻微去斜和文本区域裁剪；这些公共操作对所有方法一致。“不去模糊”指经过这些共同输入准备后不做恢复，不是把方向错误的原图直接送入 OCR。

![标签与清晰度](figures/02_nominal_severity.png)

清晰度代理分数中，第 01 页失焦、第 01 页抖动出现 S3 高于 S2 的情况。这不需要重拍，也不应偷偷交换文件名。分数是各文本行 `Var(Laplacian)/Var(intensity)` 的中位数，会受笔画、噪声和运动方向影响；它不是已知物理模糊强度。

部分真实抖动在页面不同位置有不同模糊、方向或重影。因此不强制真实 S1/S2/S3 单调，也不用它们拟合物理 σ/长度曲线；强度响应曲线只用合成数据的已知参数。

## 2. 方法与参数如何确定

固定 RL：Gaussian σ=0.80、20 次；Wiener balance=0.0010。自适应方法先估边缘宽度，再按频谱线核零点相关分数判断运动；阈值 0.170，Gaussian 校准为 `σ=clip(1.7617×原估计-0.4521, 0.35, 4)`。TV 权重 0.0020，迭代上限 35，Gaussian 情况使用 tuning 查表并结合残差停止。

先在前两页的 12 个合成条件上，以每条件一个中央文字块的 PSNR 选择参数；再用两页真实拍摄的 CER 比较部署候选，写入 `method_selection.json`，之后才评测第三页。固定核消融只替换估核结果，无 TV 消融保留相同的估核与迭代查表，无停止消融计算全部迭代但仍保留最佳残差结果选择；三者分别检查估核、TV 和提前停止。分块版本使用 384 像素块、64 像素重叠。所有结果都展示，不能用第三页结果再改参数。

本批 Gaussian 查表的两个分箱最终都选中 35 次，因此它没有证明按强度改变迭代上限有收益；只有残差停止仍可能逐图改变实际次数。无停止消融在本批同样使用 35 次上限，保持这一控制条件一致。

DocRes 使用上游 Restormer 架构、对应权重和官方 Sobel 任务提示；本机采用 512 像素块、64 像素重叠、FP16 GPU 推理。分块会改变全局注意力上下文，因此明确标注为 DocRes 分块，不能声称与官方整页调用逐像素相同。权重取自声明为官方权重的社区镜像，已记录下载 revision 和 SHA-256；未与原 OneDrive 文件独立比对。

还执行了上游函数的单块数值核对：原官方 NumPy FP16 写回与本地 FP32 写回最大差 1 个 8-bit 灰度级；统一 FP32 写回后逐像素一致。该核对包括非八倍尺寸、补边、提示和通道处理，不等于分块与整页注意力上下文等价。验证文件在 `verification/docres_upstream_equivalence.json`。

## 3. 固定 TrOCR 识别结果

转录按清晰照片实际笔迹审阅，独立于未核对的抄写模板；例如实际写出的 `stroke`、`differences`、`become` 和单数 `photograph` 都保留。主 CER/WER 使用小写、去标点、合并多余空白；逐行计算编辑距离，再按真值字符/词数加权。原始大小写/标点指标也在 CSV 中保留。

TrOCR 权重与解码固定：`microsoft/trocr-base-handwritten`，FP32、greedy、beam=1、无采样、最多 96 个新 token，不做识别器微调。使用每张输入图上一次确定并冻结的八个文本行框；部分行框定位使用已知行数回退。此处测的是固定行裁剪条件下的恢复/OCR影响，不能据此宣称完整自动行切分系统的端到端精度。

![留出 OCR 结果](figures/03_heldout_ocr.png)

| 方法 | 真实 CER | 真实 WER | 合成 CER | 合成 PSNR | 合成 SSIM |
|---|---:|---:|---:|---:|---:|
| 不去模糊 | 40.07% | 58.01% | 10.18% | 29.55 dB | 0.9059 |
| 固定 RL | 37.11% | 55.41% | 8.99% | 30.89 dB | 0.9066 |
| Wiener | 35.92% | 53.25% | 9.03% | 31.09 dB | 0.8988 |
| 固定 RL-TV | 39.61% | 56.93% | 9.20% | 30.87 dB | 0.9077 |
| 自适应 / 固定核 | 38.63% | 56.06% | 9.36% | 30.94 dB | 0.9076 |
| 自适应 / 无 TV | 31.36% | 47.19% | 3.37% | 33.23 dB | 0.9244 |
| 自适应 / 无停止 | 32.92% | 49.57% | 3.20% | 33.26 dB | 0.9266 |
| 自适应 RL-TV | 32.92% | 49.57% | 3.20% | 33.26 dB | 0.9266 |
| 分块自适应 | 32.18% | 48.27% | 3.49% | 33.15 dB | 0.9259 |
| DocRes 分块 | 21.72% | 35.50% | 3.28% | 32.46 dB | 0.9276 |
| 已知核 RL（合成控制） | — | — | 4.39% | 32.47 dB | 0.9245 |

真实与合成各只有一个独立留出页面，六个退化变体不是六位独立作者/六个独立页面，因此不绘制误导的独立样本置信区间。表中 PSNR/SSIM 仅为合成对齐数据。

**结果解释。** DocRes 在真实照片上最有效，但仍有 21.72% CER，重度信息损失没有被完全恢复。全局无 TV 在测试页为 31.36%，低于全局 RL-TV 的 32.92%；这说明本批用 PSNR 选出的 TV 设置并没有稳定提高真实 OCR。分块方法由调参页预先选定，测试页上不能再事后改选无 TV 来冒充提前选择的结果。

无提前停止与完整全局自适应在本批结果相同，不能声称停止策略已带来精度收益。合成上自适应 RL-TV 的 PSNR 高于 DocRes，CER 也仅小幅不同；数据量小，不能由此宣布显著优于学习模型。真实与合成的差异说明已知、空间不变核上的收益并不等于复杂真实抖动上的收益。

![真实逐图 CER](figures/05_real_per_capture.png)

## 4. 图像质量与 PSF 估计

![合成图像指标](figures/04_synthetic_image_metrics.png)

所有图像指标都对保存后再读取的 8-bit 灰度 PNG 计算，data_range=1。合成是对拍摄清晰参考额外施加的空间不变核与 σ=0.001 高斯噪声；参考本身的纹理、光照和残余相机模糊仍存在。已知核 RL 只用于区分求解器与估核误差，并非可部署的未知核方法或理论上界。运动曲线的角度也随 0°/40°/80° 改变，不能把长度曲线解读为完全隔离方向因素。

训练页与测试页使用相同的六组核条件，切分隔离的是页面内容；没有证明对未见方向/长度/强度的外推能力。CSV 中的耗时采用本机 CPU 传统方法和 GPU 学习模型，且包含首次初始化影响，不能当作相同硬件上的严格算法速度排名。

![PSF 估计](figures/07_psf_estimation.png)

留出 6 个合成样本的类型判断正确 6/6；3 个 Gaussian 条件的 σ MAE 为 0.047 像素，3 个运动条件的长度 MAE 为 0.00 像素、角度 MAE 为 0.00°。这是本批离散候选上的小样本结果，不代表真实相机 PSF 的恢复准确率。

真实图像还尝试了 SIFT + RANSAC 单应配准；16/18 个输入通过预设匹配数、覆盖、重投影误差检查。每张输入的同一变换用于全部方法，仅在指标计算时重采样。通过几何检查仍不保证像素精确、局部无变化或光照一致，所以真实 PSNR/SSIM 只在原始 CSV 作为探索性附项，主结论以 CER/WER 和严格配对合成指标为准。

## 5. 视觉与错误案例

![方法局部对照](figures/06_visual_comparison.png)

**中等退化改善示例：writer1-p03-phone1-defocus-s2，第 1 行。**

- 真值：`This page is reserved for the final test of the system.`
- 不去模糊：`" The pope is concerned for the final sort of the opinion to`
- DocRes 分块：`" This page is revered for the final test of the system . It`

**DocRes 改善示例（重度限制）：writer1-p03-phone1-defocus-s3，第 5 行。**

- 真值：`Read the words minimum, running, clear, and close`
- 不去模糊：`" It would be made into a number of success of clubs and their offices in the`
- DocRes 分块：`" Rhode then would announce , running clear , and close ...`

**分块方法损伤示例：writer1-p03-phone1-motion-s3，第 2 行。**

- 真值：`Its photograph will not be used to choose parameters.`
- 不去模糊：`Willi photograph will not be used to close pressure`
- 分块自适应：`Willi photograph will be traced to a process of`

图中按同一输入的同一局部展示，亮度显示范围在该组内固定；显示拉伸不进入算法或指标。示例用于解释具体收益/损伤，不能代替完整结果表。PSF 失配、空间变化抖动、TV 擦除细笔画、RL 振铃及学习模型的纹理改变都可能使图片更锐利但识别更差。

## 6. 完成内容与后续边界

已交付固定 RL/Wiener/RL-TV、Gaussian 与频谱运动核估计、类型判断、tuning 迭代查表与残差停止、TV 消融、重叠分块、实际 DocRes 与固定 TrOCR、真实/合成对照、缓存与来源记录、图表与报告，以及独立公共接口。框架可直接调用 `DeblurModule.run(image)` 或 `DocResModel.run(image)`。

尚不能替代的后续验证包括 Proposal 的多作者、多设备、更多页面、HCCD/IAM 外部验证，以及与去阴影/几何模块串联后的顺序实验。真实手写样本没有已知 PSF，不能把人工失焦/抖动标签当作物理核真值。本模块和这批试验完成，不等于整个三模块课程项目已完成。

本次也检查了 HCCD 公共文件接口，三个请求返回 HTTP 403，未取得可用于核对的外部配对/转录，因此不编造 HCCD 指标。IAM 未下载，不能把 TrOCR 预训练来源写成本项目实际运行过的外部验证集。

## 7. 复现与来源

运行顺序见 `deblurring/STUDY.md`。本报告旁的 `all_metrics.csv`、`summary.csv`、`summary.json` 和 `findings.json` 可用于复核；完整中间图、逐行预测、参数搜索、配准与原始来源在父目录。PNG 与 SVG 图均可单独导出。

- DocRes 官方实现：https://github.com/ZZZHANG-jx/DocRes
- DocRes 权重镜像：https://huggingface.co/DaVinciCode/doctra-docres-main
- 固定 TrOCR：https://huggingface.co/microsoft/trocr-base-handwritten
- scikit-image 方法接口：https://scikit-image.org/docs/stable/api/skimage.restoration.html

