# RCode 插件

[English](README.md)

这里是 [RCode](https://github.com/rayelzz/RCode) 的插件市场。在 RCode 的**设置 > 插件**里可以安装、更新和卸载这里的插件。

插件可以带来主题、界面语言、语法高亮、技能、MCP 服务，也可以用自己的程序给 RCode 加命令和面板。安装前，RCode 会列出它能做什么。

## 自己做一个

在 RCode 里选择**设置 > 插件 > 添加 > 新建插件**，会得到一个带主题样例的文件夹，改完保存就能看到效果。每种内容的写法见[插件格式](docs/format.zh-CN.md)。

也可以先从市场安装**插件制作**，再直接告诉 Agent 你想要什么。

## 上架

1. 把插件放进公开的 GitHub 仓库。`id` 要以仓库所在的账号开头：`你的账号/插件名`。
2. 先检查一遍：`python3 tools/market.py check <文件夹>`
3. [提交上架](https://github.com/rayelzz/rcode-plugins/issues/new?template=submit.yml)，填上插件地址。

| 插件内容 | 上架方式 |
|---|---|
| 只有主题和语法高亮，由本人账号提交 | 检查通过后自动上架 |
| 包含其他内容 | 人工看过后上架 |

更新也是同样的步骤：提高 `version`，再提交一次。RCode 会给已安装的人自动更新；如果新版本要做更多事情，会先询问。

需要下架或举报插件，请提 [issue](https://github.com/rayelzz/rcode-plugins/issues/new)。

## 安全

- 上架的是你仓库里的某一次提交，打包后就固定了。之后再推送代码，不重新提交就不会有变化。
- 目录和每个安装包的 SHA-256 都有签名。RCode 用自带的公钥（[market.pub](market.pub)）校验，也不接受旧目录。
- 这里只读取你的文件，不会运行。签名的步骤不接触插件文件。
- RCode 根据文件内容判断插件能做什么，安装包超出目录登记的范围就拒绝安装。
- 插件里的程序和你自己运行的程序权限相同，请只安装信任的人做的插件。

## 仓库内容

| | |
|---|---|
| `plugins/<所有者>/<名字>.json` | 已上架的插件：仓库和提交。RCode 自己的程序（如工具箱）写的是 RCode 发行页上的安装包和 SHA-256 |
| `official/` | RCode 官方插件 |
| `tools/market.py` | 检查、打包和生成目录 |
| `market` 分支 | RCode 下载的内容，由工作流生成 |

工具代码使用 [Apache-2.0](LICENSE) 许可，每个插件有自己的许可。
