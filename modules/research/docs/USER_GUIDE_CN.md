# 用户指南
启动后，在“研究”页面输入主题即可创建确定性研究任务。默认不会联网、不会调用 AI；生成的报告会明确标注为 deterministic digest。

如需启用公开学术元数据收集，请在项目根目录 `.env` 设置：

```ini
ENABLE_NETWORK_COLLECTION=true
SOURCE_ADAPTERS=openalex,crossref,arxiv
```

然后重启服务。该模式只收集受限数量的公开元数据/摘要级记录并本地归档；它不自动绕过登录、付费墙、robots、CAPTCHA 或访问控制，也不把搜索摘要当作已验证事实。
