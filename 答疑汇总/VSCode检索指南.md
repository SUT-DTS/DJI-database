# 在 VSCode 中检索答疑

## 打开专用工作区

在 VSCode 选择「文件 → 从文件打开工作区」，打开仓库根目录的 [RoboMaster答疑检索.code-workspace](../RoboMaster答疑检索.code-workspace)。已配置 `code` 命令时，也可以在仓库根目录运行以下命令。

```bash
code "RoboMaster答疑检索.code-workspace"
```

工作区聚焦 `答疑汇总/2027`，无需安装扩展，默认全文搜索聚焦单条问答正文。资源管理器显示总索引、分类索引和问答文件夹。附件和 JSON 在此工作区中隐藏，正文仍可预览本地图片，原文件仍存放在赛季目录。

## 三种查找方式

| 想找什么 | 操作 |
| --- | --- |
| 已知问答编号 | 按 `Ctrl+P`，输入四位编号，如 `0357` 或 `0726`，选择对应 Markdown |
| 按关键词找问题或答复 | 按 `Ctrl+Shift+F`，输入 `电气隔离`、`自定义终端` 等关键词，点击结果进入该条问答 |
| 按赛事或问题分类浏览 | 打开 [分类索引](2027/分类索引/README.md)，选择赛事、制作规范手册、技术评审等类别，再点击问题编号 |

macOS 将上述快捷键中的 `Ctrl` 换为 `Cmd`。文件名摘要取自原问题前段，全文查找请使用全局搜索。搜索结果可展开查看同一条问答中的多处命中。

打开 Markdown 后按 `Ctrl+Shift+V` 预览，macOS 使用 `Cmd+Shift+V`，可查看表格、官方答复与图片。也可以在资源管理器右键文件选择「打开预览」。

## 搜索范围

专用工作区的 `search.exclude` 排除分类索引、总索引、JSON、附件和旧分卷命名，减少同一内容在多个文件中的重复命中。这些配置仅在打开该工作区时生效。搜索栏展开「切换搜索详细信息」，应保持「使用排除设置和忽略文件」开启。

如果要连同索引一起查找，可在搜索详细信息中临时关闭上述选项。若仍使用完整资料库文件夹，全局搜索的「包含的文件」可填写以下范围。

```text
答疑汇总/2027/问答/*.md
```

这些设置参考 VSCode 官方 [搜索说明](https://code.visualstudio.com/docs/editing/codebasics)、[工作区说明](https://code.visualstudio.com/docs/editing/workspaces/multi-root-workspaces) 和 [Glob 规则](https://code.visualstudio.com/docs/editor/glob-patterns)。

## 文件与更新

```text
RoboMaster答疑检索.code-workspace
答疑汇总/
  2027/
    README.md                 全部问答索引
    分类索引/
      README.md               赛事与问题分类入口
      赛事/
      问题分类/
    问答/
      0001-问题原文摘要.md
      0002-问题原文摘要.md
    阅读布局清单.json          自动生成文件与哈希
    问答数据.json              来源快照
    同步报告.json
    附件/
```

运行同步脚本会自动维护正文、分类数量、索引和链接。问题摘要变化时，文件名可能随之改变，原始编号和来源 ID 保持对应。需要保存某条问答的位置时，优先记住编号，更新后通过 `Ctrl+P` 查找。

正文与索引是自动生成内容，整理个人笔记时使用独立文件名，避免覆盖生成文件。更多更新用法见 [同步说明](同步说明.md)。

## English

Open `RoboMaster答疑检索.code-workspace` using **File → Open Workspace from File**. No extensions are required. Use Quick Open with a zero-padded question number, Find in Files for full-text search, or the category index for navigation. On macOS, use Command instead of Control. Generated indexes, JSON and attachments are excluded from default search. The manual synchronization tool also maintains the single-question Markdown files and all category links.
