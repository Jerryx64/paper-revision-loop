# 在本地累计改稿经验

把能在下一篇论文中复用的意见写成一条规则，并说明如何验收。只涉及一次排版或特定稿件的意见留在原项目。每三条新规则组成一批。根据作者已明确的授权范围更新本地版本或同步到指定仓库。

## 开始使用

需要 Python 3.10 或更新版本，无需安装依赖。从技能目录运行。示例使用虚构意见，脚本会展开路径中的 `~`。多次调用须指向同一份本地 SQLite 文件。

```sh
python -B scripts/feedback.py --ledger "~/.paper-revision-loop/feedback.sqlite3" status --all
python -B scripts/feedback.py --ledger "~/.paper-revision-loop/feedback.sqlite3" add --key explain-cost --source "反馈甲" --lesson "报告加速比时同时注明计时范围。" --test "逐项核对预处理和后处理是否计入。"
python -B scripts/feedback.py --ledger "~/.paper-revision-loop/feedback.sqlite3" status
python -B scripts/feedback.py --ledger "~/.paper-revision-loop/feedback.sqlite3" batch
```

台账留在**技能和公开仓库之外**的个人目录。脚本拒绝技能目录内的路径。文件未加密，命令行也可能进入终端历史。来源用自己能回查的简短代号，避免姓名、私有链接、原始批注、未公开数据或凭据。不要上传台账，也不要把完整的 `status --all` 或 `batch` 输出贴进公开日志。

1. 初次使用时，把技能已有规则用 `add ... --baseline` 登记。它们不计入待办。以后新增意见用普通 `add`。重复登记不会重置原有状态。
2. 登记前先用 `status --all` 比较已有规则的含义和验收方法。同义意见沿用原键，独立意见用新的小写英文键，单词间以单个连字符分隔。脚本没有语义判断能力。
3. 同键或相同规范化规则文本只计一次。文本按 Unicode NFKC 规范化，忽略大小写、连续空白和末尾句号、问号、叹号。首次的来源、规则和验收方法保持原样，重复项补记不同来源及别名。键和文本分别指向不同记录时，先人工核对。
4. `batch` 只读取最早三条待办，不足三条时返回空数组。检查三条是否都能通用，移除项目细节，逐条按验收方法验证，保留不利结果。未获发布授权时，停在本地候选稿，不发布、不关闭。
5. 已获发布授权时，把三条脱敏后的规则及验收方法纳入[后续经验](updates.md)或对应章节，检查隐私、示例和测试。只同步已授权的通用内容，并核对目标仓库、公开版本中三条规则的实际内容和对应提交号。核验通过后，按 `batch` 返回顺序将三个原键和完整提交号代入下面的命令。脚本只检查键和提交号格式，无法验证远端内容、授权或提交是否存在。它不会联网、提交或发布。

```sh
python -B scripts/feedback.py --ledger "~/.paper-revision-loop/feedback.sqlite3" close --keys FIRST SECOND THIRD --commit FULL_SHA
```

关闭只影响该批，后续待办继续排队。若顺序已变化，重新读取 `batch` 并核对公开内容。不要用占位提交号关闭。

## 输出约定

每次向标准输出写一行 UTF-8 JSON。退出码 0 表示成功，2 表示失败。Windows 终端若有乱码，请将终端的输出编码切换为 UTF-8。程序读取时显式指定 UTF-8。

| 字段 | 含义 |
| --- | --- |
| `ok`、`error` | `ok` 为布尔值，失败时附简短错误，不回显参数。失败时以重新查询的状态为准。 |
| `pending`、`ready` | 操作后的待办整数和是否已满三条的布尔值。`ready` 只表明数量达标。 |
| `records` | `status --all` 按首次登记顺序返回全部记录，`batch` 返回三条或空数组。其他调用返回空数组。 |
| 单条记录 | `key`、`source`、`lesson`、`test` 为首次内容。`sources` 包含首次来源，`aliases` 只列别名。`state` 为 `baseline`、`pending` 或 `closed`。`commit` 只在关闭后有值，其余为 `null`。 |
| `add` | 返回原键 `key`、当前 `state`，以及是否新建 `added`、是否计入新待办 `counted`、是否重复 `duplicate` 三个布尔值。 |
| `close` | 返回 `closed` 键列表和小写 `commit`。提交号须为 40 位十六进制且不能全为零。 |
