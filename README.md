# Yi Cloud Skill

在编程助手里说清任务、预算和时间，先看配置与报价，再决定是否运行。

> 我有一份推理脚本，需要单卡显存至少 24 GB。跑两小时，预算 5 美元，不能中断。帮我选两款，先别开机。

助手会核对显存、地区、计费方式和整批费用。目标机型缺货时，保留原条件查备选。查不到库存就说明原因，不会自动排队、跨区或提高预算。

**内部评审版 · CLI 1.0.0**　基于用户提供的 yi-cloud 来稿改编。已通过 24 项离线测试，真实云环境联调、来稿分发许可和对外发布待确认。仅在团队内试用。

## 开始使用

1. 准备 Python 3.9+ 和 [Yi Cloud CLI](https://github.com/WorldMind-Tech/yicloud-cli/releases/tag/yicloud-v1.0.0)。先在终端执行 `yicloud --version`。
2. 把仓库克隆到客户端技能目录下的 **yi-cloud** 文件夹，确保里面直接是 [SKILL.md](SKILL.md)。同名目录已存在时先比较版本，保留本地修改。
3. 新建会话，说“用 yi-cloud 查一下满足条件的机型，只询价”。查公开目录不需要粘贴 Key。账号相关操作请按[接入说明](references/access.md)核对项目和权限。

```sh
# Codex 示例。在有仓库访问权限的本地终端执行
git clone https://github.com/WorldMind-Tech/yicloud-skill.git ~/.codex/skills/yi-cloud
```

Claude Code 可把目标目录换为 `~/.claude/skills/yi-cloud`。客户端加载情况需在本机验证。日常选机使用 Python 标准库和官方 CLI。可选的 HTTP 模型脚本另需 requests，Windows 使用已保存的 profile 时另需 keyring。

## 可以这样问

| 目标 | 例子 | 参考 |
|---|---|---|
| 推荐机器 | 两台机器，每台 4 卡，报整批价格。缺货就列同区备选。 | [选型和计费](references/compute.md) |
| 跑批处理 | 已有可恢复的脚本，今晚跑完。比较按需和 Spot 的等待时间与成本。 | [GPU 作业与预算](references/cli.md) |
| 临时环境 | 帮我规划一次沙盒测试，只上传指定脚本，完成后取回报告。 | [沙盒](references/sandbox.md) |
| 模型估价 | 估算 200 次调用的费用，先不发送正文。 | [模型](references/models.md) |
| 查账 | 上次创建时网络断了。查原任务、输出和最终费用，不要再开一台。 | [恢复和回执](references/compute.md) |

## 开发与验收

在仓库根目录运行 `python3 -B -m unittest discover -v`。测试使用模拟目录和命令，不需要账号，不启动云资源。离线示例的金额是虚构数据。

- [验收场景](references/cases.md) · [模拟数据](references/plan.json) · [CLI 官方仓库](https://github.com/WorldMind-Tech/yicloud-cli)
- 在 Issues 反馈用户原话、版本、期望与实际结果。删除密钥、个人信息、原始日志和业务数据。
- Python 包装器只做本地参数检查。服务端权限、预算和用户确认需要分别核实。禁止把 Key 写进仓库或聊天。
