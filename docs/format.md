# The plugin format

[简体中文](format.zh-CN.md)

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

## What a plugin may do

RCode works this out from the files and shows it before installing:

| Shown as | Because of |
|---|---|
| Gives a skill to every agent | `skills` |
| Its skills hold files that can be run | Scripts next to a `SKILL.md` |
| Runs a command on this computer | `mcpServers` with `command`; the whole command line is shown |
| Sends agents' requests to a host | `mcpServers` with `url` |

A program runs with the same access as any program the person starts: RCode does not limit what files it reads. An update that wants more than was agreed to is asked about again; other updates go in on their own.
