# 公共框架与接口 v1

只负责公共契约和模块串联，算法分别放在各自目录。框架不导入某个具体算法，模块也不依赖彼此。

- 输入/输出：NumPy 浮点数组，内部统一 float32、[0, 1]，灰度 `H×W` 或 **RGB** `H×W×3`。不接受隐式 BGR、RGBA 或 uint8。
- 文件读写：`framework.io.read_image/write_image`，读取时处理 EXIF 朝向并将透明区域合成到白底。
- 算法入口：`module.run(image) -> RestorationResult`，包括 image、module、method、elapsed_ms、diagnostics。
- 去模糊保持空间尺寸；几何模块可改变尺寸，届时必须通过 diagnostics 返回参考坐标映射和有效区域。
- 算法不得原地修改输入。失败抛出异常，不静默当作成功，也不自动替换成另一方法。
- `Pipeline([module1, module2, ...]).run(image)` 按传入顺序执行，返回最终图像及逐步结果。空列表作为恒等流程。
- 公共 `framework.ocr` 已提供固定 TrOCR 与文本评分，`framework.metrics` 提供严格对齐像素指标，`framework.segmentation` 提供待检查的投影行框；路由和统一多模块评测仍待开发。

```python
from framework import Pipeline
from deblurring import DeblurConfig, DeblurModule

pipeline = Pipeline([DeblurModule(DeblurConfig(method="rl", sigma=1.2))])
output, steps = pipeline.run(image)
```
