# 模型 API 与编程助手

## 只读核对与估价

```text
YI doctor --profile NAME --require gateway --output json
YI model list --profile NAME --output json
MODEL status --profile NAME
MODEL models --profile NAME
QUOTE model --model MODEL_ID --input-tokens INPUT --output-tokens OUTPUT_LIMIT --count COUNT
```

- `YI` 用官方 CLI。`MODEL` 是独立 HTTP 客户端，需要 Python `requests`。Windows 下 `--profile NAME` 通过 `keyring` 在内存中使用对应系统凭据。其他平台或已有受管环境变量时改用 `--env`，只读已经配置的 `YI_CLOUD_API_KEY`，不导出系统凭据。两种来源二选一。用 `status` 对照项目和 `scopes`。确认拥有模型 API 权限后再发模型请求。
- [公开目录](https://cloud.theyilabs.com/v1/catalog)提供当前模型、能力与价格。`QUOTE model` 估算纯文本聊天、向量和重排，按每次请求输入量和输出上限计算，按次向上取整到微美元。向量和重排省略 `--output-tokens`。对长上下文和缓存写入取较高价格，不预设缓存折扣。这是预算估算，真实 token 和预扣以平台为准。
- 图像、音频、视频、实时对话要按[官方模型指南](https://theyilabs.com/docs/cloud/zh/guides/models.html)和当前目录的相应模态费率、预扣规则另算。未知项不能当作免费。列清模型 ID、输入来源、条数、输出限制与预算，等待明确授权再发送内容。

## 直接调用

在当前项目按约定选择输入和新输出路径。请求体文件不放 Key，只放经授权可发送的数据。单次请求示例，替换模型 ID，输出上限与批准的估价一致。

```json
{"model":"MODEL_ID","messages":[{"role":"user","content":"Return a single word describing this sample."}],"max_tokens":128}
```

```text
MODEL chat --profile NAME --body request.json --out response.json --approved
```

客户端只向 `https://cloud.theyilabs.com/v1` 发单次请求，不跟随跨站跳转或自动重试。先核对输出路径、可写性及剩余空间。聊天请求只取一个候选。逐次检查 HTTP 结果、有效内容、`usage` 和请求 ID，按已批次数和总额跟踪累计开销。下一次预扣可能超出剩余预算时先停下。超时先核账，避免重复请求。

| 子命令 | POST 路径 | 请求与结果 |
|---|---|---|
| `chat` | `/chat/completions` | `messages` 和输出上限，读取 `choices` |
| `responses` | `/responses` | 仅限 `responses_api=true` 的模型，传 `input` 和 `max_output_tokens`，读取 `output` |
| `messages` | `/messages` | Anthropic 格式，传 `messages`、`max_tokens`，系统指令独立传，读取 `content` |
| `embeddings` | `/embeddings` | `input` 按模型支持的字符串或数组，检查条数和向量维度 |
| `rerank` | `/rerank` | `query`、`documents` 和 `top_n`，核对返回索引 |
| `images`、`videos` | `/images/generations`、`/videos/generations` | `prompt` 和对应参数，保存包含媒体数据的 JSON，不把内容打印到对话 |
| `speech` | `/audio/speech` | `input`、`voice` 和 `response_format`，结果存 WAV |
| `transcribe` | `/audio/transcriptions` | `--body` 指向模型及语言参数，另加 `--wav FILE` 上传 PCM WAV |

需要流式处理时改用项目现有 SDK，OpenAI 兼容地址为 `https://cloud.theyilabs.com/v1`，Anthropic 为 `https://cloud.theyilabs.com`。`/v1/realtime` 是 WebSocket，按官方文档使用支持鉴权头的客户端，不用本批处理脚本。

## 用模型启动本地工具

先用 `YI model list --for codex --profile NAME` 或 `--for claude` 核实兼容性。用户明确同意将相应项目内容发送至模型并批准用量后，才运行 `YI --approved agent run codex --profile NAME --model MODEL_ID` 或 `YI --approved agent run claude --profile NAME --model MODEL_ID`。本机要有对应工具。Antigravity 可以调用此技能的脚本，启动其他客户端前用 `YI agent run --help` 核实支持范围。管理云资源不需要启动嵌套助手。
