# Free LLM models: decision tables

Updated **2026-11-30T11:50:16Z** | source: **live** | table format v3 | **100** free models on **7** gateways

> Generated file. Do not edit by hand: it is rebuilt after every registry refresh. Grouped, colour-coded decision table: [models.csv](models.csv) (view on GitHub) and [models.xlsx](models.xlsx) (download, real colours + filters).

## 1. Which context size do I need?

| Class | Tokens | About | Use it for | Notes | Models |
|---|---|---|---|---|---|
| **ultra** | over 200K | ~150K+ words | whole books, huge codebases, dozens of documents at once | Few models (mostly Gemini). Slowest, and free token-per-minute limits bite first | 66 |
| **long** | 32K - 200K | ~25K-150K words | long reports, contracts, notices, big code files, many RAG chunks | Task `long_doc` picks from here. Send only what you need: quality drops near the limit | 14 |
| **medium** | 8K - 32K | ~6K-25K words | RAG answers with a few chunks, one document, code review | Good default for most apps | 4 |
| **short** | up to 8K | up to ~6K words | chat, classification, SQL/JSON generation, short Q&A | Fastest and cheapest on quota. Use task `fast` | 1 |
| **unknown** | not reported | ? | treat as short until tested | The gateway does not report context length and no safe default is known | 15 |

Rule of thumb: 1 token is about 4 characters, or 0.75 English words. Your app can leave this decision to the router: it estimates the prompt size and skips models whose context is too small (`auto_context`, on by default).

## 2. At a glance: free models per gateway and context class

| Gateway | ultra | long | medium | short | unknown | Total |
|---|---:|---:|---:|---:|---:|---:|
| cerebras | – | 2 | 1 | – | – | **3** |
| fastrouter | 4 | 6 | 1 | – | – | **11** |
| gemini | 30 | – | – | – | 2 | **32** |
| groq | – | 3 | – | 1 | – | **4** |
| mistral | 21 | 2 | 2 | – | – | **25** |
| nvidia | 1 | – | – | – | 13 | **14** |
| openrouter | 10 | 1 | – | – | – | **11** |

Free models by **intelligence** and context class (pick the row you need, then the context you need):

| Intelligence | ultra | long | medium | short | unknown | Total |
|---|---:|---:|---:|---:|---:|---:|
| ★★★★★ Top | 9 | 5 | – | – | 2 | **16** |
| ★★★★☆ Strong | 21 | 2 | 2 | – | 6 | **31** |
| ★★★☆☆ Good | 20 | 3 | – | – | 5 | **28** |
| ★★☆☆☆ Fair | 7 | 1 | – | 1 | 1 | **10** |
| ★☆☆☆☆ Basic | 9 | 3 | 2 | – | 1 | **15** |

## 3. Best picks per task

Static ranking (quality, speed, capabilities). Live quota and rate-limit state is applied by the router at call time.

