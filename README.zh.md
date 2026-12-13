<p align="right"><a href="README.md">English</a> · <b>中文</b></p>

<p align="center">
  <img src="docs/hero.png" alt="" width="180">
</p>

# FIRE Toad · FIRE蛙

**你的钱，一页看完。给在加拿大追求财务自由的人。**

**[打开在线 demo →](https://firetoad.app/dashboard.html)** 数据属于一位虚构用户，无需安装。

每月把银行对账单放进一个文件夹。FIRE蛙逐份核对对账单是否对平，为每笔消费归类，再重新生成一个页面：
花了多少、有多少资产、距离 FIRE 还有多远。支持加元、TFSA / RRSP / FHSA、CPP 和 OAS。不登录银行，
没有服务器，无需注册账号：所有数据只保存在你的电脑上。

![Home 页](docs/screens/home.png)

## 开始使用

**Mac 应用**：[下载](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad.dmg)
（[Intel 芯片的 Mac](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Intel.dmg)），
打开后按屏幕提示操作。安装问题见[安装说明](docs/zh/install.md)。

**Windows 应用**：[下载](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Setup.exe)，
打开后按屏幕提示操作。安装程序还没有签名，Windows 会提醒一次，怎么点过去见 [Windows 安装说明](docs/zh/install-windows.md)。

**Claude Code**：适用于应用无法读取的对账单、境外账户，或想用对话提问的情况。下载这个文件夹，在
Claude 桌面应用的 Code 标签页中选择它，把上个月的对账单放进 `inbox/`，然后说 **"set this up"**。

此后每月在应用中导入新的对账单，或说 **"更新看板"**。两种方式运行同一套代码、同一套检查。支持哪些银行和券商、
各自如何下载，见[支持的银行和券商](docs/zh/banks.md)。

## 为什么值得信任

- **数据只在你的文件夹里**：普通的 CSV、JSON 和一个 HTML 页面。请自行备份，别处没有副本。
- **每份对账单必须先对平才会收录。** 对不上的数字不予显示，页面会说明缺少什么，不做推测。
- **有三项功能会连接互联网**，每项在设置里都有单独的开关：自动安装新版本、匿名使用统计、AI 辅助。此外，
  FIRE蛙会获取公开的市场数据（汇率和基金价格），其中不含任何关于你的信息。各自发送什么，见[隐私与条款](PRIVACY.zh.md)。
- **开源**（MIT），由一个人开发，每月用于自己的真实对账单。反馈问题见 [CONTRIBUTING.md](CONTRIBUTING.md)，
  隐私问题见 [SECURITY.md](SECURITY.md)。

## 更多

- **[工作原理](docs/zh/how-it-works.md)**：每一页、每月流程、文件夹结构，以及保证数字可信的检查器。
<!-- LINT:FAULTS n=90 -->
  selftest 埋下 90 个问题，证明检查器仍能发现它们。
- **[发布路线图](RELEASE-ROADMAP.md)** 和 **[更新记录](CHANGELOG.md)**。

<!-- LINT:NAV main=13/4 minwidth=800 -->
页面共 13 页、4 个侧栏分组 ——
Home · Get started · Set a goal · Stay on track · After FIRE · Glossary · Settings
—— 仅桌面端，至少 800px 宽。

MIT 许可：见 [`LICENSE`](LICENSE)。
