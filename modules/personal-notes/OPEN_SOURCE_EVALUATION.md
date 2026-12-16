# Open-Source Evaluation

选择：**Memos 26.11.3**，MIT License。官方文档将 26.11.3 标为稳定文档/API 版本，声明 API 基址 `/api`、Bearer Token、`pageSize/pageToken` 分页、AIP-160 `filter` 和 `updateMask` 更新保护。上游明确提示 API 可在任一发布中变化，因此本模块锁定版本并执行兼容性报告。

已核验：Memos 官方 GitHub 发布页显示 26.11.3 于 2026-11-28 发布；官方文档显示 API 与自托管特性。官方 Windows x64 资产 `memos_26.11.3_windows_amd64.zip` 已下载到项目私有 `engine/` 目录，并与官方 SHA-256 `e888cedcaa5460f02f9c5c829ca39a7fdac38459a487360f0c0293bdd64150b1` 一致。解压后的 `memos.exe` 已以 `--help` 成功执行，确认原生 Windows x86-64 可运行。未验证项仍包括首次账户设置后的真实 API/附件端到端操作。QOwnNotes 未启用，因为 Memos 已可运行。

后续真实验证：管理员账户和 PAT 已完成本地初始化；Memos 26.11.3 的真实笔记读写、归档和附件创建/关联已通过。附件 API 的资源读取返回元数据，且 `content` 字段为 input-only；在固定版本实际字节下载路由确认前，本模块不将该资源读取错误解释为文件下载。