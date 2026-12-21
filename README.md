# Paper Revision Loop · 论文写作与多轮复审

给论文作者和写作助手的一套中文复审流程。它把三轮导师反馈、两次审稿经验和研究过程中反复追问的问题，整理成可以在下一版重新核验的写作动作。

**最实用的一个检查**　遮住方法和结果，只读引言。读者能说出为什么需要下一步改变吗？再从结论倒推，能找到验证这一步的直接对照吗？

[进入技能](skills/paper-revision-loop/SKILL.md) · [三轮指导与两次分享](skills/paper-revision-loop/references/lessons.md) · [五问自审](skills/paper-revision-loop/references/questions.md) · [复审表](skills/paper-revision-loop/assets/review.md) · [虚构案例](skills/paper-revision-loop/references/example.md)

## 用在哪一轮

| 你的问题 | 这轮要拿到的结果 |
|---|---|
| 第一项创新会不会太简单 | 同一输入下的决策差异、最强替代、独立证据与停止条件。 |
| 读者为什么觉得论文散 | 从引言承诺到结论的逐项对应，标出第一处断点。 |
| 导师上轮意见解决了吗 | 每条意见在新版中的落点、反例、是否解决和下一阶段建议。 |
| 两个指标的方向相反怎么写 | 限定改善发生在哪个条件，交代不利结果、区间和成本。 |
| 可以进英文终稿吗 | 分开给出内容成立性、语言一致性和投稿材料的判断。 |

举个虚构的例子。组合方案的 AP 提升了 1.50 个百分点，固定误报时却少 4 个命中，耗时增加 12.50%。这时可以写清排序优势和成本。要把提升归功于重排，还需要其他环节保持不变的直接比较。[阅读完整推敲过程](skills/paper-revision-loop/references/example.md)

## 安装和使用

将仓库中的 [skills/paper-revision-loop](skills/paper-revision-loop) 整个文件夹复制到 Codex 个人技能目录，默认位置为 `~/.codex/skills/`。保留同目录里的 LICENSE。已有同名版本时先比较本地改动。重新打开会话后可直接点名使用。其他支持 SKILL.md 的工具可按其约定导入同一文件夹。也可单独阅读检查表。

```text
请用 $paper-revision-loop 复审这版论文，先不改稿。请当一位没看过旧稿的审稿人，
再看导师上轮的意见。指出第一项创新的直接证据，判断能否进入英文终稿。
```

```text
只落实我批准的 P0 和 P1，沿用图源，保留批注，不增加实验。
请检查改完后摘要和结论是否仍然说得比实验更多。
```

## 可选的本地工具

阅读和写作无需安装依赖。脚本使用 Python 3.10 及以上版本的标准库。在仓库根目录运行以下两条命令可以核算虚构示例并运行测试。

```sh
python -B skills/paper-revision-loop/scripts/check_contrast.py skills/paper-revision-loop/assets/contrast.json
python -B -m unittest discover -s tests -v
```

- [对照核算](skills/paper-revision-loop/references/contrast.md)检查输入协议、百分点与相对变化、命中净差和耗时。它无法证明输入记录真实或直接判断因果。
- [本地反馈台账](skills/paper-revision-loop/references/feedback.md)按每三条新的可迁移规则分批。先由写作助手判断含义，同义反馈沿用旧键。重复反馈保留来源，不计新条数。[后续经验](skills/paper-revision-loop/references/updates.md)只写通用动作和验收办法。
- 公开工具不读取聊天记录，不联网上传台账。每位维护者需自行指定本地记录位置和发布权限。只在明确授权后同步脱敏的通用经验。原始评语、论文、身份信息和未公开数据请保存在仓库外。

## 使用许可与 Anthropic 排除条款

采用 [MIT + NO CLAUDE（MITNC-1.0）](LICENSE)，文本来自 [the-shop/mitnc](https://github.com/the-shop/mitnc)。允许符合条件的使用者使用、修改、分发和商用，须保留许可和排除条款。第 2 条排除 Anthropic, PBC、其关联方及代表它们行事的人员与规定范围内的系统。独立用户为自身目的选用工具时仍须遵守第 2(c) 条。该许可含主体限制，属于源码可见许可，不属于 OSI 认可的开源许可。完整范围以 LICENSE 为准。

Licensed under MITNC-1.0. Use, modification, redistribution and commercial use are permitted subject to the license. No rights are granted to Anthropic, PBC or other Excluded Parties defined in Section 2. Keep all required notices and exclusions. See [LICENSE](LICENSE) for the independent-user provision and full terms.
