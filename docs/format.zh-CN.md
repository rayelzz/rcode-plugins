# 插件格式

[English](format.md)

插件就是一个带 `rcode-plugin.json` 的文件夹：

```json
{
  "schema": 1,
  "id": "你的-github-账号/插件名",
  "version": "1.0.0",
  "name": { "en-US": "Reviewer", "zh-CN": "代码审查" },
  "description": { "zh-CN": "审查代码的技能，以及保存审查记录的工具。" },
  "license": "MIT",
  "contributes": {
    "themes": ["themes/dark.json"],
    "skills": ["skills/review-change"],
    "mcpServers": [{ "name": "notes", "command": "node", "args": ["${pluginDir}/server.js"] }]
  }
}
```

| 字段 | 说明 |
|---|---|
| `schema` | 固定为 `1` |
| `id` | `所有者/名字`，只用小写字母、数字和单个 `-`。上架时，所有者必须是仓库所在的 GitHub 账号 |
| `version` | `1.2.3` 或 `1.2.3-beta.1`，更新时要比上一版高 |
| `name`、`description` | 一段文字，或者按语言写：`{"en-US": "...", "zh-CN": "..."}` |
| `license` | 上架必填 |
| `author`、`homepage` | `homepage` 必须是 `https` 地址 |
| `rcode` | 需要的最低 RCode 版本，如 `0.2.0` |
| `platforms` | `["macos", "windows", "linux"]`，不写表示都支持 |
| `contributes` | 插件带来的内容，见下文，至少一项 |

所有路径都在插件文件夹内，用 `/` 分隔，不接受链接文件。上架的插件最多 500 个文件、8 MB，隐藏文件（`.git`、`.github`）不会打包。

## 主题

`"themes": ["themes/dark.json"]`，每个文件一款主题：

```json
{
  "id": "nightfall",
  "name": "Nightfall",
  "dark": true,
  "base": "night",
  "frame": "#15171C", "card": "#1B1E24", "popup": "#23272F",
  "text": "#D4D8DF", "text_muted": "#9AA1AC", "text_dim": "#6B7280",
  "accent": "#7AA2F7", "accent_fill": "#3D6FC4", "selection": "#2F3A52",
  "error": "#F7768E", "warning": "#E0AF68",
  "git": { "modified": "#E0AF68", "added": "#9ECE6A", "deleted": "#F7768E", "conflict": "#BB9AF7" },
  "syntax": { "keyword": "#BB9AF7", "string": "#9ECE6A", "comment": "#6B7280" }
}
```

- `frame` 是最底层的背景，`card` 是正文背景，`popup` 是菜单背景。`accent_fill` 上面是白字（按钮），颜色要够深。
- 没写的颜色取自 `base`：`night`、`day`，或任意内置主题（`github-dark`、`one-light` 等）。
- `syntax` 可以写 `text`、`keyword`、`builtin`、`string`、`number`、`comment`、`function`、`decorator`、`property`。更细的写在 `tokens`：`type`、`escape`、`variable`、`tag`、`attribute`、`heading`、`emphasis`、`strong`、`link`、`inserted`、`deleted`、`warning`。
- `gutter` 是两个颜色（行号、当前行号），`ansi` 是终端的 16 色。
- `id` 不能和市场里其他插件的主题重复。

## 语言

`"languages": ["ja.json"]`，把界面换成另一种语言：

```json
{
  "tag": "ja-JP",
  "name": "日本語",
  "base": "en-US",
  "plural": "other",
  "messages": {
    "common-cancel": "キャンセル",
    "picker-files": "{ $n } 個のファイル"
  }
}
```

