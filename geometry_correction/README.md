# 几何校正模块（待实现）

负责人：Charles Zhang。该目录独立维护四边形检测、透视校正、置信度回退及 ML 对照。

公共接口见 `../framework/README.md`；未来暴露 `GeometryModule.run(image) -> RestorationResult`，返回空间变换和有效区域供参考图及行框同步变换。本目录目前只有协作约定，尚无算法实现。
