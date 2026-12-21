# The plugin format

A plugin is a folder with an `rcode-plugin.json`:

```json
{
  "schema": 1,
  "id": "your-github-name/plugin-name",
  "version": "1.0.0",
  "name": { "en-US": "Reviewer", "zh-CN": "代码审查" },
  "description": { "en-US": "A review skill, and a server that keeps its notes." },
  "license": "MIT",
  "contributes": {
    "themes": ["themes/dark.json"],
    "skills": ["skills/review-change"],
    "mcpServers": [{ "name": "notes", "command": "node", "args": ["${pluginDir}/server.js"] }]
  }
}
```

| Field | |
|---|---|
| `schema` | `1` |
| `id` | `owner/name`: lower-case letters, digits and single `-`. In the marketplace the owner is the GitHub account of the repository. |
| `version` | `1.2.3` or `1.2.3-beta.1`. An update needs a higher one. |
| `name`, `description` | A text, or one a language: `{"en-US": "...", "zh-CN": "..."}`. |
| `license` | Needed for the marketplace. |
| `author`, `homepage` | `homepage` is an `https` address. |
| `rcode` | The oldest RCode it works with, like `0.2.0`. |
| `platforms` | `["macos", "windows", "linux"]`; left out: all. |
| `contributes` | What it brings, below. At least one thing. |

Every path is inside the plugin, with `/` between its parts. Links are not taken. In the marketplace a plugin has at most 500 files and 8 MB, and hidden files (`.git`, `.github`) are left out.

## Themes

`"themes": ["themes/dark.json"]`, each file a theme:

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

- `frame` is behind everything, `card` behind text, `popup` behind menus. `accent_fill` is behind white text (buttons), so keep it dark enough.
- What is left out comes from `base`: `night`, `day`, or any built-in theme (`github-dark`, `one-light`...).
- `syntax`: `text`, `keyword`, `builtin`, `string`, `number`, `comment`, `function`, `decorator`, `property`. Finer ones go in `tokens`: `type`, `escape`, `variable`, `tag`, `attribute`, `heading`, `emphasis`, `strong`, `link`, `inserted`, `deleted`, `warning`.
- `gutter`: two colors (line numbers, the current one). `ansi`: the terminal's sixteen.
- An `id` is one of a kind: the marketplace does not take one another plugin has.

## Languages

`"languages": ["ja.json"]`, the interface in another language:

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

