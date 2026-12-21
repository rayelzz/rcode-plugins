# RCode plugins

[简体中文](README.zh-CN.md)

The marketplace of [RCode](https://github.com/rayelzz/RCode). Open **Settings > Plugins** in RCode to install, update and remove what is listed here.

A plugin can bring themes, interface languages, syntax highlighting, skills and MCP servers, and add commands and panels to RCode with a program of its own. RCode shows what each one can do before it is installed.

## Make one

In RCode, choose **Settings > Plugins > Add > New Plugin**. You get a folder with a theme to start from, and saved changes show at once. The [plugin format](docs/format.md) has an example of every kind.

Or install **Plugin Maker** from the marketplace and ask your agent for what you want.

## List yours

1. Put the plugin in a public GitHub repository. Its `id` starts with the name of the account that has the repository: `you/your-plugin`.
2. Check it: `python3 tools/market.py check <folder>`
3. [Open a submission](https://github.com/rayelzz/rcode-plugins/issues/new?template=submit.yml) with its address.

| Your plugin brings | Listed |
|---|---|
| Only themes and syntax highlighting, from your own account | As soon as the checks pass |
| Anything else | After a person has looked at it |

A new version goes the same way: raise `version` and open a submission. RCode updates it for everyone who has it, and asks them first when it wants to do more than before.

To take a plugin down, or to report one, open an [issue](https://github.com/rayelzz/rcode-plugins/issues/new).

## How it is kept safe

- A listing is one commit of your repository, packed here once. A later push changes nothing until it is submitted.
- The list and each package's SHA-256 are signed. RCode checks both with the key it carries ([market.pub](market.pub)), and refuses an older list.
- Your files are only read here, never run. The step that signs does not touch them.
- RCode works out what a plugin can do from its files, and refuses a package that can do more than the list says.
- A program in a plugin runs with the same access as any program you start. Install those only from people you trust.

## In this repository

| | |
|---|---|
| `plugins/<owner>/<name>.json` | What is listed: a repository and a commit. For RCode's own programs, such as the toolbox: a package on RCode's releases page and its SHA-256 |
| `official/` | RCode's own plugins |
| `tools/market.py` | The checks, the packages, the index |
| `market` branch | What RCode downloads. Made by a workflow |

The tools are under [Apache-2.0](LICENSE). Each plugin has its own license.
