# 去阴影模块（待实现）

负责人：Wuxi Chen。该目录独立维护背景归一化、笔画保护、自适应窗口及 ML 对照。

公共接口见 `../framework/README.md`；未来暴露 `ShadowModule.run(image) -> RestorationResult`，模块内部自带配置、命令行、测试和实验。不依赖去模糊或几何模块。本目录目前只有协作约定，尚无算法实现。
