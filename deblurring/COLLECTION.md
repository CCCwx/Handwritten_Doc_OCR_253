# 你需要亲手完成什么

人工必需的工作只有真实书写/拍摄，以及核对照片中的实际文字。算法、软件环境、数据整理、合成模糊、PSF/迭代/TV 调参、模型调用、指标和图表由代码与助手继续完成。公开数据能推进实验，但不能充当团队实际采集的数据。

本批状态：3 页/21 张照片已收到并完成试验，清晰参考实际为 `clear.jpg`。用户确认第 2 页也用墨水笔，元数据已纠正；以下“第 2 页铅笔”是新建模板的建议分配，不是本批已观察到的事实。实际转录在 `annotations/pilot.json` 经图像审阅，结果见 `RESULTS.md`。

本批清单指向各页的 `transcript.reviewed.txt`，标记为助手根据清晰图审阅；原始 `transcript.txt` 和抄写文本均保留。最终采集校验为 21/21、READY，导出的清单在 `outputs/deblur-study/capture_manifests/`。这个完整性检查不把真实拍摄变成像素对齐或已知核数据。

## 先做一个试采批次

先用一部手机、一个作者、3 张纸，不需要一次完成 Proposal 中约 30 页/300–400 张的全项目采集。模板预设：前两页 tuning，第三页 test；第 2 页用铅笔，其他页用墨水笔。这只是流程试采，样本量和作者/设备覆盖不足以完成正式实验。

已为你在 `data/deblur_capture_pilot/` 生成文件夹、抄写文本、转录模板和拍摄记录。采集数据现随私有仓库归档，照片使用 Git LFS；下载方法见 [DATA_ACCESS.md](../DATA_ACCESS.md)。

1. 打开各页的 `copy_text.txt`，逐页手写其内容。每页 8 行，尽量保留换行，行间留出明显空隙。
2. 拍摄该页 1 张清晰参考图，保存在本页目录的 `clean.jpg`。
3. 拍摄该页 3 张不同程度失焦图：`defocus_s1.jpg`、`defocus_s2.jpg`、`defocus_s3.jpg`。
4. 拍摄该页 3 张不同程度轻微抖动图：`motion_s1.jpg`、`motion_s2.jpg`、`motion_s3.jpg`。
5. 核对 `transcript.txt` 与你实际写下来的文字，包括抄错、漏词、大小写和标点。有抄写错误时修改转录，不能继续把原始抄写文本当作真值。
6. 完成核对后，在 `collection.json` 中将对应页的 `transcript_verified` 改为 `true`。助手不能替你猜测未看到的笔迹内容。

合计 **3 页 ×（1 张清晰 + 3 张失焦 + 3 张抖动）= 21 张原始照片**。试采仅用一部手机，正式采集再补第二部手机和更多作者/页面。已经有符合条件的笔记也能用，届时替换对应转录并保留页面标识；无需为了模板重抄已有合格数据。

## 拍摄怎么做

共同条件：纸张平铺、相机尽量正对、光线均匀、避开明显阴影和卷曲，保持相近距离，让文字占据足够画面。先单独研究模糊；阴影、透视和混合退化属于后续实验条件。

- 清晰参考：固定手机、准确对焦、检查最细笔画清楚；也可用平板扫描，但要修改清单中的真实文件名。
- 失焦图：优先使用相机可用的手动对焦控制，逐档偏离清晰位置。无法控制时尝试在附近不同距离处锁定焦点，再回到同一拍摄位置；拍完放大检查实际效果。
- 抖动图：曝光时轻微横向/斜向移动手机，尽量保持纸张位置和取景一致。有可用的快门控制时可用较慢快门配合轻微移动。
- `s1/s2/s3` 是人工标注的轻/中/重相对等级，不代表已知 Gaussian σ、运动长度或统一物理强度。手机防抖/计算摄影可能抑制模糊，最终要按拍出的实际图像检查。
- 不用电脑生成的模糊冒充实拍。不要通过数字放大来制造所谓重度失焦。极重到整页完全不可读的图可另存作失败案例，不把它当作唯一重度样本。
- 保留相机原图；不要发成压缩聊天图、套扫描滤镜、自动锐化或裁掉部分文字。可把原始文件复制到对应目录并在清单中改路径，不必强行改变扩展名。