- The ids and their texts are in [RCode's own files](https://github.com/rayelzz/RCode/tree/main/src/ui/lang/locales/en-US). What you leave out shows in `base` (`en-US` or `zh-CN`).
- `{ $n }` is a variable: use the ones the English text has. A choice by number is written `{ $n -> [one] { $n } file *[other] { $n } files }`.
- `plural` says which numbers are which: `other` (one form for all), `one` (1; this is the default), `zero-one` (0 and 1), `slavic` (one, few, many).
- A message that would not show right is left out, the others are used.

## Syntaxes

`"syntaxes": ["syntaxes/gleam.json"]`, highlighting for a language:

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

`"base": "rust"` starts from a language RCode knows, so a file says only what differs. `{"id": "python", "merge": true, "keywords": ["+", "struct"]}` adds to a built-in one. All fields: [langfile.c](https://github.com/rayelzz/RCode/blob/main/src/syntax/langfile.c).

## Skills

`"skills": ["skills/review-change"]`: a folder with a `SKILL.md`, which starts with

```markdown
---
name: review-change
description: Reviews a change for bugs. Use when asked to review.
---
```

Every agent RCode starts can use it. Files next to it (scripts, references) come along.

## MCP servers

`"mcpServers"`: tools for the agents, either a program here or an address:

```json
{ "name": "notes", "command": "node", "args": ["${pluginDir}/server.js"], "env": { "NOTES_DIR": "${HOME}/notes" } }
{ "name": "tracker", "url": "https://mcp.example.com/", "headers": { "Authorization": "Bearer ${TRACKER_TOKEN}" } }
```

- `${pluginDir}` is the plugin's folder, `${NAME}` a variable of the person's login shell. Ask for keys this way; never put one in a file.
- An address is `https`, or this computer (`http://127.0.0.1`, `http://localhost`).
- RCode does not install Node, Python or anything else a program needs. Say in the description what it takes.

## Commands, panels and the program behind them

A plugin can run a program of its own, and with it add commands and panels to RCode. [official/todo](https://github.com/rayelzz/rcode-plugins/tree/main/official/todo) is a small complete one.

```json
"contributes": {
  "commands": [{ "id": "add", "title": { "en-US": "Add to to-do" }, "icon": "list-checks", "selection": true }],
  "panels": [{ "id": "list", "title": { "en-US": "To-do" }, "icon": "list-checks" }]
},
"program": { "command": "node", "args": ["${pluginDir}/main.js"] }
```

| Field | |
|---|---|
| `commands` | Up to 32: `id` (letters, digits, `-`, `_`), `title`, `icon`. It is in the command list (`"palette": false`: not), and also where one of these is `true`: `menu` (the tools menu, the menu bar icon), `composer` (a button beside the message), `selection` (what can be done with a selected text). |
| `panels` | Up to 8: `id`, `title`, `icon`, `place`: `tab` (beside the conversation; the default) or `settings` (a page of the settings). |
| `program` | `command`, `args` and `env` as an MCP server has them. `background`: `true` runs it as long as the plugin is on; otherwise it starts when it is first used and ends five minutes after the last use. `uses`: below. |

The icons' names: [icons.md](https://github.com/rayelzz/rcode-plugins/blob/main/docs/icons.md).

### Speaking to RCode

The program is an [MCP](https://modelcontextprotocol.io) server over its input and output: one JSON-RPC message a line. What it writes to its error output is its log, shown on the plugin's page. In its environment, `RCODE_PLUGIN_DATA` is a folder to keep things in, there over updates; it starts in it. `RCODE_PLUGIN_DIR` is the plugin's own folder and is replaced by an update.

- `initialize`: `capabilities.experimental.rcode` has the interface's `language` (`zh-CN`) and `theme` (`light`, `dark`, `system`). They change with `notifications/rcode/settings`.
- `tools/call`: a command was picked, or a panel's control used; `name` is its id. A text in the answer is shown as a notice, with `isError` as a warning. `_meta` has `rcode/target`: where it was asked from (`window`, `project`, `thread`, `folder`), and `rcode/panel`. A command on a selected text has it in `arguments.text`.
- `resources/read` with `panel://<id>`: what a panel shows, as JSON, below. Say that it changed with `notifications/resources/updated`; after a control of it was used it is read again anyway.
- `tools/list` may give a command `"_meta": {"rcode/shortcut": "⌥⌘T"}`, shown beside it.

What it may ask RCode, as requests with an `id`:

| Method | |
|---|---|
| `rcode/draft` | `text` and `files` (whole paths) put in the message being written, never sent. With the `target` it was given: there; without: the person says where. |
| `rcode/open` | `panel`: opened. |
| `rcode/toast` | `text`, `tone` (`info`, `success`, `danger`): a notice. |
| `sampling/createMessage` | A model asked once, as MCP has it. Needs `"uses": ["ai"]`. `_meta: {"rcode/model": {"provider", "model"}}` is one the person chose with a `model` control; else the one their translations use. |
| `rcode/providers` | The providers set up in RCode with their addresses and keys. Needs `"uses": ["providers"]`. |

`"uses": ["selection"]`: `notifications/rcode/selection` brings the text whenever some is selected in RCode. Without it only the commands on a selection get a text, when they are clicked.

### A panel

```json
{
  "title": "To-do (2)",
  "children": [
    { "type": "input", "id": "text", "placeholder": "What is to be done?", "do": "add", "clear": true },
    { "type": "list", "children": [
      { "type": "item", "title": "Write the docs", "checked": false, "do": "check", "with": { "id": 7 },
        "children": [{ "type": "button", "icon": "trash-2", "title": "Delete", "do": "delete", "with": { "id": 7 } }] }
    ] }
  ]
}
```

RCode draws it with its own controls. `do` is the tool that is called when the control is used, `with` its arguments. What was chosen or typed is added as `value`, the texts of all the panel's inputs as `fields`.

| `type` | |
|---|---|
| `section` | `title`, `children`: a card, best with `row`s in it |
| `row` | `title`, `description`, `children`: a line of settings, its controls at the right |
| `line` | `children`: side by side |
| `list` | `children`: `item`s. A long one is fine |
| `item` | `title`, `detail`, `icon`, `checked` (a tick box), `do`, `children`: buttons at its right |
| `text` | `text`, `tone` (`muted`, `accent`, `success`, `warning`, `danger`), `style` (`title`, `mono`) |
| `markdown`, `note` | `text` |
| `empty` | `icon`, `title`, `text`: shown while there is nothing yet |
| `input` | `id`, `value`, `placeholder`, `lines`, `clear` (emptied once used). Enter or leaving it calls `do` |
| `select` | `value`, `options`: `{"value", "title", "icon", "disabled"}`, `{"label"}` or `{"divider": true}`. `multiple`: each option has `checked` |
| `switch` | `value` |
| `button` | `title`, `icon`, `style` (`primary`, `link`, `danger`), `confirm`: asked first |
| `model` | `of` (`text`, `speech`, `translation`), `provider`, `model`, `options` before RCode's own: the person's providers and models |
| `shortcut` | `value`, like `tap:cmd+alt+t`: keys taken down by RCode. The program listens for them itself |
| `progress` | `value`, 0 to 1 |
| `divider` | |

Any control can be `disabled`. A panel has at most 512 KB and 5000 parts. A `type` RCode does not know is left out.

## What a plugin may do

RCode works this out from the files and shows it before installing:

| Shown as | Because of |
|---|---|
| Gives a skill to every agent | `skills` |
| Its skills hold files that can be run | Scripts next to a `SKILL.md` |
| Runs a command on this computer | `program`, or `mcpServers` with `command`; the whole command line is shown |
| Keeps running in the background | `program` with `background` |
| Asks the models set up in RCode | `uses`: `ai` |
| Reads the providers and their keys | `uses`: `providers` |
| Is told the text selected in RCode | `uses`: `selection` |
| Sends agents' requests to a host | `mcpServers` with `url` |

A program runs with the same access as any program the person starts: RCode does not limit what files it reads. An update that wants more than was agreed to is asked about again; other updates go in on their own.
