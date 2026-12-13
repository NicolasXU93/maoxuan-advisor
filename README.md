# 毛选参谋 · maoxuan-advisor

一个中文决策分析 Skill，附带两个可独立调用的 Codex 子代理，以及《毛泽东选集》五卷 229 篇的离线检索索引。

适合项目推进、谈判、资源取舍和复盘。先问哪件事真正影响结果，再让另一名分析者独立检查判断所依赖的前提。只想查一句话出自哪一篇，也可以直接问。

## 在 Codex 里使用

将本仓库克隆到本地，在 Codex 打开仓库根目录。项目内已有 [Skill](.agents/skills/maoxuan-advisor/SKILL.md)、[参谋](.codex/agents/maoxuan.toml) 和 [反方](.codex/agents/maoxuan_reviewer.toml) 配置。项目内使用无需改写个人设置。

```sh
git clone https://github.com/NicolasXU93/maoxuan-advisor.git
cd maoxuan-advisor
```

在对话里任选一个问题尝试。

> $maoxuan-advisor 本周只有一次试制机会。老客户说下月可能加量，新客户要求周五送样。请让参谋和反方独立分析，告诉我今天必须向谁确认什么。

> 请单独调用 maoxuan_reviewer，检查这个判断有哪些隐含前提，给我一个成本最低的验证方法。

> $maoxuan-advisor “没有调查，没有发言权”出自哪一篇？请查到原文后给我小节和链接。

默认按需使用八种[分析方法](.agents/skills/maoxuan-advisor/references/methods.md)。支持委派时，由主对话给两名代理相同的事实，分别取得意见，再判断分歧。若客户端不支持独立委派，明确注明同一回答内自查。只问出处时直接核对。

**想在其他项目使用**，可将完整的 `.agents/skills/maoxuan-advisor` 目录放入用户级 `~/.agents/skills/`，将两份角色 TOML 放入 `~/.codex/agents/`。如已有同名文件，请先比较差异。其他支持 Agent Skills 的客户端可单独加载技能目录，独立角色的注册方式依客户端而定。GitHub 仓库不自动安装到个人账户。

[Codex 技能目录说明](https://developers.openai.com/codex/skills/) · [Codex 自定义子代理说明](https://developers.openai.com/codex/subagents/)

## 一个决策例子

假设试制设备本周只能用一次。老客户有口头加量意向，新客户有送样日期，尚未承诺通过后下单。

| 视角 | 应当查明的问题 |
| --- | --- |
| 参谋 | 能否按时交付？错过周五是否失去本轮评审资格？ |
| 反方 | 如果新客户可以延期，老客户的版本是否冻结？提前试制能否产出可用结果？ |
| 主对话 | 先确认最晚切换时间。若延期会出局且可按时交付，优先保障送样。若两边都没有可用的试制条件，考虑保留资源。 |

## 查原文

查找工具使用 Python 3.9+ 标准库，无需 API 密钥。以下命令均从仓库根目录运行。

```sh
python3 .agents/skills/maoxuan-advisor/scripts/lookup.py title 矛盾论
python3 .agents/skills/maoxuan-advisor/scripts/lookup.py locate "没有调查，没有发言权"
python3 .agents/skills/maoxuan-advisor/scripts/lookup.py verify "没有调查，没有发言权" --id 006
```

- `title` 离线查编号或篇名。
- `locate` 离线找候选篇目。采用逐篇布隆过滤器，检查连续四字片段。建议输入至少八个连续有效字符。误报、异文和繁简差异都需要复核。
- `verify` 比对文件 SHA-256 后核对原句，返回固定版本的行链接与短节选。未配置本地原文时，从 GitHub 获取对应篇目。只传递固定文件路径，不上传查询词。外部服务能看到访问的篇目。网络不可用时可以离线核对。

示例中第三条命令应指向第一卷 [《反对本本主义》第一节](https://github.com/weiyinfu/MaoZeDongAnthology/blob/cf86018096980815a5b885dd9d7211da29fbf287/src/006-%E5%8F%8D%E5%AF%B9%E6%9C%AC%E6%9C%AC%E4%B8%BB%E4%B9%89.md#L6)。[原文核查说明](.agents/skills/maoxuan-advisor/references/sources.md)包含对读入口和异常处理。

### 离线核对与复现

使用本地已有的原文目录或另行取得相同版本的副本。下面给出在新目录中准备副本和运行测试的示例。对原文的访问和使用遵循来源方的权利与许可。

```sh
git clone https://github.com/weiyinfu/MaoZeDongAnthology.git local-corpus
git -C local-corpus checkout --detach cf86018096980815a5b885dd9d7211da29fbf287
export MAOXUAN_KB_PATH="$PWD/local-corpus"
python3 .agents/skills/maoxuan-advisor/scripts/lookup.py verify "实践、认识、再实践、再认识"
python3 rebuild_index.py local-corpus --check
MAOXUAN_TEST_SRC=local-corpus python3 -m unittest discover -s tests -v
```

直接运行 `python3 -m unittest discover -s tests -v` 可执行不依赖原文的测试。完整测试包含逐篇校验、首中尾片段查找及误引识别。重建索引时请在核对来源版本后去掉 `--check`。索引仅包含编号、摘要校验值与位集合，不含整篇文本。

## 来源及许可

- 本项目自编程序、角色及说明按 [MIT](LICENSE) 许可。
- 方法分类参考 [SamadhiFire / 新青年](https://github.com/SamadhiFire/xinqingnian-maoxuan-skill/tree/4382484d8a4867f0bf9a6d089e04939618943dfb)，保留[上游 MIT 声明](.agents/skills/maoxuan-advisor/references/upstream-license.txt)。
- 篇名、卷次和索引以 [weiyinfu / MaoZeDongAnthology](https://github.com/weiyinfu/MaoZeDongAnthology/tree/cf86018096980815a5b885dd9d7211da29fbf287) 这一整理本为准。项目许可不涵盖原著和第三方资料。需要正式引文时请核对指定版本。本项目与上述项目独立。