当前读取入口支持 Pillow 可解码的图像。若手机输出 HEIC，而本机未装相应解码支持，优先导出真实 JPEG/PNG 或后续由助手配置解码；仅把 `.heic` 改名为 `.jpg` 不会转换图像。

不需要你手动配准清晰图与模糊图。两次实拍通常不会像素级对齐，原始记录必须保留 `aligned:false`。助手后续处理配准并检查结果，未可靠配准前不能计算可信的配对 PSNR/SSIM。单图去模糊和基于转录的 OCR 分析可以分别推进。

## 文件结构

```text
data/deblur_capture_pilot/
  collection.json
  START_HERE.txt
  writer1-p01/
    copy_text.txt
    transcript.txt
    clean.jpg
    defocus_s1.jpg ... defocus_s3.jpg
    motion_s1.jpg  ... motion_s3.jpg
  writer1-p02/   （铅笔，tuning）
  writer1-p03/   （墨水笔，test）
```

模板只创建文本和记录，不会创建或伪造任何实拍照片。还没拍摄时校验报缺图和未核对转录属于正常情况。

## 我会替你完成的数据检查与整理

工具会检查缺少照片、无法解码的图、文件复用/完全重复、未核对转录、缺少元数据和非法 split；保存照片尺寸与 SHA-256。不会自动证明模糊强度正确，也不会自动确认转录准确或配准成功。

```powershell
# 现在可直接用已有模板；只有另建采集批次时才运行 init
.\.venv\Scripts\python.exe -m deblurring.collection init --root data/another_capture --writer writer2 --phone phone2

# 检查还缺什么，报告可供助手继续处理
.\.venv\Scripts\python.exe -m deblurring.collection audit --root data/deblur_capture_pilot --report outputs/capture-audit.json

# 所有必需项完成后导出，保留原照片
.\.venv\Scripts\python.exe -m deblurring.collection export --root data/deblur_capture_pilot --output outputs/capture-manifests
```

导出两个独立清单：

- `clean.jsonl`：清晰手写图、转录、作者/设备/笔种和页面级 split，能直接交给已有合成工具生成可控模糊。
- `real_unaligned.jsonl`：真实模糊图和人工等级，明确未配准，不能直接进入当前要求 `aligned:true` 的图像指标 benchmark。

生成合成数据时会保留作者、设备、笔种及已核对转录的路径。真实清晰参考的固有清晰度不等于理想无模糊真值；对合成数据估计的 sigma 是额外施加模糊的参数，需要结合参考图本身质量解释。

工具已配有独立测试，测试用的随机图只存在临时目录，不能用作真实采集结果。

## 可以全部由助手推进的部分

- 清晰图合成不同 σ/长度/方向的已知模糊核；真实手写清晰图也可以用于合成实验。
- 运行固定 RL、Wiener、RL-TV 和自适应方法，做估核误差、迭代/TV 消融及强度曲线。
- 配置兼容环境、对接 DocRes、运行模型和保存结果；真实模型复现尚未完成。
- 接入固定 OCR、辅助行框/转录检查、计算 CER/WER；有歧义的真值需要人工最终确认。
- 整理数据清单、生成图表与报告。无需你手动运行数十组参数或逐项计算指标。

## 公开数据核查

已确认 [HCCD 官方数据页](https://data.mendeley.com/datasets/r4t8258k5c/4) 对应 DOI `10.17632/r4t8258k5c.4`，页面标注 CC BY 4.0；当前网页读取没有给出文件列表，尚未下载或确认像素对齐参考/逐行转录是否齐全。

[IAM 官方页面](https://fki.tic.heia-fr.ch/databases/iam-handwriting-database) 本次直接访问超时，尚未完成当前下载入口和访问条件核验。若后续确实需要账号注册或条款确认，会明确指出需要用户处理的具体步骤，而不要求用户承担模型配置或评测工作。