| Task | Use when | #1 | #2 | #3 |
|---|---|---|---|---|
| **chat** | general questions and writing | `cerebras/gpt-oss-120b` (120B, 128K≈, Top) | `cerebras/qwen-3-32b` (32B, 32K≈, Strong) | `groq/openai/gpt-oss-120b` (120B, 128K, Top) |
| **fast** | quick, cheap, short calls | `cerebras/llama3.1-8b` (8B, 128K≈, Fair) | `groq/allam-2-7b` (7B, 4K, Fair) | `mistral/ministral-3b-2512` (3B, 128K, Basic) |
| **coding** | write / fix code | `gemini/gemini-2.5-pro` (unknown, 1M≈, Top) | `gemini/gemini-3-pro-image` (unknown, 1M≈, Top) | `gemini/gemini-3-pro-image-preview` (unknown, 1M≈, Top) |
| **reasoning** | multi-step logic, maths, planning | `cerebras/gpt-oss-120b` (120B, 128K≈, Top) | `groq/openai/gpt-oss-120b` (120B, 128K, Top) | `gemini/gemini-2.5-pro` (unknown, 1M≈, Top) |
| **extraction** | JSON, SQL, ontology / structured output | `cerebras/gpt-oss-120b` (120B, 128K≈, Top) | `cerebras/qwen-3-32b` (32B, 32K≈, Strong) | `groq/openai/gpt-oss-120b` (120B, 128K, Top) |
| **vision** | images and screenshots | `gemini/gemini-2.5-pro` (unknown, 1M≈, Top) | `gemini/gemini-3-pro-image` (unknown, 1M≈, Top) | `gemini/gemini-3-pro-image-preview` (unknown, 1M≈, Top) |
| **long_doc** | documents over ~50 pages (needs 64K+ context) | `cerebras/gpt-oss-120b` (120B, 128K≈, Top) | `groq/openai/gpt-oss-120b` (120B, 128K, Top) | `groq/qwen/qwen3.8-27b` (27B, 128K, Strong) |
| **agent** | function calling / tools | `cerebras/gpt-oss-120b` (120B, 128K≈, Top) | `groq/openai/gpt-oss-120b` (120B, 128K, Top) | `gemini/gemini-2.5-pro` (unknown, 1M≈, Top) |
| **planning** | turn a short topic into detailed, fact-checked steps | `cerebras/gpt-oss-120b` (120B, 128K≈, Top) | `groq/openai/gpt-oss-120b` (120B, 128K, Top) | `gemini/gemini-2.5-pro` (unknown, 1M≈, Top) |
| **animation** | long, detailed visual code (animations) | `gemini/gemini-2.5-pro` (unknown, 1M≈, Top) | `gemini/gemini-3-pro-image` (unknown, 1M≈, Top) | `gemini/gemini-3-pro-image-preview` (unknown, 1M≈, Top) |

## 4. All free models, grouped by context class

Legend: ✅ declared by the gateway | ✅~ inferred from the name (not declared) | – not supported / unknown | ≈ context length is a built-in estimate because the gateway does not report it. **Intelligence** is a 1-5 rating derived from model size (parameters), with family estimates for models that publish no size (Gemini, Mistral Large...) and a small bonus for reasoning models; the number in brackets is the 0-100 score. Tiers: Basic (~1-3B), Fair (~4-12B), Good (~13-30B), Strong (~32-100B), Top (100B+ / frontier). Size is only a rough proxy: newer small models can beat older big ones, and for mixture-of-experts models the size shown is the total, not what runs per token. Speed is a 0-100 heuristic. Neither is a benchmark.

### Ultra context (over 200K), 66 models