- 所有条目和原文在 [RCode 的文案文件](https://github.com/rayelzz/RCode/tree/main/src/ui/lang/locales/en-US)里。没翻译的条目显示 `base` 的文字（`en-US` 或 `zh-CN`）。
- `{ $n }` 是变量，只能用英文原文里有的。按数量选择写成 `{ $n -> [one] { $n } file *[other] { $n } files }`。
- `plural` 决定数量怎么分：`other`（只有一种）、`one`（1 单独一种，默认）、`zero-one`（0 和 1 一种）、`slavic`（one、few、many）。
- 写错的条目会跳过，不影响其他条目。

## 语法高亮

`"syntaxes": ["syntaxes/gleam.json"]`：

```json
{
  "id": "gleam",
  "name": "Gleam",
  "extensions": ["gleam"],
  "line_comments": ["//"],
  "block_comments": [["/*", "*/"]],
  "double_quote_string": true,
  "keywords": ["let", "fn", "pub", "case", "import"]
}
```

写上 `"base": "rust"` 可以从 RCode 已有的语言开始，只写不同的部分。`{"id": "python", "merge": true, "keywords": ["+", "struct"]}` 是在内置语言上追加。全部字段见 [langfile.c](https://github.com/rayelzz/RCode/blob/main/src/syntax/langfile.c)。

## 技能

`"skills": ["skills/review-change"]`，文件夹里要有 `SKILL.md`，开头是：

```markdown
---
name: review-change
description: 检查一次改动有没有问题。需要审查代码时使用。
---
```

RCode 启动的所有 Agent 都能用它，同一文件夹里的脚本和资料会一起带上。

## MCP 服务

`"mcpServers"` 给 Agent 提供工具，可以是本机程序，也可以是网址：

```json
{ "name": "notes", "command": "node", "args": ["${pluginDir}/server.js"], "env": { "NOTES_DIR": "${HOME}/notes" } }
{ "name": "tracker", "url": "https://mcp.example.com/", "headers": { "Authorization": "Bearer ${TRACKER_TOKEN}" } }
```

- `${pluginDir}` 是插件所在的文件夹，`${NAME}` 是用户登录 shell 里的变量。密钥用这种方式读取，不要写进文件。
- 网址必须是 `https`，本机地址（`http://127.0.0.1`、`http://localhost`）除外。
- RCode 不会安装 Node、Python 或其他运行环境，需要什么请写在说明里。

## 命令、面板和背后的程序

插件可以运行自己的程序，并通过它给 RCode 加命令和面板。[official/todo](../official/todo) 是一个完整的小例子。

```json
"contributes": {
  "commands": [{ "id": "add", "title": { "zh-CN": "加入待办" }, "icon": "list-checks", "selection": true }],
  "panels": [{ "id": "list", "title": { "zh-CN": "待办" }, "icon": "list-checks" }]
},
"program": { "command": "node", "args": ["${pluginDir}/main.js"] }
```

| 字段 | |
|---|---|
| `commands` | 最多 32 个，每个有 `id`（字母、数字、`-`、`_`）、`title`、`icon`。默认出现在命令面板（`"palette": false` 则不出现）。下面哪项写 `true` 就也出现在哪里：`menu`（工具菜单和菜单栏图标）、`composer`（输入框旁的按钮）、`selection`（选中文字后的操作）。 |
| `panels` | 最多 8 个，每个有 `id`、`title`、`icon`、`place`。`place` 是 `tab`（在会话旁边，默认）或 `settings`（设置里的一页）。 |
| `program` | `command`、`args`、`env` 的写法和 MCP 服务一样。`background` 写 `true` 时，只要插件开着就一直运行；否则第一次用到时启动，最后一次使用五分钟后结束。`uses` 见下文。 |

图标名见 [icons.md](icons.md)。

### 和 RCode 通信

程序是一个 [MCP](https://modelcontextprotocol.io) 服务，用标准输入和输出通信，每行一条 JSON-RPC 消息。写到标准错误的内容是日志，在插件详情里可以看到。环境变量 `RCODE_PLUGIN_DATA` 是保存数据的文件夹，更新后还在，程序也从这里启动；`RCODE_PLUGIN_DIR` 是插件自己的文件夹，更新时会被替换。

- `initialize`：`capabilities.experimental.rcode` 里有界面的 `language`（如 `zh-CN`）和 `theme`（`light`、`dark`、`system`），变化时发送 `notifications/rcode/settings`。
- `tools/call`：用户点了命令，或用了面板里的控件，`name` 就是对应的 id。返回的文字会显示成提示，带 `isError` 时显示成警告。`_meta` 里有 `rcode/target`（从哪里点的：`window`、`project`、`thread`、`folder`）和 `rcode/panel`。对选中文字执行的命令，文字在 `arguments.text` 里。
- `resources/read` 读取 `panel://<id>`：返回面板内容的 JSON，见下文。内容变了就发 `notifications/resources/updated`。用过面板里的控件后，RCode 会自动重新读取。
- `tools/list` 可以给命令加上 `"_meta": {"rcode/shortcut": "⌥⌘T"}`，会显示在命令旁边。

程序可以向 RCode 请求（带 `id`）：

| 方法 | |
|---|---|
| `rcode/draft` | 把 `text` 和 `files`（完整路径）放进正在写的消息，不会发送。带上收到的 `target` 就放到那里，不带则由用户选择。 |
| `rcode/open` | 打开 `panel`。 |
| `rcode/toast` | 显示一条提示：`text`、`tone`（`info`、`success`、`danger`）。 |
| `sampling/createMessage` | 问一次模型，写法同 MCP，需要 `"uses": ["ai"]`。`_meta: {"rcode/model": {"provider", "model"}}` 指定用户在 `model` 控件里选的模型，不写则用翻译所用的模型。 |
| `rcode/providers` | RCode 里设置的供应商，包括地址和密钥，需要 `"uses": ["providers"]`。 |

写了 `"uses": ["selection"]`，用户在 RCode 里每次选中文字都会收到 `notifications/rcode/selection`。不写的话，只有用户点了针对选中文字的命令时才会拿到文字。

### 面板

```json
{
  "title": "待办 (2)",
  "children": [
    { "type": "input", "id": "text", "placeholder": "要做什么？", "do": "add", "clear": true },
    { "type": "list", "children": [
      { "type": "item", "title": "写文档", "checked": false, "do": "check", "with": { "id": 7 },
        "children": [{ "type": "button", "icon": "trash-2", "title": "删除", "do": "delete", "with": { "id": 7 } }] }
    ] }
  ]
}
```

RCode 用自己的控件来画。`do` 是使用控件时调用的工具，`with` 是参数。选中或输入的内容会放在 `value` 里，面板里所有输入框的文字放在 `fields` 里。

| `type` | |
|---|---|
| `section` | `title`、`children`：一张卡片，里面适合放 `row` |
| `row` | `title`、`description`、`children`：一行设置，控件在右边 |
| `line` | `children`：并排放 |
| `list` | `children`：一组 `item`，可以很长 |
| `item` | `title`、`detail`、`icon`、`checked`（勾选框）、`do`、`children`（右边的按钮） |
| `text` | `text`、`tone`（`muted`、`accent`、`success`、`warning`、`danger`）、`style`（`title`、`mono`） |
| `markdown`、`note` | `text` |
| `empty` | `icon`、`title`、`text`：还没有内容时显示 |
| `input` | `id`、`value`、`placeholder`、`lines`、`clear`（用完清空）。按回车或离开时调用 `do` |
| `select` | `value`、`options`：`{"value", "title", "icon", "disabled"}`、`{"label"}` 或 `{"divider": true}`。写了 `multiple` 时每个选项有自己的 `checked` |
| `switch` | `value` |
| `button` | `title`、`icon`、`style`（`primary`、`link`、`danger`）、`confirm`（先问一句） |
| `model` | `of`（`text`、`speech`、`translation`）、`provider`、`model`，`options` 排在前面：选择用户的供应商和模型 |
| `shortcut` | `value`，如 `tap:cmd+alt+t`：由 RCode 录入按键，程序自己监听 |
| `progress` | `value`，0 到 1 |
| `divider` | |

任何控件都可以 `disabled`。一个面板最多 512 KB、5000 个部分。RCode 不认识的 `type` 会被忽略。

## 权限

RCode 根据文件内容判断插件能做什么，安装前会列出来：

| 显示 | 原因 |
|---|---|
| 把技能交给所有 Agent | 有 `skills` |
| 技能里有可以运行的文件 | `SKILL.md` 旁边有脚本 |
| 在本机运行某条命令 | 有 `program`，或 `mcpServers` 里有 `command`，会显示完整命令 |
| 在后台一直运行 | `program` 里有 `background` |
| 使用你设置的模型 | `uses` 里有 `ai` |
| 读取供应商和密钥 | `uses` 里有 `providers` |
| 得到你在 RCode 里选中的文字 | `uses` 里有 `selection` |
| 把 Agent 的请求发送到某个地址 | `mcpServers` 里有 `url` |

插件里的程序和你自己运行的程序权限相同，RCode 不限制它读写哪些文件。新版本要做更多事情时会再次询问，否则自动更新。
