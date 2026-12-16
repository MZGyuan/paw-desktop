# PAW 0.1.0

PAW 是一个 Windows 本地优先的个人工作台 monorepo。它将桌面控制台、证据驱动研究、个人记录适配，以及默认禁用的个人知识源码放在同一份可审计代码库中。

## 包含的模块

| 路径 | 模块 | 发布状态 |
| --- | --- | --- |
| `apps/desktop` | PAW Desktop Hub | 可用；本地 `127.0.0.1:7870`。 |
| `modules/research` | AI Research Studio | 可用；本地 `127.0.0.1:7861`。 |
| `modules/personal-notes` | Personal Notes Studio | 可用；本地 `127.0.0.1:7863`，需要用户自行配置 Memos。 |
| `modules/personal-knowledge` | Personal Knowledge Studio | 源码已包含，实验性且 **PAW 默认禁用**；其独立端口是 `127.0.0.1:7864`。 |

Blog、Podcast 和日常任务不在此版本中作为已实现的源码模块发布。Desktop 可能显示这些可选本地集成入口，但不会将其宣传为 PAW 0.1.0 的完整内置实现。

## 安全与数据边界

- 服务仅支持 localhost 绑定；不提交 `.env`、token、SQLite 数据、日志、备份、运行缓存或虚拟环境。
- Personal Notes 是授权与撤销的唯一权威。Desktop 不持久化 owner token 或 capability grant。
- Research 仅通过显式 grant 导入单一 Personal Notes 资产；已撤销 grant 阻止未来读取。
- Personal Knowledge Studio 的 `knowledge.enabled=0` 和 `knowledge.managed=0` 是发布保护：PAW 不启动它，也不会在启动前探测它的端口。
- PKS 的独立撤销测试验证撤销后导入内容会被隔离，并从检索、引用、回顾和派生内容路径移除；这不构成启用 PAW Knowledge 的授权。

## 安装与运行

要求：Windows、Python 3.11–3.14、PowerShell。首次安装：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
```

该命令为每个模块建立独立虚拟环境，并仅在缺失时从各自 `.env.example` 创建本地 `.env`。填写 Personal Notes 的本地 Memos 配置后，可启动 Desktop：

```powershell
.\scripts\run-desktop.ps1
```

访问 `http://127.0.0.1:7870`。Desktop 会按需启动同仓库中的 Research 和 Personal Notes；它不会管理或启动 Knowledge。

## 验证与发布前检查

运行四个模块的测试：

```powershell
.\scripts\test-all.ps1
```

完整预检还会运行 PKS 与 Personal Notes 的隔离真实进程撤销 E2E：

```powershell
.\scripts\release-preflight.ps1
```

成功标识为 `PAW_0_1_0_PREFLIGHT_PASS`。预检通过不会改变 Knowledge 的默认禁用状态。

## 目录布局

```text
apps/desktop/                 PAW Desktop Hub
modules/research/             AI Research Studio
modules/personal-notes/       Personal Notes Studio
modules/personal-knowledge/   Experimental, disabled-by-default Knowledge source
scripts/                      Monorepo setup, test, desktop run, release preflight
```

每个模块保留独立 `pyproject.toml`、测试、文档和运行脚本，避免原有 `app` / `sdk` Python 包名相互冲突。
