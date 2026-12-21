---
name: rcode-plugin
description: Writes plugins for RCode (themes, interface languages, syntax highlighting, skills, MCP servers, commands and panels). Use when asked to make, change, fix or publish an RCode plugin, theme or language pack.
---

# Writing an RCode plugin

A plugin is a folder with an `rcode-plugin.json`. The whole format, with every field and an example of each kind, is in
[format.md](format.md) next to this file. Read the part for the kind you are making before you write it.

## Steps

1. Find out what the person wants, and which kind it is:
   - colors: a theme
   - the interface in another language: a language
   - highlighting for a file type: a syntax
   - telling agents how to do something: a skill
   - giving agents a new tool: an MCP server
   - a command, a button or a panel in RCode itself: a program
2. Work in the plugin's folder. In RCode, Settings > Plugins > Add > New Plugin makes one and uses it where it is, and
   "Add from a Folder" does the same for one that exists. A saved change then takes effect at once. If you are already in a
   folder with an `rcode-plugin.json`, use that one.
3. Write the files, then check them (below).
4. Say what you made, and what the person will see: which theme to pick, which language is in the list now.

## Rules

- `id` is `owner/name` in lower case. For a plugin that stays on this computer `local/name` is right.
- Paths are inside the plugin. No links, no `..`, no names Windows cannot have.
- Raise `version` with each change that is published.
- Never write a key or a token into a file. `${NAME}` in an MCP server's `env` or `headers` reads it from the person's shell.
- An MCP server's command has to be there already. RCode installs nothing. Prefer what the person has (`which node`), and
  commit what the program needs instead of fetching it at start.
- A program (commands and panels) speaks MCP over stdin and stdout. Answer every request, write nothing else to stdout, and put
  what goes wrong on stderr: that is its log in RCode. Keep things only in `RCODE_PLUGIN_DATA`. Say `uses` only for what it
  really asks for. Give its texts in the language it is told, English when it has no other.
- Do only what was asked. A theme needs no server, a skill needs no script unless one saves real work: each program is one
  more thing the person has to agree to.

## Colors that read well

- Text on `card` and on `frame`: a contrast of 4.5 or more. `text_muted` 3 or more.
- `accent_fill` is behind white text: 4.5 against `#FFFFFF`.
- Set `base` to `night` or `day` and change only what differs. Give `git` and `syntax` colors when the accents would clash.
- Make a dark and a light one when the person did not say which: RCode switches with the system.

## Checking

Read each `.json` file back with a JSON parser. RCode shows what is wrong with a plugin in Settings > Plugins, under its name.

For the marketplace, the same checks it runs:

    git clone --depth 1 https://github.com/rayelzz/rcode-plugins /tmp/rcode-plugins
    python3 /tmp/rcode-plugins/tools/market.py check <folder>

A program can be tried without RCode: start it with `RCODE_PLUGIN_DATA` set to an empty folder, write an `initialize`, a
`resources/read` of each panel and a `tools/call` of each command to it, one JSON message a line, and read the answers. In RCode
its page in Settings > Plugins says whether it runs, and has its log.

## Publishing

Only when the person asks. The plugin has to be in a public GitHub repository of the account its `id` starts with. Then open
https://github.com/rayelzz/rcode-plugins/issues/new?template=submit.yml and give the folder's address. Themes and syntaxes are
listed at once, the others after a person has looked at them.
