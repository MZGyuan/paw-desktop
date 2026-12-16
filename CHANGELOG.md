# Changelog

## 0.1.0 — 2026-12-16

- 发布 PAW 完整 monorepo：Desktop Hub、AI Research Studio、Personal Notes Studio 和 Personal Knowledge Studio 源码。
- Desktop 改为定位此仓库内的 Research 与 Personal Notes 模块，而非依赖旧的绝对项目路径。
- 新增统一的 Windows 安装、全量测试、Desktop 启动与发布前检查脚本。
- Personal Knowledge Studio 保持源码可审计，但在 PAW 中继续以 `enabled=0`、`managed=0` 默认禁用。
- 未将 Blog、Podcast 或日常任务作为 0.1.0 的完整内置模块发布。