| Gateway | Model | Size | Context | Tools | JSON | Vision | Code | Reasoning | Intelligence | Speed | Free type | Best for |
|---|---|---:|---:|:-:|:-:|:-:|:-:|:-:|---|---:|---|---|
| openrouter | `nvidia/nemotron-3-ultra-550b-a55b:free` | 550B | 1.0M | ✅ | – | – | – | ✅ | ★★★★★ Top (100) | 5 | price 0 | reasoning, agent, long_doc |
| fastrouter | `nvidia/nemotron-3-super:free` | 120B | 256K | ✅ | ✅ | – | – | ✅ | ★★★★★ Top (99) | 19 | price 0 | reasoning, extraction, agent, long_doc |
| gemini | `gemini-2.5-pro` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | ✅~ | ★★★★★ Top (99) | 49 | free tier | reasoning, vision, extraction, agent, long_doc, coding |
| gemini | `gemini-3-pro-image` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★★ Top (94) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3-pro-image-preview` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★★ Top (94) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.1-pro-preview` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★★ Top (94) | 49 | free tier | vision, extraction, agent, long_doc, coding |
| gemini | `gemini-3.1-pro-preview-customtools` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★★ Top (94) | 49 | free tier | vision, extraction, agent, long_doc, coding |
| gemini | `gemini-pro-latest` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★★ Top (94) | 49 | free tier | vision, extraction, agent, long_doc, coding |
| nvidia | `moonshotai/kimi-k3.1-pro` | unknown | 1M | ✅ | ✅ | – | ✅ | – | ★★★★★ Top (88) | 34 | free tier | extraction, agent, long_doc, coding |
| gemini | `gemini-2.5-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | ✅~ | ★★★★☆ Strong (85) | 49 | free tier | reasoning, vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-2.5-flash-image` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | ✅~ | ★★★★☆ Strong (85) | 49 | free tier | reasoning, vision, extraction, agent, long_doc, fast, coding |
| mistral | `mistral-medium` | unknown | 256K | ✅ | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (84) | 44 | free tier | vision, extraction, agent, long_doc, coding |
| mistral | `mistral-medium-2604` | unknown | 256K | ✅ | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (84) | 44 | free tier | vision, extraction, agent, long_doc, coding |
| mistral | `mistral-medium-3` | unknown | 256K | ✅ | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (84) | 44 | free tier | vision, extraction, agent, long_doc, coding |
| mistral | `mistral-medium-3-5` | unknown | 256K | ✅ | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (84) | 44 | free tier | vision, extraction, agent, long_doc, coding |
| mistral | `mistral-medium-3.5` | unknown | 256K | ✅ | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (84) | 44 | free tier | vision, extraction, agent, long_doc, coding |
| mistral | `mistral-medium-latest` | unknown | 256K | ✅ | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (84) | 44 | free tier | vision, extraction, agent, long_doc, coding |
| gemini | `gemini-3-flash-preview` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.1-flash-image` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.1-flash-image-preview` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.5-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.6-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.7-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-3.8-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| gemini | `gemini-flash-latest` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | ✅~ | – | ★★★★☆ Strong (80) | 49 | free tier | vision, extraction, agent, long_doc, fast, coding |
| fastrouter | `nvidia/nemotron-3-nano-30b:free` | 30B | 1M | ✅ | ✅ | – | – | ✅ | ★★★★☆ Strong (79) | 35 | price 0 | reasoning, extraction, agent, long_doc, fast |
| openrouter | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | 30B | 250K | ✅ | – | ✅ | – | ✅ | ★★★★☆ Strong (79) | 25 | price 0 | reasoning, vision, agent, long_doc, fast |
| gemini | `gemini-omni-1.1-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★★☆ Strong (75) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-omni-1.2-flash` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★★☆ Strong (75) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-omni-flash-preview` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★★☆ Strong (75) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| openrouter | `google/gemma-4-31b-it:free` | 31B | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (75) | 24 | price 0 | vision, extraction, agent, long_doc |
| fastrouter | `google/gemma4-26b:free` | 26B | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (72) | 36 | price 0 | vision, extraction, agent, long_doc |
| mistral | `codestral-2508` | unknown | 250K | ✅ | ✅ | – | ✅ | – | ★★★☆☆ Good (72) | 44 | free tier | coding, extraction, agent, long_doc |
| mistral | `codestral-latest` | unknown | 250K | ✅ | ✅ | – | ✅ | – | ★★★☆☆ Good (72) | 44 | free tier | coding, extraction, agent, long_doc |
| openrouter | `google/gemma-4-26b-a4b-it:free` | 26B | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (72) | 26 | price 0 | vision, extraction, agent, long_doc |
| gemini | `gemini-4-argon` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (70) | 49 | free tier | vision, extraction, agent, long_doc |
| gemini | `gemini-4-carbon` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (70) | 49 | free tier | vision, extraction, agent, long_doc |
| gemini | `gemini-4-hydrogen` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (70) | 49 | free tier | vision, extraction, agent, long_doc |
| gemini | `gemini-4-neon` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (70) | 49 | free tier | vision, extraction, agent, long_doc |
| gemini | `gemini-decision-1` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (70) | 49 | free tier | vision, extraction, agent, long_doc |
| gemini | `gemini-2.5-flash-lite` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | ✅~ | ★★★☆☆ Good (65) | 49 | free tier | reasoning, vision, extraction, agent, long_doc, fast |
| mistral | `ministral-14b-2512` | 14B | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (63) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `ministral-14b-latest` | 14B | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (63) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `mistral-small-2603` | unknown | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (62) | 44 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `mistral-small-latest` | unknown | 256K | ✅ | ✅ | ✅ | – | – | ★★★☆☆ Good (62) | 44 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-3.1-flash-lite` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (60) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-3.1-flash-lite-image` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (60) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-3.1-flash-lite-preview` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (60) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-3.5-flash-lite` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (60) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| gemini | `gemini-flash-lite-latest` | unknown | 1M≈ | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (60) | 49 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `mistral-code-fim-latest` | unknown | 250K | ✅ | ✅ | – | ✅ | – | ★★☆☆☆ Fair (58) | 44 | free tier | coding, extraction, agent, long_doc |
| mistral | `mistral-code-latest` | unknown | 250K | ✅ | ✅ | – | ✅ | – | ★★☆☆☆ Fair (58) | 44 | free tier | coding, extraction, agent, long_doc |
| mistral | `mistral-vibe-cli-fast` | unknown | 256K | ✅ | ✅ | ✅ | – | – | ★★☆☆☆ Fair (58) | 44 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `mistral-vibe-cli-latest` | unknown | 256K | ✅ | ✅ | ✅ | – | – | ★★☆☆☆ Fair (58) | 44 | free tier | vision, extraction, agent, long_doc |
| mistral | `mistral-vibe-cli-with-tools` | unknown | 256K | ✅ | ✅ | ✅ | – | – | ★★☆☆☆ Fair (58) | 44 | free tier | vision, extraction, agent, long_doc |
| mistral | `ministral-8b-2512` | 8B | 256K | ✅ | ✅ | ✅ | – | – | ★★☆☆☆ Fair (55) | 55 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `ministral-8b-latest` | 8B | 256K | ✅ | ✅ | ✅ | – | – | ★★☆☆☆ Fair (55) | 55 | free tier | vision, extraction, agent, long_doc, fast |
| mistral | `magistral-medium-latest` | unknown | 256K | ✅ | ✅ | ✅ | – | ✅ | ★☆☆☆☆ Basic (40) | 44 | free tier | reasoning, vision, extraction, agent, long_doc |
| mistral | `magistral-small-latest` | unknown | 256K | ✅ | ✅ | ✅ | – | ✅ | ★☆☆☆☆ Basic (40) | 44 | free tier | reasoning, vision, extraction, agent, long_doc, fast |
| openrouter | `nvidia/nemotron-3.5-lightning:free` | unknown | 1.0M | ✅ | – | – | – | ✅ | ★☆☆☆☆ Basic (40) | 29 | price 0 | reasoning, agent, long_doc |
| openrouter | `nvidia/nemotron-3.5-super-vl:free` | unknown | 1.0M | ✅ | ✅ | ✅ | – | ✅ | ★☆☆☆☆ Basic (40) | 29 | price 0 | reasoning, vision, extraction, agent, long_doc |
| fastrouter | `fastrouter/auto` | unknown | 1.0M | – | – | ✅ | – | – | ★☆☆☆☆ Basic (35) | 39 | price 0 | vision, long_doc |
| openrouter | `baidu/ernie-5.5-flash-preview:free` | unknown | 1M | ✅ | ✅ | – | – | – | ★☆☆☆☆ Basic (35) | 29 | price 0 | extraction, agent, long_doc, fast |
| openrouter | `particle-ai/particle-1:free` | unknown | 1M | ✅ | ✅ | ✅ | – | – | ★☆☆☆☆ Basic (35) | 29 | price 0 | vision, extraction, agent, long_doc |
| openrouter | `recursive/flint-v1.0:free` | unknown | 256K | ✅ | ✅ | – | – | – | ★☆☆☆☆ Basic (35) | 29 | price 0 | extraction, agent, long_doc |
| openrouter | `liquid/lfm-3-1.7b:free` | 1.7B | 256K | ✅ | ✅ | – | – | – | ★☆☆☆☆ Basic (33) | 58 | price 0 | long_doc, fast |

### Long context (32K - 200K), 14 models

| Gateway | Model | Size | Context | Tools | JSON | Vision | Code | Reasoning | Intelligence | Speed | Free type | Best for |
|---|---|---:|---:|:-:|:-:|:-:|:-:|:-:|---|---:|---|---|
| cerebras | `gpt-oss-120b` | 120B | 128K≈ | ✅~ | ✅~ | – | – | ✅~ | ★★★★★ Top (99) | 59 | free tier | reasoning, extraction, agent, long_doc |
| fastrouter | `openai/gpt-oss-120b:free` | 120B | 128K | ✅ | ✅ | – | – | ✅ | ★★★★★ Top (99) | 19 | price 0 | reasoning, extraction, agent, long_doc |
| groq | `openai/gpt-oss-120b` | 120B | 128K | ✅~ | ✅~ | – | – | ✅~ | ★★★★★ Top (99) | 54 | free tier | reasoning, extraction, agent, long_doc |
| fastrouter | `google/gemini-3-pro-image-preview` | unknown | 64K | – | ✅ | ✅ | ✅ | – | ★★★★★ Top (94) | 39 | price 0 | vision, extraction, long_doc, fast, coding |
| fastrouter | `sarvam/sarvam-105b:free` | 105B | 125K | ✅ | – | – | – | – | ★★★★★ Top (92) | 20 | price 0 | agent, long_doc |
| fastrouter | `google/gemini-3.1-flash-image-preview` | unknown | 64K | – | ✅ | ✅ | ✅ | – | ★★★★☆ Strong (80) | 39 | price 0 | vision, extraction, long_doc, fast, coding |
| groq | `qwen/qwen3.8-27b` | 27B | 128K | ✅~ | ✅~ | – | – | ✅~ | ★★★★☆ Strong (78) | 71 | free tier | reasoning, extraction, agent, long_doc |
| fastrouter | `openai/gpt-oss-20b:free` | 20B | 128K | ✅ | ✅ | – | – | ✅ | ★★★☆☆ Good (73) | 39 | price 0 | reasoning, extraction, agent, long_doc |
| groq | `openai/gpt-oss-20b` | 20B | 128K | ✅~ | ✅~ | – | – | ✅~ | ★★★☆☆ Good (73) | 74 | free tier | reasoning, extraction, agent, long_doc |
| fastrouter | `google/gemma-4-26b-a4b-it` | 26B | 128K | ✅ | – | ✅ | – | – | ★★★☆☆ Good (72) | 36 | price 0 | vision, agent, long_doc |
| cerebras | `llama3.1-8b` | 8B | 128K≈ | ✅~ | ✅~ | – | – | – | ★★☆☆☆ Fair (55) | 90 | free tier | extraction, agent, long_doc, fast |
| mistral | `ministral-3b-2512` | 3B | 128K | ✅ | ✅ | ✅ | – | – | ★☆☆☆☆ Basic (41) | 66 | free tier | vision, long_doc, fast |
| mistral | `ministral-3b-latest` | 3B | 128K | ✅ | ✅ | ✅ | – | – | ★☆☆☆☆ Basic (41) | 66 | free tier | vision, long_doc, fast |
| openrouter | `openrouter/free` | unknown | 200K | ✅ | ✅ | ✅ | – | – | ★☆☆☆☆ Basic (35) | 29 | price 0 | vision, extraction, agent, long_doc |

### Medium context (8K - 32K), 4 models

| Gateway | Model | Size | Context | Tools | JSON | Vision | Code | Reasoning | Intelligence | Speed | Free type | Best for |
|---|---|---:|---:|:-:|:-:|:-:|:-:|:-:|---|---:|---|---|
| fastrouter | `google/gemini-2.5-flash-image` | unknown | 32K | – | ✅ | ✅ | ✅ | ✅ | ★★★★☆ Strong (85) | 39 | price 0 | reasoning, vision, extraction, fast, coding |
| cerebras | `qwen-3-32b` | 32B | 32K≈ | ✅~ | ✅~ | – | – | ✅~ | ★★★★☆ Strong (80) | 74 | free tier | reasoning, extraction, agent |
| mistral | `voxtral-small-2507` | unknown | 32K | ✅ | ✅ | – | – | – | ★☆☆☆☆ Basic (35) | 44 | free tier | extraction, agent, fast |
| mistral | `voxtral-small-latest` | unknown | 32K | ✅ | ✅ | – | – | – | ★☆☆☆☆ Basic (35) | 44 | free tier | extraction, agent, fast |

### Short context (up to 8K), 1 models

| Gateway | Model | Size | Context | Tools | JSON | Vision | Code | Reasoning | Intelligence | Speed | Free type | Best for |
|---|---|---:|---:|:-:|:-:|:-:|:-:|:-:|---|---:|---|---|
| groq | `allam-2-7b` | 7B | 4K | ✅~ | ✅~ | – | – | – | ★★☆☆☆ Fair (53) | 87 | free tier | extraction, agent, fast |

### Unknown context (not reported), 15 models

| Gateway | Model | Size | Context | Tools | JSON | Vision | Code | Reasoning | Intelligence | Speed | Free type | Best for |
|---|---|---:|---:|:-:|:-:|:-:|:-:|:-:|---|---:|---|---|
| nvidia | `nvidia/nemotron-3-ultra-550b-a55b` | 550B | ? | ✅~ | ✅~ | – | – | ✅~ | ★★★★★ Top (100) | 5 | free tier | reasoning, extraction, agent |
| nvidia | `nvidia/nemotron-3.5-super-vl-120b-a12b` | 120B | ? | ✅~ | ✅~ | ✅~ | – | ✅~ | ★★★★★ Top (99) | 14 | free tier | reasoning, vision, extraction, agent |
| nvidia | `minimaxai/minimax-m3.1-flash` | unknown | ? | ✅~ | ✅~ | – | ✅~ | – | ★★★★☆ Strong (84) | 34 | free tier | extraction, agent, fast, coding |
| nvidia | `mistralai/mistral-large-4-1t-a52b` | unknown | ? | ✅~ | ✅~ | – | ✅~ | – | ★★★★☆ Strong (84) | 34 | free tier | extraction, agent, coding |
| nvidia | `z-ai/glm-5.3-flash` | unknown | ? | ✅~ | ✅~ | – | ✅~ | – | ★★★★☆ Strong (84) | 34 | free tier | extraction, agent, fast, coding |
| nvidia | `stepfun-ai/step-5-preview` | unknown | ? | ✅~ | ✅~ | – | – | – | ★★★★☆ Strong (80) | 34 | free tier | extraction, agent |
| nvidia | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | 30B | ? | ✅~ | ✅~ | – | – | ✅~ | ★★★★☆ Strong (79) | 30 | free tier | reasoning, extraction, agent, fast |
| nvidia | `nvidia/nemotron-3.5-lightning-30b-a3b` | 30B | ? | ✅~ | ✅~ | – | – | ✅~ | ★★★★☆ Strong (79) | 30 | free tier | reasoning, extraction, agent |
| gemini | `gemma-4-31b-it` | 31B | ? | ✅~ | ✅~ | – | – | – | ★★★☆☆ Good (75) | 44 | free tier | extraction, agent |
| gemini | `gemma-4-26b-a4b-it` | 26B | ? | ✅~ | ✅~ | – | – | – | ★★★☆☆ Good (72) | 46 | free tier | extraction, agent |
| nvidia | `poolside/laguna-xs-2.1` | unknown | ? | ✅~ | ✅~ | – | ✅~ | – | ★★★☆☆ Good (70) | 34 | free tier | extraction, agent, coding |
| nvidia | `bigcode/starcoder2-15b` | 15B | ? | ✅~ | ✅~ | – | ✅~ | – | ★★★☆☆ Good (64) | 38 | free tier | extraction, agent, coding |
| nvidia | `google/gemma-3-12b-it` | 12B | ? | ✅~ | ✅~ | ✅~ | – | – | ★★★☆☆ Good (61) | 40 | free tier | vision, extraction, agent, fast |
| nvidia | `google/gemma-3-4b-it` | 4B | ? | – | ✅~ | ✅~ | – | – | ★★☆☆☆ Fair (45) | 53 | free tier | vision, fast |
| nvidia | `nvidia/nemotron-3.5-bolt-e4b` | unknown | ? | ✅~ | ✅~ | – | – | ✅~ | ★☆☆☆☆ Basic (40) | 34 | free tier | reasoning, extraction, agent |

## 5. Last refresh: gateway health

| Gateway | Status | HTTP | Free models | Added | Removed | Error |
|---|---|---:|---:|---:|---:|---|
| openrouter | ok | 200 | 11 | 0 | 4 |  |
| groq | ok | 200 | 4 | 0 | 0 |  |
| cerebras | skipped | – | – | – | – | API key not configured |
| gemini | ok | 200 | 32 | 0 | 22 |  |
| mistral | ok | 200 | 25 | 0 | 0 |  |
| nvidia | ok | 200 | 14 | 0 | 7 |  |
| together | error | 401 | – | – | – | Client error '401 Unauthorized' for url 'https://api.together.xyz/v1/m |
| fireworks | skipped | – | – | – | – | API key not configured |
| tokenharbor | no_free_models | 200 | 0 | 0 | 0 |  |
| fastrouter | ok | 200 | 11 | 0 | 16 |  |

Full history: [refresh_log.jsonl](refresh_log.jsonl).

