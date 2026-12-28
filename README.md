# Gmail Filters · 邮件分流

把订阅读物、AI 官方更新和自动任务分开，给需要回复或处理的邮件留出收件箱。
这是一个可编辑的 Gmail 过滤器模板。导入后由 Gmail 自己执行，不需要部署服务、授权第三方应用或定时运行脚本。

**[下载标准版 XML](https://raw.githubusercontent.com/ayaoayaoayao/gmail-filters/main/filters.xml)** · **[下载保留收件箱版 XML](https://raw.githubusercontent.com/ayaoayaoayao/gmail-filters/main/trial.xml)** · [查看规则源文件](rules.json)

## 先选一版

第一次使用建议选 `trial.xml`。两个版本的匹配条件相同，试用版不执行自动归档。标准版 `filters.xml` 按下表处理新邮件。两版都保留未读状态，不自动删除、转发或退订。**只导入一版**，以免规则叠加。

| 来源 | 去向 | 标准版收件箱 |
| --- | --- | --- |
| One Useful Thing、ByteByteGo、Simon Willison、AI Evals、Dan Koe、alphaXiv，排除部分重要通知 | 1-优先阅读 | 跳过 |
| OpenAI 开发者新闻、产品更新，按主题筛选 | 2-AI官方更新 | 跳过 |
| Claude、Google AI Studio、Gemini 指定发件人，排除部分重要通知 | 2-AI官方更新 | 跳过 |
| ChatGPT 的 Task Update 通知 | 3-自动任务通知 | 跳过 |
| GitHub 的 CI 和部分版本发布通知，排除提及及作者通知 | 3-自动任务通知 | 保留 |
| DAIR.AI 社区摘要与发帖提醒 | Gmail 内置「论坛」 | 跳过 |

归档后仍可在「所有邮件」里找到。读取 DAIR.AI 简报可搜索 `category:forums from:noreply@academy.dair.ai`。没有匹配规则的邮件沿用 Gmail 原有处理方式。导入规则不会替你订阅任何刊物。

## 导入与验收

1. 在电脑上打开 [Gmail 过滤器设置](https://mail.google.com/mail/u/0/#settings/filters)，先核对右上角账号。已有规则请先勾选并导出备份，保存在本地。
2. 将上面的 XML 链接另存为文件。打开「导入过滤器」，选择文件，点击「打开文件」。只勾选需要的规则，首次导入建议不勾选应用到现有邮件。
3. 点击「创建过滤器」。核对三个标签的名称和归档选项。若「论坛」没有被识别，编辑社区规则，选择「归类为 → 论坛」。同名标签已存在时检查是否符合预期。
4. 用下面的搜索检查实际邮件。搜索结果包含历史邮件，判断新规则是否生效时要看导入后的新来信。没有来信时，零命中不能证明配置生效。

| 检查 | 复制到 Gmail 搜索框 |
| --- | --- |
| 阅读标签是否生效 | `from:thedankoe@substack.com label:1-优先阅读` |
| CI 通知是否仍可见 | `from:notifications@github.com cc:ci_activity@noreply.github.com in:inbox` |
| 检查可能误归档的重要通知 | `label:2-AI官方更新 subject:{security login payment 验证码 账单 安全}` |
| 查看任务邮件 | `from:noreply@tm.openai.com subject:(Task Update)` |

**切换或撤销**：按发件人和动作找出本次导入的规则，移除这些规则后再导入另一版。保留其他已有规则。移除过滤器不会自动恢复历史邮件的位置。若想恢复，按发件人、日期及标签检索，核对后手动移回收件箱。仅在原规则被移除时才需从备份恢复相应条目。

## 取舍和边界

- 阅读和 Claude / Google 规则启用 `exclude_notices`，遇到「验证码」「payment receipt」等主题短语时，整条规则跳过，不打标签也不归档。短语表见 [filters.py](filters.py) 的 `NOTICE_PHRASES`，不可与自定义 `query` 同时启用。新措辞可能漏掉，讨论这些话题的资讯也可能留在收件箱。试用时请按发件人搜索，核对有无漏标，其他规则仍可能生效。
- OpenAI 规则同时检查发件人和中英文主题，排除常见登录、账单和隐私字样。关键词会漏掉新标题，也可能误判。模板没有自动归档 Google 账号数据共享通知的规则。
- 公开版保留 Gmail 的垃圾邮件检查。若个人版本曾启用「永不将其发送到垃圾邮件」，这里没有复制该例外。GitHub 规则不强制移回收件箱，其他过滤器仍可能影响该邮件。
- XML 使用 Gmail 的 Atom 导入格式。仓库测试验证结构和输出一致性，不能替代真实邮箱中的导入验收。参阅 [Google 导入说明](https://support.google.com/mail/answer/6579?hl=zh-Hans) 和 [搜索运算符](https://support.google.com/mail/answer/7190?hl=zh-Hans)。

## 离线归档风险筛查

在仓库根目录运行 `python3 eval_offline.py`（Python 3.10+，仅用标准库）。默认读取脚本旁的 `rules.json` 和 `eval_cases.json`，可用 `--rules` 和 `--cases` 指定其他文件。脚本不连接 Gmail，不修改规则或邮件。

- `python3 -m unittest -v` 检查规则和两版 XML 的结构与一致性。
- 离线筛查只模拟标准版是否归档。发件人按地址精确匹配，简单主题和通知短语按子串匹配，均忽略大小写。Gmail 分词和短语匹配可能不同。`PASS` / `FAIL` 表示模拟结果与预期相符 / 不符。发件人命中含 `query` 或复杂主题的规则时显示 `UNKNOWN`，不计分。
- 运行完成后，若模拟把应留在收件箱的 `critical` 邮件归档，退出码为 `2`，否则为 `0`。案例集为空或 ID 重复等输入错误返回 `1`。虚构开发案例只用于发现风险，无法估计真实准确率。实际效果需按上方步骤在 Gmail 中核查。

**Agent Change Review · Agent 改动验收（Experimental v0.1）** 先约定要改善什么、哪些行为不能退步，再用可复现的证据决定是否合并。Gmail Filters 提供第一轮离线演练。独立验收及跨项目复用尚待验证。[阅读方法与复现步骤](docs/agent-optimization-loop.md)

## 自定义与迭代

Python 3.10 或更高版本，仅使用标准库。普通用户直接下载 XML 即可。脚本只读写本地文件，预览不会连接 Gmail。

```sh
# 本地定制。个人规则与生成文件均被 Git 忽略
cp rules.json rules.local.json
# 编辑 rules.local.json 后查看每条规则对应的搜索语句
python3 filters.py --config rules.local.json --preview
python3 filters.py --config rules.local.json --keep-inbox --output trial.local.xml
python3 filters.py --config rules.local.json --output filters.local.xml
```

规则的 `senders` 是发件人地址列表，列表内任一个匹配即可。`subject` 和 `query` 是可选的额外条件。每条必须有稳定的 `id`、布尔值 `archive`，以及 `label` 或 `category: forums` 其中之一。只想增加一个阅读来源时，在 `reading.senders` 追加发件地址即可。

修改公共模板时，以 `rules.json` 为准，同时重新生成两个版本并运行测试。

```sh
python3 filters.py
python3 filters.py --keep-inbox --output trial.xml
python3 -m unittest -v
git diff
```

请勿提交个人 Gmail 导出文件、收件地址、邮件原文、令牌或截图。提交规则变更时说明预期匹配和应当排除的示例，用虚构内容即可。

[MIT License](LICENSE) · 初始版本 0.1.0
