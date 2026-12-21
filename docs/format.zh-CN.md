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

## 权限

RCode 根据文件内容判断插件能做什么，安装前会列出来：

| 显示 | 原因 |
|---|---|
| 把技能交给所有 Agent | 有 `skills` |
| 技能里有可以运行的文件 | `SKILL.md` 旁边有脚本 |
| 在本机运行某条命令 | `mcpServers` 里有 `command`，会显示完整命令 |
| 把 Agent 的请求发送到某个地址 | `mcpServers` 里有 `url` |

插件里的程序和你自己运行的程序权限相同，RCode 不限制它读写哪些文件。新版本要做更多事情时会再次询问，否则自动更新。
