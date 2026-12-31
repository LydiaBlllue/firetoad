<p align="right"><a href="README.md">English</a> · <b>中文</b></p>

<p align="center">
  <img src="docs/hero.png" alt="" width="180">
</p>

# FIRE Toad · FIRE蛙

**离财务自由，还有几年？FIRE蛙用你的银行对账单，在你的 Mac 上免费算出来。**

**[看在线演示 →](https://firetoad.app/dashboard.html)** 数据属于一位虚构用户，无需安装。

每月把银行对账单放进一个文件夹。FIRE蛙逐份核对对账单是否对平，为每笔消费归类，再重新生成一个页面：
花了多少、有多少资产、距离 FIRE 还有多远。支持加元、TFSA / RRSP / FHSA、CPP 和 OAS。不登录银行，
没有服务器，无需注册账号：所有数据只保存在你的电脑上。

![Home 页](docs/screens/home.png)

## 开始使用

**Mac 应用**：[下载](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad.dmg)
（[Intel 芯片的 Mac](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Intel.dmg)），
打开后按屏幕提示操作。安装问题见[安装说明](docs/zh/install.md)。

**Claude Code**：适用于 app 无法读取的对账单、境外账户，或想用对话提问的情况，见[用 Claude 打开你的 FIRE蛙](docs/zh/with-claude.md)。

此后每月在 app 中导入新的对账单，或说 **"更新看板"**。两种方式运行同一套代码、同一套检查。支持哪些银行和券商、
各自如何下载，见[支持的银行和券商](docs/zh/banks.md)。

## 为什么值得信任

- **数据只在你的文件夹里**：普通的 CSV、JSON 和一个 HTML 页面。请自行备份，别处没有副本。
- **每份对账单必须先对平才会收录。** 对不上的数字不予显示，页面会说明缺少什么，不做推测。
- **FIRE蛙不会把你的财务数据发给任何人。** 只有一种情况例外：你自己开了 AI 辅助，而且用的是网上的 AI。这时商户名字会发给它。
  如果 AI 装在你自己的电脑上，就什么都不会发出去。[隐私与条款](PRIVACY.zh.md)
- **开源**（MIT），由一个人开发，每月用于自己的真实对账单。反馈问题见 [CONTRIBUTING.md](CONTRIBUTING.md)，
  隐私问题见 [SECURITY.md](SECURITY.md)。

## 更多

- **[工作原理](docs/zh/how-it-works.md)**：每一页、每月流程、文件夹结构，以及保证数字可信的检查器。
- **[发布路线图](RELEASE-ROADMAP.md)** 和 **[更新记录](CHANGELOG.md)**。
