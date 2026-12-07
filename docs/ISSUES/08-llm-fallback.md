# LLM provider fallback and an OpenAI-compatible provider

**Gap #15 + parity proposal · impact 2-3 · effort 1-2 · guardrail OK**

`llm.provider: "openai-compatible"` with `llm.base_url` (covers Ollama, Gemini's OpenAI endpoint, OpenAI) and
`llm.fallback: ["claude-cli", "none"]` tried in order when a call fails or hits a rate limit. Text-only calls, same
output validation and factuality checks as today.
