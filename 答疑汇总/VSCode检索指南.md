# 在 VSCode 中检索答疑

## 打开专用工作区

在 VSCode 选择「文件 → 从文件打开工作区」，打开仓库根目录的 [RoboMaster答疑检索.code-workspace](../RoboMaster答疑检索.code-workspace)。已配置 `code` 命令时，也可以在仓库根目录运行以下命令。

```bash
code "RoboMaster答疑检索.code-workspace"
```

工作区聚焦 `答疑汇总/2027`，无需安装扩展，默认全文搜索聚焦单条问答正文。资源管理器显示总索引、分类索引和问答文件夹。总索引和分类索引默认以 Markdown 预览打开，单击编号即可查看该条问答，跳转后继续使用预览。附件和 JSON 在此工作区中隐藏，正文仍可预览本地图片，原文件仍存放在赛季目录。

## Office Viewer 编辑器中的跳转

如果右上角显示「Markdown Editor」，页面有完整编辑工具栏，并且安装了 `cweijan.vscode-office`，请在表格编号上双击或 `Ctrl+单击`，macOS 使用 `Cmd+单击`。这些动作由 Office Viewer 接管，与 VSCode 源码编辑器和内置预览的行为分别处理。

索引编号使用纯数字 `1`、`2`。此前的 `#1`、`#2` 会被 Office Viewer 的 Obsidian 功能解析为标签，该扩展会直接忽略标签的打开动作，导致双击和组合键单击都无法跳转。这是链接文字的兼容问题，与目标文件是否存在无关。

如果旧标签页仍显示 `#1`，关闭后重新打开索引，确认编号已变为纯数字。直接打开整个资料库文件夹也可以使用这套链接，无需切换到专用工作区。专用工作区的默认预览配置仅在该工作区中生效。

## 三种查找方式

| 想找什么 | 操作 |
| --- | --- |
| 已知问答编号 | 按 `Ctrl+P`，输入四位编号，如 `0357` 或 `0726`，选择对应 Markdown |
| 按关键词找问题或答复 | 按 `Ctrl+Shift+F`，输入 `电气隔离`、`自定义终端` 等关键词，点击结果进入该条问答 |
| 按赛事或问题分类浏览 | 打开 [分类索引](2027/分类索引/README.md)，选择赛事、制作规范手册、技术评审等类别，再点击问题编号 |

macOS 将上述快捷键中的 `Ctrl` 换为 `Cmd`。文件名摘要取自原问题前段，全文查找请使用全局搜索。搜索结果可展开查看同一条问答中的多处命中。

如果已经打开的索引仍显示 `|`、`[#编号](...)` 等源码，先按 `Ctrl+Shift+V`（macOS `Cmd+Shift+V`）打开预览，再单击编号。这同样适用于直接打开资料库文件夹而未使用专用工作区的情况。普通源码视图中使用「打开链接」动作，默认是 Linux / Windows 的 `Ctrl+单击` 或 macOS 的 `Cmd+单击`，实际组合键以悬停提示为准。

首次启用新的工作区配置后，已经打开的索引标签页可能保留源码编辑器，切到预览或关闭后重新打开即可。需要编辑源文件时，运行命令「查看：重新打开编辑器的方式」，选择「文本编辑器」。全文搜索结果仍可在源码中定位；目录索引与通过预览链接打开的问答使用阅读预览。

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
