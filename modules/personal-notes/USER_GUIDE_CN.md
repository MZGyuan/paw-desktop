# 使用指南（中文）

1. 启动已核验的本地 Memos，然后在 Memos 中自由写作；无需预先选择分类。可使用中文、英文、Markdown、代码块、公式、标签与附件。
2. 创建 Personal Notes Studio 的 `.env`，填写 Memos 本机 URL 和个人 Bearer Token。
3. 打开 `http://127.0.0.1:7863/api/docs`，调用“archive sync”创建便携档案。
4. 调用 weekly review 生成确定性周报；它会引用源笔记 ID，不会修改原笔记或创建任务。
5. 档案位于 `data/archive/`，报告位于 `data/reviews/`，备份位于 `data/backups/`。

建议：每天归档、显著变更后或每天备份、每周回顾、每月执行完整性/依赖兼容性检查。V0.1.0 不会注册 Windows 任务；可由用户显式调用或经既有 PAW 调度器编排，并应确保同一任务不重叠。