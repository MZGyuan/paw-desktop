# Decisions
- 使用 Python 3.13.17：已实际验证，SQLite 3.50.4 支持 FTS5。
- 不复制 LangChain Academy 示例：其 Tavily/OpenAI/LLM-first 实现不满足默认无付费、可审计和副作用安全要求。
- 先实现标准库持久化核心：当前环境的 pip 安装被终端中断，不能将未安装依赖作为已验证前提。
