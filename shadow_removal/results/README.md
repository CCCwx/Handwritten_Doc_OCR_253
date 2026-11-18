# 去阴影报告材料

完整分析与图注见 [模块报告](../README.md)。`figures/` 中的 10 张 PNG 可直接随报告引用，`data/` 保存生成它们所用的历史指标、冻结配置和输入元数据。原始照片与完整处理结果仍在本地 `data/`、`outputs/`，没有复制到此处。

相机和手机是分别标定的两个实验，不将两个完整改进版配置混算。输入照片数、合成变体数和 OCR 字符分母均不能替代独立页面数。

从仓库根目录运行：

```powershell
.\.venv\Scripts\python.exe -m shadow_removal.build_readme_report --charts-only
```

该命令只使用这里的 JSON 重建图 1–6，不调用修复模型或 OCR。重建图 7–10 需要本地两个历史实验目录中的处理图，此时省略 `--charts-only`。`--refresh-snapshots` 重新读取脚本中指定的历史目录并刷新快照；默认保留已有快照。

`data/source-manifest.json` 记录原始指标、输入清单和冻结配置的 SHA-256。`data/report-statistics.json` 记录汇总计数和示例选择。测试照片的示例按固定窗口相对原图的字符错误最大改善、最大退化选择；相机仅展示最大改善，手机同时展示改善和退化。这些是事后解释性图，不用于调参。
