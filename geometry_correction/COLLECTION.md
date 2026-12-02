# Geometry 三页试采清单

本批抄写内容、保存文件夹及15张待拍清单已准备于 `data/geometry_capture_pilot/`，从 [START_HERE.txt](../data/geometry_capture_pilot/START_HERE.txt) 开始。
每页 `copy_text.txt` 是8行抄写源；`transcript.draft.txt` 是待审核草稿，不是已核实真值。`manifest.json` 尚无照片、角点、行框和已核实转录。

先采15张：三页新英文手写，每页五张。优先 A4 竖向白纸；若使用 US Letter，三页保持同尺寸并记录实际纸张宽高。
每句写成纸上一行，共8行；屏幕自动折行不算新的一行。两侧至少留2 cm，第一行距上沿约4 cm，行基线间隔约2–2.5 cm。
这只是实现试采，不替代 Proposal 的大规模采集。

| 页码 | 页面 split | 建议笔具 | 五个文件 |
|---|---|---|---|
| charles-g01 | tuning | 墨水笔 | clear.jpg、front.jpg、tilt_medium.jpg、tilt_strong.jpg、difficult.jpg |
| charles-g02 | tuning | 同一支黑色墨水笔，不同内容 | 同上 |
| charles-g03 | test | 同一支黑色墨水笔，不同内容 | 同上 |

本轮三页统一笔具，先隔离几何影响；铅笔另留扩展。只抄英文正文，不写标题、行号或页码，也不在正面画边框。
已准备的三篇原创文字分别为阅读室、花园和小组展示，每页8句，含少量常用数字。

`clear` 为均匀光照正面参考，四角完整；`front` 是另一次正面拍摄控制。
`tilt_medium/strong` 改变左右或上下倾斜，先保持对焦清楚、光照均匀、页面平整。
不要用同一张照片软件变形冒充实拍；不要人为增加模糊和深阴影混淆首轮几何效果。
中强倾斜四角均需完整入镜，纸张外留一圈背景。
中等/强倾斜分别可目测偏离正上方约25–35° / 45–60°。这是拍摄提示，不是物理标定角度；正上方才是0°，不是与桌面的夹角。
g01 从右侧斜拍；g02 从纸张下方斜拍；g03 从左侧斜拍。同一页的 medium/strong 方向相同。
`difficult` 固定为：g01 浅色低对比背景，四角完整；g02 左上角稍微出框但文字完整；g03 右边轻翘形成轻微卷曲，四角完整。这些是困难诊断，不保证能恢复。
若 tilt 是目测，记录 mild/moderate/strong，不把它写成实测角度。

现有 `transcript.draft.txt` 在照片完成后按实际笔迹逐行核对，保留错拼，再形成核实转录。不要提前把模板标为已核实。
优先上传/保存相机原文件，避免聊天软件压缩。HEIC 等原件保留真实格式，不要只改后缀为 JPG；后续转码并更新清单。
原始重拍放各页 `retakes/`，不覆盖旧文件、不当作新的独立页面。
记录 writer、phone、pen/pencil、纸张宽高毫米、页面方向、capture_condition、是否卷曲/遮挡/失焦。
角点和行框一律在读取 EXIF 方向后的图像上标注，保存使用的图像尺寸。

## 目录

```text
data/geometry_capture_pilot/
  manifest.json
  charles-g01/clear.jpg
  charles-g01/front.jpg
  charles-g01/tilt_medium.jpg
  charles-g01/tilt_strong.jpg
  charles-g01/difficult.jpg
  charles-g01/copy_text.txt
  charles-g01/transcript.draft.txt
  charles-g01/capture_notes.txt
  charles-g02/...
  charles-g03/...
```

manifest 记录格式示意（坐标需换成人工审核的实际值，不直接复用示意）：

```json
{
  "records": [{
    "sample_id": "charles-g01-medium",
    "page_id": "charles-g01",
    "split": "tuning",
    "input": "charles-g01/tilt_medium.jpg",
    "kind": "real",
    "writer": "Charles",
    "paper_mm": [210, 297],
    "capture_condition": "moderate perspective"
  }]
}
```

四角可见时添加 `corners` 四个 `(x,y)` 点；不可见角点不要猜。
做 OCR 时添加审核后的 `lines`、对应 `line_polygons` 和 `transcript_verified=true`。
几何真值用于评测，不能传给自动检测器；基础版和改进版共享已知纸张比例。

首轮一页 test 只支持描述性结果。读过其结果后再修改参数，该页便不能再充当新盲测集。
正式实验应新增独立页面、作者和交叉设备采集，按页面冻结；同页所有变体的 split 不得改变。
