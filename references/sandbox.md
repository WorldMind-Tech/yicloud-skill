# 沙盒

选择短时、无入站、无需 sudo 的任务。按[沙盒指南](https://theyilabs.com/docs/cloud/zh/guides/sandboxes.html)核对当前限制。沙盒在 `/workspace` 执行。根据所选规格确认网络、命令超时、存储和空闲回收规则，为取回结果留出时间。

## 报价

```text
OFFERS sandbox --seconds TIMEOUT --count COUNT
QUOTE sandbox --class CLASS --seconds TIMEOUT --count COUNT
QUOTE sandbox --region REGION --machine-type TYPE --seconds TIMEOUT --count COUNT
YI sandbox list --profile NAME --limit LIMIT
```

按[实时目录](compute.md)选择。报价按整批超时上限估算预扣，取所选沙盒的价格和限制。允许中断时，可在地区机型的筛选和报价中添加 `--spot`，核对沙盒专属 Spot 价格和供给信号。报价后等用户确认费用、输入、输出和自动删除。

## 已确认的短任务

单条命令可将获准的本地脚本上传、执行、取回输出、自动释放。先确保结果目录存在。把下面的命令和路径替换为本项目真实入口，`REQUEST_ID` 用每个新任务独立的 UUID。

```text
YI --approved sandbox run --profile NAME --class CLASS --timeout-s TIMEOUT --exec-timeout-s COMMAND_TIMEOUT --label project=PROJECT --label run=RUN --upload ./task.py /workspace/task.py --cmd "python3 /workspace/task.py > /workspace/results.json" --download /workspace/results.json ./results/RUN.json --idempotency-key REQUEST_ID --output json
```

核实 `execution.exit_code`、本地结果内容和 `cleanup.confirmed`，失败时用 `resource_id` 查状态，禁止盲目重跑。`--stream --output json` 返回逐行事件。需要在自动删除前人工检查结果时，优先用下方分步模式。

## 已确认的分步任务

```text
YI --approved sandbox create --profile NAME --class CLASS --timeout-s TIMEOUT --idle-timeout-s IDLE_TIMEOUT --label project=PROJECT --label run=RUN --idempotency-key REQUEST_ID --output json
YI sandbox wait ID --profile NAME
YI sandbox get ID --profile NAME
YI --approved sandbox upload ID ./task.py /workspace/task.py --profile NAME
YI --approved sandbox exec ID --profile NAME --cmd "python3 /workspace/task.py > /workspace/results.json" --timeout-s COMMAND_TIMEOUT --stream --output json
YI --approved sandbox download ID /workspace/results.json ./results/RUN.json --profile NAME
```

按报价替换所有参数。地区机型用 `--region REGION --machine-type TYPE` 替换 `--class CLASS`。需 Spot 时用支持 `--spot` 的 `sandbox create`，勿假定 `sandbox run` 支持。`sandbox keepalive ID` 只重置空闲计时。命令失联时先检查任务，`exec` 不自动重试。核验结果后按授权运行 `YI --approved sandbox delete ID --profile NAME --yes`，用 `YI sandbox wait ID --profile NAME --state deleted` 和 `YI sandbox receipt ID --profile NAME --output json` 查结算。

HTTP 对应 `/v1/sandboxes`、`/{id}/exec`、`/{id}/files`、`/{id}/keepalive` 和 `/{id}/receipt`。默认让 CLI 处理分块、鉴权和幂等。恢复与费用见[算力与核账](compute.md)。
