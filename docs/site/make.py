#!/usr/bin/env python3
"""Build the live demo's site: the front page in English and Chinese, beside the demo itself.

    python3 docs/site/make.py OUT --base https://<owner>.github.io/<repo>

writes OUT/index.html, OUT/zh/index.html, the pages of "FIRE questions" (docs/site/path.py) under
OUT/path/ and OUT/zh/path/, OUT/sitemap.xml and copies the demo
(dashboards/finance_dashboard.html → OUT/dashboard.html), the logo and docs/screens/ beside them.
When the site is the whole domain (a custom domain, no /<repo>/ path) it also writes
OUT/robots.txt naming the sitemap and OUT/llms.txt (the site described for an AI that answers
questions); under a path it writes neither, because both are read only at the domain's root.
The Pages workflow runs it; run it locally to look at the site before a release.

The front page is the page a search finds, so everything on it is plain HTML, never written by a
script. One layout, two tables of words: the two languages say the same things in the same order.
The screenshots are the demo user's, retaken at every release by tools/demo.py (the panel's from
the app itself, on a copy of the demo set one month back). Facts only: nothing here that the tool does not do today — no phone app, no
bank connection, no Windows download.
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
GH = "https://github.com/lydiablllue/firetoad"
TELL = "hello@firetoad.app"     # "Contact us": forwarded by the registrar to the maintainer (2026-11-28)
# Every Release carries the dmg twice: FIRE-Toad-X.Y.Z.dmg and FIRE-Toad.dmg, the same bytes under a
# name that never changes (since 1.0.7), so the button downloads the newest one directly.
DOWNLOAD = GH + "/releases/latest/download/FIRE-Toad.dmg"
DOWNLOAD_INTEL = GH + "/releases/latest/download/FIRE-Toad-Intel.dmg"   # from 1.0.9 on
# Visits are counted, on the site only (2026-11-25, the maintainer): GoatCounter, no cookies and nothing
# that tells one visitor from another, so no consent banner. The app and its demo page count
# nothing; a click on Download or on the demo is counted here, as an event. Empty turns it off.
COUNTER = "firetoad"


# "Your Mac" (2026-12-06): which chip this Mac has, where the browser can say. Chrome and Edge say
# it outright (userAgentData's architecture: "arm" or "x86"; their user-agent line says "Intel Mac
# OS X" on every Mac, so it is never read). Firefox names the graphics chip: "Apple M…" is Apple
# silicon, Intel, AMD or NVIDIA graphics is an Intel Mac. Safari says "Apple GPU" on both, and
# anything else unclear leaves the page as it was built. Only a Mac without a touch screen: an
# iPad also calls itself "MacIntel".
MINE_JS = """addEventListener('DOMContentLoaded', async () => {
  if (navigator.platform !== 'MacIntel' || navigator.maxTouchPoints > 1 || !document.querySelector('.dl')) return;
  let chip = null;
  try {
    const d = navigator.userAgentData;
    if (d && d.getHighEntropyValues) {
      const a = (await d.getHighEntropyValues(['architecture'])).architecture;
      chip = a === 'arm' ? 'arm' : a === 'x86' ? 'x86' : null;
    } else {
      const gl = document.createElement('canvas').getContext('webgl'), x = gl && gl.getExtension('WEBGL_debug_renderer_info');
      const r = x ? String(gl.getParameter(x.UNMASKED_RENDERER_WEBGL)) : '';
      chip = /Apple M\\d/.test(r) ? 'arm' : /Intel|AMD|Radeon|NVIDIA|GeForce/i.test(r) ? 'x86' : null;
    }
  } catch (err) {}
  if (!chip) return;
  document.querySelectorAll('.dl a[data-chip]').forEach(a => {
    const me = a.dataset.chip === chip, tag = a.querySelector('.mine');
    a.classList.toggle('primary', me); a.classList.toggle('secondary', !me);
    if (me) { tag.hidden = false; a.setAttribute('aria-label', a.getAttribute('aria-label') + ' (' + tag.textContent + ')'); }
  });
});"""


def counter_tag():
    return (f'<script data-goatcounter="https://{COUNTER}.goatcounter.com/count" async '
            f'src="https://gc.zgo.at/count.js"></script>') if COUNTER else ""

# The demo's person is the one tools/demo.py invents; the page names her from there.
sys.path.insert(0, os.path.join(REPO, "tools"))
from demo import P as DEMO  # noqa: E402
sys.path.insert(0, HERE)
import path as road  # noqa: E402  "FIRE questions": one page a question, and an index
import privacy  # noqa: E402  隐私与条款 / Privacy & Terms, drawn from PRIVACY.md and PRIVACY.zh.md
CITY_ZH = {"Ottawa": "渥太华", "Toronto": "多伦多", "Vancouver": "温哥华", "Montreal": "蒙特利尔", "Calgary": "卡尔加里"}

EN = dict(
    lang="en", path="", other="zh/", other_name="中文", other_lang="zh",
    title="FIRE Toad — Free FIRE tracker for Canada, no bank login",
    desc=("Free, open-source Mac app for Canadians: how many years until financial independence, worked "
          "out from your own RBC, BMO or other bank statements. No bank login, no account."),
    name="FIRE Toad",
    nav=[("#setup", "Setting up"), ("#banks", "Banks"), ("path/", "FIRE questions"), ("#faq", "FAQ")],
    h1="How many years until work is optional?",
    lede=("FIRE Toad is a Mac app. It reads your bank statements and tells you how many years until financial "
          "independence. No bank login."),
    demo="Try the live demo", get="Free download for Mac",
    download=("Apple silicon", "macOS 11 or later"), download_intel=("Intel", "macOS 10.15 or later"),
    mine="Your Mac",
    mac=("Which Mac do I have?", "Open the Apple menu, then About This Mac. A line that says Chip means "
         "Apple silicon. A line that says Processor means Intel."),
    phone=("For now, FIRE Toad is a download for Mac only.", "There is no phone or Windows version. "
           "The live demo opens in any computer's browser; on a phone it is too narrow and scrolls sideways.",
           "Send yourself the link", "Link copied", "Open the demo anyway",
           "Paste it into a message or an email to yourself, then open it on your Mac."),
    hero_img="crop-fire.png", hero_full="fire.png", hero_video="hero-fire.mp4", video=("Pause the video", "Play the video"), hero_alt="The FIRE page: how many years to financial independence, and what investing more each month changes",
    points=[("Years, not just a budget.", "Worked out from what you really invest, with your TFSA, RRSP, FHSA, "
             "CPP and OAS counted."),
            ("No bank login.", "You download your statements and the app reads them on your computer. "
                               "There's no account to create."),
            ("AI assist, if you want it.", "It's off until you turn it on. Then only shop names are sent, "
             "and you still choose the category.")],
    setup_lab="The first time", setup_h="Set up in 20–30 minutes", setup_img="setup",
    setup=[("Enter your details", "Start with your name. The year you were born is optional.",
            "In the app: the first screen, with a name and a year of birth typed in"),
           ("Bring 1–3 months", "Download your last one to three months of statements and drop them in. "
            "The app drafts your accounts from them.",
            "In the app: the files dropped in, and three accounts drafted from them"),
           ("Check what it filled in", "The app fills in the rest from your files. Change only what's wrong.",
            "In the app: each account filled in, with its balance and what it is for"),
           ("Build your page", "Press Build it, then categorize the shops it couldn't place.",
            "In the app: everything you set, checked once before the page is built")],
    how_lab="A month with the app", how_h="Once a month, three things to do",
    steps=[("Get your files", "Download last month's statements from your bank. The app tells you which are still missing.",
            "In the app: each account and what is still needed, and the files in the folder"),
           ("Import", "Drag them in and press Import. They are read on your Mac, and nothing is uploaded.",
            "In the app: what the import will add, before anything is written"),
           ("Categorize", "Answer what only you know, like which category a new shop belongs in. Some months "
                          "there's nothing to ask.",
            "In the app: one question at a time, here an e-Transfer with no sender")],
    then_h="Then", then_p="Your page updates with the new month: what you spent, and where your net worth moved.",
    then_alt="In the app: what changed, with the net worth before and after",
    panel="panel",
    ai_lab="AI assist — optional", ai_h="A shop it doesn't know? AI suggests, you choose.",
    ai=[("Suggests, never decides", "A shop the app has never seen comes with a suggested category, marked as "
         "AI assist's. You still tap the answer.",
         "ai-card.png", "A card in the panel: AI assist's suggestion is the first button"),
        ("Your AI, and you see what it got", "Use Claude, ChatGPT, DeepSeek, or Ollama on your Mac. Only shop names "
         "go out, never an amount, a date or an account. Settings lists every name sent.",
         "ai-settings.png", "Settings, AI assist: the service, the key, how often it was asked, what was sent")],
    q_lab="What it tells you",
    qs=[("Where do I stand?", "Your net worth across every account and currency.",
         "crop-home.png", "Home: net worth, years to financial independence, this month's investing and spending"),
        ("Where did my money go?", "Your year by category and by month.",
         "crop-year.png", "The year: spending by category and what stands out"),
        ("What do I own?", "Your investments by currency, by type of asset, and by account.",
         "crop-port.png", "Portfolio: by currency, kind of asset and account"),
        ("Is everything in?", "Which statements have arrived each month, and what's still missing.",
         "crop-src.png", "Statements: a dot for each month each statement arrived")],
    road_lab="FIRE questions", road_h="What to know on the way to financial independence",
    road_more="See all FIRE questions →",
    banks_lab="Banks it reads", banks_h="Straight from your bank's own files",
    banks=[("Read directly", ["RBC · PDF", "BMO · PDF", "Wealthsimple · exports"]),
           ("Via an OFX or QFX download", ["TD", "Scotiabank", "CIBC", "Tangerine", "most other banks"]),
           ("Anything else", "Type in the balance once a month, from your bank's app.")],
    banks_more="See every bank and broker →", banks_doc="docs/banks.md",
    # "Contact us" (2026-11-28, the maintainer; "Tell us" until the same day): an email to hello@firetoad.app, which forwards to her; the
    # line under the banks, and the first link in the footer. Nothing is collected.
    banks_tell=("Your bank isn't listed, or FIRE Toad can't read your file? ", "Contact us", " and say which bank."),
    foot_tell="Contact us: " + TELL,
    install_more="Install guide →", install_doc="docs/install.md",
    # the words that open the code, where the page says it is open: "anyone can check" is a promise
    code_links=["open source", "anyone can check"],
    faq_lab="Questions", faq_h="Before you try it",
    faq=[("Is it free?", "Yes — free and open source (MIT), with nothing to subscribe to. There's no "
          "company server behind it: the app runs on your Mac, so there's no account and nothing of "
          "yours to sell. The code is public, so anyone can check."),
         ("I already track my money in a spreadsheet. Why switch?", "Keep it if it works for you. "
          "FIRE Toad does the parts a spreadsheet leaves to you — typing in every row, sorting it into "
          "categories, checking it against the bank — and draws the charts. Everything it keeps is "
          "plain CSV, so your spreadsheet can still open it."),
         ("Does it connect to my bank?", "No. Once a month you sign in to your bank as usual and "
          "download your statements. FIRE Toad never signs in, so it never makes you log in again — "
          "and it never sees your bank password."),
         ("Do I have to categorize everything myself?", "Mostly, no. Once you've categorized a shop, "
          "it stays that way. Only a shop it hasn't seen before is asked — one tap, with common "
          "Canadian chains already filled in for you to confirm. \"Not sure\" is an answer too. Turn on "
          "AI assist and the rest come with a suggestion as well."),
         ("Where does my data live?", "In a folder on your Mac: plain CSV and JSON files, plus one web page. "
          "FIRE Toad never sends your financial data to anyone. The only exception is if you turn on "
          "AI assist and choose an online AI. Then your shop names are sent to it. If the AI runs "
          "on your own computer, nothing is sent. The app also updates itself and counts, "
          "anonymously, how many people use it; you can turn both off in Settings. Everything it sends is "
          "on the Privacy & Terms page, linked at the bottom of this page. Backing up the folder is up to you."),
         ("I'm not planning to retire early. Is it for me?", "Yes. Without a goal, it's your spending, what "
          "you keep each month, and how long your savings would last without a paycheque. The years to "
          "financial independence are there when you want them."),
         ("Which computers does it run on?", "A Mac: one download for Apple silicon (macOS 11 or later), "
          "one for Intel (macOS 10.15 or later). To check which you have: Apple menu → About This Mac, "
          "the Chip or Processor line. There is no Windows download yet; there it runs from Python "
          "(python3 app.py)."),
         ("Is the download safe?", "It is signed and notarised by Apple, which means Apple has checked it "
          "for known malware. macOS asks only once whether to open it."),
         ("My bank isn't on the list.", "Download your transactions as OFX or QFX (the Quicken or "
          "Money option) — most Canadian banks offer it. If yours doesn't, use a CSV, or type in the "
          "balance once a month.")],
    end_h="Try it on sample data first.",
    foot=[("privacy/", "Privacy & Terms"), (GH, "FIRE Toad on GitHub"), (GH + "/blob/main/docs/install.md", "Install guide")],
)

ZH = dict(
    lang="zh-CN", path="zh/", other="../", other_name="English", other_lang="en",
    title="FIRE蛙 FIRE Toad — 加拿大免费 FIRE 工具，不用连银行",
    desc=("免费开源的 Mac app，为在加拿大想财务自由的人做：用你自己的 RBC、BMO 或其他银行对账单，"
          "算出还要几年财务自由。不用连银行，也不用注册。"),
    name="FIRE蛙 FIRE Toad",
    nav=[("#setup", "建账"), ("#banks", "支持的银行"), ("path/", "FIRE 问答"), ("#faq", "常见问题")],
    h1="离财务自由，还有几年？",
    lede="FIRE蛙是一个 Mac app。它读你的银行对账单，算出你离财务自由还有几年。不用连接银行。",
    demo="看在线演示", get="免费下载 Mac 版",
    download=("Apple 芯片", "macOS 11 及以上"), download_intel=("Intel 芯片", "macOS 10.15 及以上"),
    mine="你的 Mac",
    mac=("我的 Mac 是哪种？", "点左上角苹果菜单，再点「关于本机」。有「芯片」那一行的是 Apple 芯片，"
         "有「处理器」那一行的是 Intel。"),
    phone=("目前只支持 Mac 下载。", "目前没有手机版和 Windows 版。在线演示用任何电脑的浏览器都能看；手机屏幕太窄，要左右滑动。",
           "把链接发给自己", "链接已复制", "仍在手机上看演示",
           "粘贴到微信或邮件里发给自己，再在 Mac 上打开。"),
    hero_img="crop-fire-zh.png", hero_full="fire-zh.png", hero_video="hero-fire-zh.mp4", video=("暂停视频", "播放视频"), hero_alt="FIRE 页：还要几年财务自由，每月多投一点会怎样",
    points=[("不只记账，还算出你还要工作几年。", "按你每月实际投资的金额计算，TFSA、RRSP、FHSA、CPP 和 OAS 都计入。"),
            ("不用连接银行。", "你自己下载对账单，FIRE蛙在你的电脑上读取，不用注册账号。"),
            ("你想用的话，可以开启 AI 辅助。", "AI 辅助默认关闭。开启以后只发商户名字，分类由你决定。")],
    setup_lab="第一次使用", setup_h="建账需要 20–30 分钟", setup_img="setup-zh",
    setup=[("填写你的基本信息", "你先填名字。出生年可以不填。",
            "app 里：建账的第一屏，填好了名字和出生年"),
           ("准备最近 1–3 个月的文件", "你从网银下载最近一到三个月的对账单，拖进 app。它根据这些文件为你建好账户。",
            "app 里：拖进来的文件，和据此起好的三个账户"),
           ("核对它填好的内容", "它根据你的文件把后面的内容填好，你只需要改不对的地方。",
            "app 里：每个账户都已填好，带余额和用途"),
           ("生成你的页面", "你点「开始生成」，再给它认不出的商户归类。",
            "app 里：生成之前，把你定的都核对一遍")],
    how_lab="每月怎么用", how_h="每个月，你只做三件事",
    steps=[("下载对账单", "你从网银下载上个月的对账单。app 提醒你还缺哪几份。",
            "app 里：每个账户还差什么，文件夹里已经有哪些文件"),
           ("导入文件", "你把文件拖进 app，点「导入」。文件在你的 Mac 上读取，不上传。",
            "app 里：写进去之前，先告诉你会加进来什么"),
           ("给交易归类", "你回答只有你知道的事，比如第一次出现的商户属于哪一类。有的月份它一个问题都不问。",
            "app 里：一次只问一件事，这里是一笔没写付款人的 e-Transfer")],
    then_h="然后", then_p="你的总览页多出新的一个月，你能看到这个月花了多少、净值变了多少。",
    then_alt="app 里：这次改了什么，净值前后各是多少",
    panel="panel-zh",
    ai_lab="AI 辅助（可选）", ai_h="遇到不认识的商户，AI 给出建议，由你来选。",
    ai=[("AI 只提建议，不替你决定", "第一次出现的商户会带一个建议的类别，上面标明它来自 AI 辅助。选哪一类仍由你自己点。",
         "ai-card-zh.png", "面板里的一张卡片：AI 辅助的建议是第一个按钮"),
        ("你用自己的 AI，也能看到发出去的每一项", "你可以用 Claude、ChatGPT、DeepSeek，或 Mac 上的 Ollama。"
         "FIRE蛙只发商户名字，从不发金额、日期和账户。设置页列出发过的每一个名字。",
         "ai-settings-zh.png", "设置里的 AI 辅助：服务、密钥、问过几次、发了什么")],
    q_lab="它能回答这些问题",
    qs=[("我现在的净值是多少？", "这一页把你所有账户、所有币种的钱合成一个净值。",
         "crop-home-zh.png", "首页：净值、还要几年财务自由、这个月的投资和支出"),
        ("我的钱都花到哪里了？", "这一页按分类和月份列出你一整年的支出。",
         "crop-year-zh.png", "这一年：按分类的支出和值得注意的地方"),
        ("我的投资怎么分布？", "这一页按币种、资产类别和账户列出你的投资。",
         "crop-port-zh.png", "投资组合：按币种、资产类别和账户"),
        ("我的对账单都齐了吗？", "这一页列出每份对账单哪些月份还缺。",
         "crop-src-zh.png", "对账单：每份每个月到了就是一个点")],
    road_lab="FIRE 问答", road_h="走向财务自由之前，你要先弄懂几个问题",
    road_more="查看全部 FIRE 问答 →",
    banks_lab="支持哪些银行", banks_h="FIRE蛙直接读银行给你的文件",
    banks=[("直接读取", ["RBC 的 PDF 对账单", "BMO 的 PDF 对账单", "Wealthsimple 的导出文件"]),
           ("需要先下载成 OFX 或 QFX 格式", ["TD", "Scotiabank", "CIBC", "Tangerine", "其他大多数银行"]),
           ("其他", "你每月在银行 app 里看一次余额，手动填进 FIRE蛙。")],
    banks_more="查看所有银行和券商 →", banks_doc="docs/zh/banks.md",
    banks_tell=("你的银行不在列表里，或者 FIRE蛙读不了你的文件？请", "联系我们", "，并注明是哪家银行。"),
    foot_tell="联系我们：" + TELL,
    install_more="查看安装说明 →", install_doc="docs/zh/install.md",
    code_links=["开源", "谁都可以检查"],
    faq_lab="常见问题", faq_h="试用之前，你可能想知道这些",
    faq=[("FIRE蛙免费吗？", "FIRE蛙免费、开源（MIT 许可），不用订阅。它背后没有公司的服务器：app 在你的 Mac 上运行，"
          "你不用注册，所以没有人能拿你的数据去卖。代码是公开的，谁都可以检查。"),
         ("我已经在用表格记账了，为什么要换？", "表格用得顺手，你就继续用。表格里要你亲手做的事，FIRE蛙替你做："
          "逐行录入、逐笔分类、与银行对账。图表它也替你画好。它把数据存成普通的 CSV 文件，你的表格照样能打开。"),
         ("FIRE蛙需要连接我的银行吗？", "不需要。你每月像平时一样登录网银、下载对账单。FIRE蛙从不登录你的银行，"
          "所以它不会让你反复验证身份，也永远拿不到你的银行密码。"),
         ("每笔交易都要我自己分类吗？", "基本不用。你给一个商户归过一次类，以后它的交易都自动归到同一类。"
          "FIRE蛙只在商户第一次出现时问你，你点一下就行。常见的加拿大连锁店已经预先填好，你确认即可。"
          "你也可以选「不确定」。你开启 AI 辅助的话，其余的商户也会带一个建议。"),
         ("我的数据存在哪里？", "你的数据存在你 Mac 上的一个文件夹里，是普通的 CSV、JSON 文件和一个网页。FIRE蛙不会把你的财务数据"
          "发给任何人。只有一种情况例外：你自己开了 AI 辅助，而且用的是网上的 AI。这时商户名字会发给它。"
          "如果 AI 装在你自己的电脑上，就什么都不会发出去。app 还会自动安装新版本，并匿名统计有多少人在用，这两项都可以在设置里关闭。"
          "app 发送的全部内容，写在本页底部的「隐私与条款」里。这个文件夹需要你自己备份。"),
         ("我没打算提前退休，也能用吗？", "能。你不设目标的时候，FIRE蛙告诉你每月花了多少、存下多少，以及没有工资时存款能用多久。"
          "你想知道还要工作几年才能财务自由的时候，可以随时开启 FIRE 跟踪。"),
         ("FIRE蛙能在哪些电脑上用？", "FIRE蛙能在 Mac 上用。Apple 芯片的 Mac 用一个安装包，需要 macOS 11 及以上；"
          "Intel 芯片的 Mac 用另一个安装包，需要 macOS 10.15 及以上。要查你的 Mac 是哪种，请点左上角的苹果菜单，"
          "再点「关于本机」，看里面是「芯片」还是「处理器」那一行。Windows 目前没有安装包，"
          "会用 Python 的人可以用 python3 app.py 运行。"),
         ("下载的安装包安全吗？", "安装包经过 Apple 签名和公证，也就是 Apple 检查过里面没有已知的恶意软件。"
          "你第一次打开时，macOS 只会问一次是否打开。"),
         ("我的银行不在列表里怎么办？", "你可以把交易记录下载成 OFX 或 QFX 格式，在网银里选 Quicken 或 Money 那一项，"
          "加拿大大多数银行都支持。如果你的银行不支持，你也可以用 CSV 文件，或者每月手动填一次余额。")],
    end_h="你可以先用示例数据试一试。",
    foot=[("privacy/", "隐私与条款"), (GH, "FIRE蛙的 GitHub"), (GH + "/blob/main/docs/zh/install.md", "安装说明")],
)

CSS = """
/* Warm grey (2026-11-17, user 001 chose it from three greys): the page and its cards a shade warmer
   than the app's white, so the screenshots sit on it like paper; one deep warm grey for the closing
   band. Every text colour is 4.5:1 or more on --page. The ink, the border, the pill button and the
   12px card are the app's own values (DESIGN.md §2): change them in both. */
:root { --page:#eeece8; --surface:#f7f6f3; --ink:#1c1b1a; --ink-2:#5c5853; --muted:#6b665f;
        --grid:#dcd8d1; --border:rgba(28,27,26,.12); --pill:#e2ded7; --ok:#1e7a46;
        --btn:#1c1b1a; --btn-hover:#34322f; --band:#3a3733; }
* { box-sizing:border-box; }
html { scroll-behavior:smooth; }
/* A little depth (2026-11-27): paper grain over the page, and a soft light behind the top. */
body { margin:0; color:var(--ink); background:var(--page) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .18 0 0 0 0 .17 0 0 0 0 .16 0 0 0 .07 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
       background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .18 0 0 0 0 .17 0 0 0 0 .16 0 0 0 .07 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"), radial-gradient(900px 520px at 72% 60px, #f8f6f2 0, rgba(248,246,242,0) 70%);
       background-repeat:repeat, no-repeat;
       font:16px/1.55 system-ui,-apple-system,"Segoe UI","PingFang SC","Hiragino Sans GB",sans-serif; }
a { color:inherit; }
.wrap { max-width:1120px; margin:0 auto; padding:0 24px; }
/* The front page is wider (2026-12-04, user 001: on a 1920px screen everything sat in a narrow
   strip with empty sides). The other pages keep 1120px: they are mostly words. */
.wrap.wide { max-width:1328px; }
@media (max-width:600px) { .wrap { padding:0 16px; } }
.top { position:sticky; top:0; z-index:5; background:rgba(238,236,232,.92); backdrop-filter:blur(8px);
       border-bottom:1px solid var(--border); }
.top .wrap { display:flex; align-items:center; gap:22px; height:60px; }
.brand { display:flex; align-items:center; gap:10px; font-weight:700; font-size:17px; text-decoration:none; }
.brand img { width:30px; height:30px; }
.top nav { display:flex; gap:20px; margin-left:auto; font-size:15px; color:var(--ink-2); }
.top nav a { text-decoration:none; }
.top nav a:hover { color:var(--ink); }
@media (max-width:760px) { .top nav .sec { display:none; } }
/* "FIRE questions" stays in the bar on a phone (2026-11-17): nothing in the bar wraps, and below
   400px the wordmark gives way to the logo alone, which still goes home */
.top a { white-space:nowrap; }
@media (max-width:400px) { .top .brand { font-size:0; gap:0; } .top nav { gap:14px; font-size:14px; } }
.lab { font-size:12px; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin:0 0 10px; }
/* The top of the front page, direction A (2026-12-04, user 001 chose it from three, after ten
   other products' sites): the words above, left-aligned; under them the FIRE page in its window,
   as wide as the page, running below the fold. At 1920px the window is about 1280px, 89% of the
   real size, so the years can be read on the first screen; until then it was 546px, 60%. Below
   1100px the cropped card replaces the whole window, which would be too small to read. The demo
   opens from the picture as well. No band behind it (2026-12-04, user 001: after a warm band, a
   mint band and the whole site in green, side by side, the plain warm grey page): the picture
   alone fills the screen. */
.hero { padding:56px 0 48px; }
.peek { position:relative; margin-top:40px; }
.peek .pic { display:block; text-decoration:none; color:inherit; }
.peek .go { position:absolute; top:27%; right:5%; box-shadow:inset 0 0 0 1px var(--grid), 0 2px 4px rgba(46,44,41,.08), 0 10px 24px -6px rgba(46,44,41,.22); }
.peek:hover .go { background:var(--pill); }
@media (max-width:1099px) { .peek .go { top:12%; } }   /* the cropped card: above its bar, where the row is empty */
.peek picture, .peek img { display:block; width:100%; height:auto; }
/* The top video (2026-12-04, user 001): the same window, the pointer dragging "Invest more each month"
   and the line moving with it; recorded by tools/demo.py at every release, its first and last frame
   the picture's own, so it lies over the picture and loops without a seam. Only on a wide screen with
   motion allowed, and only fetched then (the script in the head); everywhere else the picture stays. The
   button in the title bar pauses it. */
.shot.win { position:relative; }
.peek video { display:none; position:absolute; left:0; top:30px; width:100%; height:auto; opacity:0; transition:opacity .4s; }
.peek video.on { opacity:1; }
.peek .vp { display:none; position:absolute; top:4px; right:8px; width:22px; height:22px; padding:0; border:0; border-radius:50%;
            background:transparent; color:var(--muted); cursor:pointer; align-items:center; justify-content:center; }
.peek .vp:hover { background:rgba(28,27,26,.08); color:var(--ink); }
.peek .vp::before { content:""; width:8px; height:9px; border-left:2.5px solid currentColor; border-right:2.5px solid currentColor; box-sizing:border-box; }
.peek .vp.paused::before { width:0; height:0; border:0; border-left:8px solid currentColor; border-top:5px solid transparent; border-bottom:5px solid transparent; margin-left:2px; }
@media (min-width:1100px) and (prefers-reduced-motion:no-preference) {
  .peek video { display:block; }
  .peek .vp:not([hidden]) { display:flex; }
}
h1 { font-size:clamp(32px,3.8vw,50px); line-height:1.08; letter-spacing:-.03em; margin:0 0 20px; text-wrap:balance; }
:lang(zh) h1, :lang(zh-CN) h1 { letter-spacing:0; line-height:1.25; }
.lede { color:var(--ink-2); font-size:18px; margin:0 0 26px; max-width:34em; }
.actions { display:flex; flex-wrap:wrap; gap:10px; }
.btn { display:inline-block; border-radius:999px; padding:12px 18px; font-size:16px; font-weight:600; text-decoration:none;
       transition:background .15s, box-shadow .15s, transform .1s; }
.btn:active { transform:translateY(1px); }
.primary { background:var(--btn); color:var(--page);
           box-shadow:inset 0 1px 0 rgba(255,255,255,.16), 0 1px 2px rgba(46,44,41,.3), 0 6px 14px -4px rgba(46,44,41,.28); }
.primary:hover { background:var(--btn-hover); }
.secondary { background:var(--pill); color:var(--ink); box-shadow:inset 0 1px 0 rgba(255,255,255,.55), 0 1px 2px rgba(46,44,41,.1); }
.secondary:hover { background:var(--grid); }
.line { color:var(--ink); background:var(--surface); box-shadow:inset 0 0 0 1px var(--grid), 0 1px 2px rgba(46,44,41,.08); }
.line:hover { background:var(--pill); }
.fine { color:var(--muted); font-size:14px; margin:14px 0 0; max-width:36em; }
/* The two downloads: one row, equal widths, the kind of Mac on the first line and the system it
   needs on the second, under one line that says what they are. */
.dl { flex:0 0 100%; display:grid; grid-template-columns:repeat(2, minmax(0, 210px)); gap:10px; }
.dl p { grid-column:1 / -1; margin:0 0 -2px; font-size:14px; font-weight:600; color:var(--ink-2); }
.dl .btn { display:flex; align-items:center; gap:11px; padding:11px 16px; }
.dl svg { flex:none; opacity:.85; }
.dl b, .dl small { display:block; }
.dl b { font-weight:600; line-height:1.25; }
.dl small { font-size:12.5px; font-weight:400; opacity:.78; line-height:1.3; }
.end .dl p { color:rgba(255,255,255,.8); }
/* "Your Mac" (2026-12-06): where the browser can say which chip this Mac has (Chrome, Edge,
   Firefox; Safari cannot), that button wears a small tag on its top edge and becomes the dark one.
   A tag on the edge, not beside the words, so the two buttons keep their width. */
.dl .btn { position:relative; }
.dl .mine { position:absolute; top:-9px; right:12px; padding:1px 8px; border-radius:999px; font-size:11px;
            font-style:normal; font-weight:600; line-height:16px; color:var(--ink); background:var(--surface);
            box-shadow:inset 0 0 0 1px var(--grid), 0 1px 2px rgba(46,44,41,.12); }
.dl .mine[hidden] { display:none; }details.mac summary { cursor:pointer; width:fit-content; color:var(--ink-2); text-decoration:underline; text-underline-offset:3px; list-style:none; }
details.mac summary::-webkit-details-marker { display:none; }
details.mac p { margin:8px 0 0; }
/* On a phone (2026-11-21): nothing here can be installed and the demo wants a wide screen, so the
   buttons give way to one line saying to open the site on a computer, a button that sends the link
   on (the phone's share sheet, else the clipboard), and the picture moves up under the question. */
.phone { display:none; }
.phone p { margin:0 0 12px; font-size:16px; color:var(--ink); }
.phone button { font:inherit; border:0; cursor:pointer; }
.phone .anyway { display:block; margin:14px 0 0; font-size:14px; color:var(--ink-2); }
.phone .copied { margin:10px 0 0; font-size:14px; color:var(--ink-2); }
.end .phone .copied { color:rgba(255,255,255,.85); }
.end .phone .anyway { color:rgba(255,255,255,.75); }
@media (max-width:799px) {
  .phone { display:block; margin:22px 0 0; }
  .actions, .mac { display:none; }
  .hero { display:flex; flex-direction:column; gap:0; padding:28px 0 36px; }
  .hero > div:not(.peek) { display:contents; }
  .hero > div:not(.peek) > * { order:3; }
  .hero > div:not(.peek) > h1 { order:1; }
  .hero .peek { order:2; margin:0 0 22px; pointer-events:none; }
  .peek .go { display:none; }
  .hero .lede { margin:0; }
}
.shot { margin:0; background:var(--page); border:1px solid var(--border); border-radius:14px; overflow:hidden;
        box-shadow:0 1px 2px rgba(46,44,41,.05), 0 12px 32px rgba(46,44,41,.09); }
/* The top picture sits in a window: a title bar with its three dots, and a longer shadow. */
.shot.win { border-radius:12px; box-shadow:0 0 0 1px rgba(46,44,41,.04), 0 2px 4px rgba(46,44,41,.06), 0 14px 28px -6px rgba(46,44,41,.12), 0 40px 70px -20px rgba(46,44,41,.28); }
.shot.win::before { content:""; display:block; height:30px; border-bottom:1px solid var(--border);
  background:radial-gradient(circle 5px at 18px 50%, #d9d4cc 98%, transparent) , radial-gradient(circle 5px at 36px 50%, #d9d4cc 98%, transparent),
             radial-gradient(circle 5px at 54px 50%, #d9d4cc 98%, transparent), linear-gradient(#f9f8f5, #f1efeb); }
.shot img { display:block; width:100%; height:auto; }
.points { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin:0; padding:0; list-style:none; }
@media (max-width:980px) { .points { grid-template-columns:1fr; } }
.points li { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px; }
.points b { display:block; font-size:17px; margin-bottom:6px; }
.points span { color:var(--ink-2); font-size:15px; }
section { padding:72px 0 0; scroll-margin-top:60px; }
h2 { font-size:clamp(24px,3vw,32px); letter-spacing:-.015em; line-height:1.2; margin:0 0 28px; }
/* Once a month, three things to do (2026-11-17, user 001): one step a row, then the result, which asks
   nothing of you. A step is one or two sentences about what you do (2026-12-03, user 001: too many
   words; until then "You" and "The app" each had a line) and the picture says what the app does. The
   words beside the whole picture: in two columns the panel's tall and short views left holes.
   The pictures are smaller (2026-12-03, user 001): they set the page's length, not the words. A step's
   picture is 420px wide, a question's a little over half the row, and in one column neither grows
   past that. */
.walk { display:grid; grid-template-columns:1fr; gap:20px; margin:0; padding:0; list-style:none; }
.wk { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:28px;
      display:grid; grid-template-columns:1fr 420px; gap:20px 40px; align-items:center; }
@media (max-width:980px) { .wk { grid-template-columns:1fr; padding:22px; } .wk .pic { max-width:420px; } }
.wk .txt { display:flex; flex-direction:column; gap:16px; }
.wk h3 { display:flex; align-items:center; gap:12px; font-size:20px; margin:0; letter-spacing:-.01em; }
.wk h3 i { flex:none; width:28px; height:28px; border-radius:50%; background:var(--btn); color:#fff; font-style:normal;
           font-size:14px; font-weight:700; display:inline-flex; align-items:center; justify-content:center; }
.wk .txt p { margin:0; font-size:16px; line-height:1.55; color:var(--ink-2); }
.wk .pic { margin:0; }
.wk .pic img { display:block; width:100%; height:auto; border-radius:10px; border:1px solid var(--border);
               box-shadow:0 1px 2px rgba(46,44,41,.05), 0 10px 28px rgba(46,44,41,.08); }
.wk.then { background:#eaf1ea; border-color:rgba(30,122,70,.22); }
.wk.then h3 i { background:var(--ok); }
.wk.then p { margin:0; font-size:15.5px; color:var(--ink-2); }
.qs { display:grid; gap:44px; }
.q { display:grid; grid-template-columns:5fr 6fr; gap:40px; align-items:center; }
.q:nth-child(even) { grid-template-columns:6fr 5fr; }
.q:nth-child(even) .qt { order:2; }
@media (max-width:980px) { .q, .q:nth-child(even) { grid-template-columns:1fr; gap:18px; }
                           .q:nth-child(even) .qt { order:0; } .q .shot { max-width:560px; } }
.q h3 { font-size:24px; letter-spacing:-.01em; margin:0 0 8px; }
.q p { color:var(--ink-2); margin:0; font-size:16px; }
/* FIRE questions (2026-11-17, user 001): the published pages in the road's order, four at most,
   each its question and its one-line answer, read from path.py so a page not yet written is never linked */
.roads { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin:0; padding:0; list-style:none; }
@media (max-width:760px) { .roads { grid-template-columns:1fr; } }
.roads a { display:block; height:100%; background:var(--surface); border:1px solid var(--border); border-radius:12px;
           padding:18px 20px; text-decoration:none; }
.roads a:hover { border-color:rgba(46,44,41,.28); }
.roads b { display:block; font-size:17px; margin-bottom:6px; }
.roads span { color:var(--ink-2); font-size:15px; }
.banks { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; }
@media (max-width:760px) { .banks { grid-template-columns:1fr; } }
.bank { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px; }
.bank b { display:block; margin-bottom:10px; }
.bank p { margin:0; color:var(--ink-2); font-size:15px; }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin:0; padding:0; list-style:none; }
.chips li { background:var(--pill); border-radius:999px; padding:4px 11px; font-size:14px; color:var(--ink-2); }
.more { display:inline-block; margin-top:16px; color:var(--ink-2); font-size:15px; }
.tell { color:var(--ink-2); font-size:17px; margin:14px 0 0; max-width:40em; }
.tell a { color:var(--ink); }
/* The questions are a list and an answer opens on a click (2026-12-03, user 001: the page had too many
   words; the nine answers were 37% of them). The answers are still in the page for a search engine. */
.faq { max-width:46em; border-top:1px solid var(--border); }
.faq details { border-bottom:1px solid var(--border); }
.faq summary { cursor:pointer; list-style:none; display:flex; justify-content:space-between; align-items:center; gap:16px;
               padding:16px 2px; font-weight:700; font-size:17px; }
.faq summary::-webkit-details-marker { display:none; }
.faq summary::after { content:"+"; flex:none; color:var(--muted); font-weight:400; font-size:22px; line-height:1; }
.faq details[open] summary::after { content:"\\2212"; }
.faq p { margin:0 2px 18px; color:var(--ink-2); font-size:15.5px; }
.end { margin:88px 0 0; background:var(--band); color:#fff; border-radius:18px; padding:44px 40px;
       display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:20px; }
.end h2 { margin:0; color:#fff; font-size:clamp(22px,2.6vw,28px); }
.end .primary { background:#fff; color:var(--ink); }
.end .primary:hover { background:var(--pill); }
.end .secondary { background:rgba(255,255,255,.12); color:#fff; box-shadow:none; }
.end .secondary:hover { background:rgba(255,255,255,.2); }
.end .line { color:#fff; background:transparent; box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.4); }
.end .line:hover { background:rgba(255,255,255,.12); }
@media (max-width:600px) { .end { padding:28px 20px; } }
.end .phone { margin:0; }
.end .phone p { color:#fff; }
/* The toad pattern (2026-12-04, user 001 chose it from three directions, after eight other sites):
   the toad of the logo (the Majiayao frog) drawn small and faint, repeated across the top of the
   front page in the ink, fading out downwards. The only change kept from those directions: the
   section colours, the light behind the picture and the coloured band were tried and taken out. */
body { overflow-x:clip; }   /* the pattern is as wide as the window, never wider */
.hero { position:relative; }
.hero::before { content:""; position:absolute; z-index:-1; left:50%; translate:-50% 0; width:100vw; top:-60px; height:560px;
  pointer-events:none; opacity:.045; background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100' fill='none' stroke='%231c1b1a' stroke-linecap='round' stroke-linejoin='round'%3E%3Cg transform='translate(14 14) scale(.72)' stroke-width='5.2'%3E%3Ccircle cx='50' cy='25' r='8'/%3E%3Ccircle cx='50' cy='25' r='2.2' fill='%231c1b1a' stroke='none'/%3E%3Cpath d='M50 33v43M50 45H38l-8-10H20M50 45h12l8-10h10M50 63H38l-8 10H20M50 63h12l8 10h10M20 35l-6-5m6 5h-7m7 0l-6 5M80 35l6-5m-6 5h7m-7 0l6 5M20 73l-6-5m6 5h-7m7 0l-6 5M80 73l6-5m-6 5h7m-7 0l6 5'/%3E%3C/g%3E%3C/svg%3E") 0 0/78px 78px repeat;
  -webkit-mask-image:linear-gradient(#000 30%, transparent); mask-image:linear-gradient(#000 30%, transparent); }
footer { padding:36px 0 48px; color:var(--muted); font-size:14px; display:flex; flex-wrap:wrap; gap:20px; }
footer a { color:var(--ink-2); }
/* Motion (2026-12-04, user 001): here only; the app keeps its two (DESIGN.md §5e). Small,
   slow and soft: 8px of rise and a fade, a curve that starts fast and lands gently, one thing
   moving at a time. Pure CSS, so every word is in the page without a script, and a browser that
   does not run an animation simply shows the page still. prefers-reduced-motion turns all of it
   off. Not done: looping motion, numbers that count, anything that waits before it can be read. */
@media (prefers-reduced-motion:no-preference) {
  :root { --ease:cubic-bezier(.24,.97,.64,1); }
  @keyframes rise { from { opacity:0; translate:0 8px; } }
  /* The first screen comes in line by line on load: the question, the answer, the buttons, the picture. */
  .hero h1, .hero .lede, .hero .actions, .hero .phone, .hero .mac, .hero .peek { animation:rise .9s var(--ease) both; }
  .hero .lede { animation-delay:.18s; }
  .hero .actions, .hero .phone { animation-delay:.36s; }
  .hero .mac { animation-delay:.45s; }
  .hero .peek { animation-delay:.54s; }
  /* Further down, each block rises as it comes into view, tied to the scroll: scrolling back
     reverses it, and nothing plays by itself. Where a browser has no scroll timeline, nothing moves. */
  @supports (animation-timeline:view()) {
    .points li, section > .lab, section > h2, .q, .wk, .bank, .roads li, .faq, .end {
      animation:rise linear both; animation-timeline:view(); animation-range:entry 5% entry 55%; }
  }
}
"""


def page(t, base):
    def code(text, k):
        """The words that say the code is open link to it, once, where they are said."""
        w = html.escape(t["code_links"][k])
        return text.replace(w, f'<a href="{GH}">{w}</a>', 1)
    e = html.escape
    up = "../" if t["path"] else ""
    # The demo opens in the page's own language (2026-11-25, the dashboard in two languages).
    demo = f"{up}dashboard.html?lang={'zh' if t['lang'].startswith('zh') else 'en'}"
    url = f"{base}/{t['path']}"
    ld = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": "FIRE Toad",
          "operatingSystem": "macOS", "applicationCategory": "FinanceApplication",
          "description": t["desc"], "url": url, "downloadUrl": DOWNLOAD, "inLanguage": t["lang"],
          "offers": {"@type": "Offer", "price": "0", "priceCurrency": "CAD"}}
    panel = lambda i: f"{t['panel']}-{i}.png"   # the app's monthly panel at step i, taken by tools/demo.py
    img = lambda f, alt, lazy=True: (f'<img src="{up}screens/{f}" alt="{e(alt)}"'
                                     + (' loading="lazy"' if lazy else "") + ">")
    # The demo comes first (user 001, 2026-11-27): it needs no install, and most visitors look before
    # they download. It is outlined, so it does not read as a third download. At the top it is also
    # on the picture of the app (2026-12-04, direction A; user 001: show it in both places).
    btns = (f'<a class="btn line" href="{demo}" data-goatcounter-click="open-demo">{e(t["demo"])}</a>' + downloads(t))
    onphone = (f'<div class="phone"><p><b>{e(t["phone"][0])}</b>{"" if t["lang"].startswith("zh") else " "}'
               f'{e(t["phone"][1])}</p>'
               f'<button class="btn primary" type="button" data-url="{url}" data-done="{e(t["phone"][3])}">'
               f'{e(t["phone"][2])}</button><p class="copied" hidden>{e(t["phone"][5])}</p>'
               f'<a class="anyway" href="{demo}">{e(t["phone"][4])}</a></div>')
    out = [f"""<!doctype html>
<!-- Built by docs/site/make.py; edit that, not this. -->
<html lang="{t['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t['title'])}</title>
<meta name="description" content="{e(t['desc'])}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{base}/">
<link rel="alternate" hreflang="zh" href="{base}/zh/">
<link rel="alternate" hreflang="x-default" href="{base}/">
<link rel="icon" href="{up}logo.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="FIRE Toad">
<meta property="og:title" content="{e(t['title'])}">
<meta property="og:description" content="{e(t['desc'])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{base}/screens/crop-fire.png">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<script>
  // An old link to a page of the demo (…/firetoad/#fire) still opens that page.
  if (location.hash.length > 1 && !document.getElementById(location.hash.slice(1)) &&
      !/^#(setup|how|ai|banks|faq)$/.test(location.hash)) location.replace('{demo}' + location.hash);
</script>
<style>{CSS}</style>
{counter_tag()}
<script>
  {MINE_JS}
  // "Send yourself the link": the phone's share sheet where there is one, else copy it.
  document.addEventListener('click', ev => {{
    const b = ev.target.closest('.phone button'); if (!b) return;
    const url = b.dataset.url, hint = b.nextElementSibling;
    const done = () => {{ b.textContent = b.dataset.done; hint.hidden = false; }};
    const ask = () => prompt(hint.textContent, url);
    if (navigator.share) navigator.share({{url}}).catch(() => {{}});
    else if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, ask);
    else ask();
  }});
  // The top video: fetched and played only where the CSS shows it; the title-bar button pauses it.
  addEventListener('DOMContentLoaded', () => {{
    const v = document.querySelector('.peek video'), b = document.querySelector('.peek .vp'); if (!v) return;
    const q = matchMedia('(min-width:1100px) and (prefers-reduced-motion:no-preference)');
    const start = () => {{ if (q.matches && !v.src) {{ v.src = v.dataset.src; v.play().catch(() => {{}}); }} }};
    const mark = () => {{ b.classList.toggle('paused', v.paused); b.setAttribute('aria-label', v.paused ? b.dataset.play : b.dataset.pause); }};
    v.addEventListener('playing', () => {{ v.classList.add('on'); b.hidden = false; mark(); }});
    v.addEventListener('pause', mark);
    b.addEventListener('click', () => v.paused ? v.play() : v.pause());
    start(); q.addEventListener('change', start);
  }});
</script>
</head>
<body>
<header class="top"><div class="wrap wide">
  <a class="brand" href="{up or './'}"><img src="{up}logo.svg" alt="">{e(t['name'])}</a>
  <nav>{''.join(f'<a class="{"road" if h == "path/" else "sec"}" href="{h}">{e(n)}</a>' for h, n in t['nav'])}<a href="{t['other']}" hreflang="{t['other_lang']}" lang="{t['other_lang']}">{t['other_name']}</a></nav>
</div></header>
<main class="wrap wide">
  <div class="hero">
    <div>
      <h1>{e(t['h1'])}</h1>
      <p class="lede">{e(t['lede'])}</p>
      <div class="actions">{btns}</div>
      {onphone}
      <details class="fine mac"><summary>{e(t['mac'][0])}</summary><p>{e(t['mac'][1])}</p></details>
    </div>
    <div class="peek"><a class="pic" href="{demo}" data-goatcounter-click="open-demo"><figure class="shot win"><picture>
      <source media="(min-width:1100px)" srcset="{up}screens/{t['hero_full']}">{img(t['hero_img'], t['hero_alt'], lazy=False)}</picture>
      <video muted loop playsinline preload="none" aria-hidden="true" data-src="{up}screens/{t['hero_video']}"></video></figure>
      <span class="btn line go">{e(t['demo'])}</span></a>
      <button class="vp" type="button" hidden aria-label="{e(t['video'][0])}" data-pause="{e(t['video'][0])}" data-play="{e(t['video'][1])}"></button></div>
  </div>
  <ul class="points">{''.join(f'<li><b>{e(a)}</b><span>{e(b)}</span></li>' for a, b in t['points'])}</ul>

  <!-- In the order a visitor decides (2026-11-25, the maintainer): what it tells you, then the work it
       asks (setting up, a month), the banks it reads, the optional AI, the FIRE questions, the rest.
       The bar follows the same order but keeps only four: what a visitor checks before installing —
       how much work, their bank, the FIRE questions, the FAQ (2026-11-28, the maintainer). -->
  <section id="tells">
    <p class="lab">{e(t['q_lab'])}</p>
    <div class="qs">{''.join(f'<div class="q"><div class="qt"><h3>{e(h)}</h3><p>{e(p)}</p></div><figure class="shot">{img(f, alt)}</figure></div>' for h, p, f, alt in t['qs'])}</div>
  </section>

  <section id="setup">
    <p class="lab">{e(t['setup_lab'])}</p>
    <h2>{e(t['setup_h'])}</h2>
    <ol class="walk">{''.join(f'<li class="wk"><div class="txt"><h3><i>{i}</i>{e(a)}</h3><p>{e(y)}</p></div>'
                              f'<figure class="pic">{img(t["setup_img"] + f"-{i}.png", alt)}</figure></li>'
                              for i, (a, y, alt) in enumerate(t['setup'], 1))}</ol>
    <a class="more" href="{GH}/blob/main/{t['install_doc']}">{e(t['install_more'])}</a>
  </section>

  <section id="how">
    <p class="lab">{e(t['how_lab'])}</p>
    <h2>{e(t['how_h'])}</h2>
    <ol class="walk">{''.join(f'<li class="wk"><div class="txt"><h3><i>{i}</i>{e(a)}</h3><p>{e(y)}</p></div>'
                              f'<figure class="pic">{img(panel(i), alt)}</figure></li>'
                              for i, (a, y, alt) in enumerate(t['steps'], 1))}<li class="wk then"><div class="txt"><h3><i>✓</i>{e(t['then_h'])}</h3>
      <p>{e(t['then_p'])}</p></div><figure class="pic">{img(panel(4), t['then_alt'])}</figure></li></ol>
  </section>

  <section id="banks">
    <p class="lab">{e(t['banks_lab'])}</p>
    <h2>{e(t['banks_h'])}</h2>
    <div class="banks">{''.join(f'<div class="bank"><b>{e(h)}</b>' + (f'<p>{e(xs)}</p>' if isinstance(xs, str) else '<ul class="chips">' + ''.join(f'<li>{e(x)}</li>' for x in xs) + '</ul>') + '</div>' for h, xs in t['banks'])}</div>
    <a class="more" href="{GH}/blob/main/{t['banks_doc']}">{e(t['banks_more'])}</a>
    <p class="tell">{e(t['banks_tell'][0])}<a href="mailto:{TELL}">{e(t['banks_tell'][1])}</a>{e(t['banks_tell'][2])}</p>
  </section>

  <section id="ai">
    <p class="lab">{e(t['ai_lab'])}</p>
    <h2>{e(t['ai_h'])}</h2>
    <div class="qs">{''.join(f'<div class="q"><div class="qt"><h3>{e(h)}</h3><p>{e(p)}</p></div><figure class="shot">{img(f, alt)}</figure></div>' for h, p, f, alt in t['ai'])}</div>
  </section>

  <section id="road">
    <p class="lab">{e(t['road_lab'])}</p>
    <h2>{e(t['road_h'])}</h2>
    <ul class="roads">{''.join(f'<li><a href="path/{s["slug"]}/"><b>{e(s[t["lang"][:2]]["title"])}</b><span>{e(s[t["lang"][:2]]["line"])}</span></a></li>' for s in road_stops()[:4])}</ul>
    <a class="more" href="path/">{e(t['road_more'])}</a>
  </section>

  <section id="faq">
    <p class="lab">{e(t['faq_lab'])}</p>
    <h2>{e(t['faq_h'])}</h2>
    <div class="faq">{''.join(f'<details><summary>{e(q)}</summary><p>{code(e(a), 1)}</p></details>' for q, a in t['faq'])}</div>
  </section>

  <div class="end"><h2>{e(t['end_h'])}</h2><div class="actions">{btns}</div>{onphone}</div>
  <footer><a href="mailto:{TELL}">{e(t['foot_tell'])}</a>{''.join(f'<a href="{h}">{e(n)}</a>' for h, n in t['foot'])}<a href="{t['other']}" hreflang="{t['other_lang']}" lang="{t['other_lang']}">{t['other_name']}</a></footer>
</main>
</body>
</html>
"""]
    return "".join(out)


def road_stops():
    """The published FIRE questions in the road's order, the same order path.py writes them in."""
    return sorted(road.stops(REPO), key=lambda s: [int(x) for x in s["id"].split(".")])


def downloads(t):
    """The two download buttons under their one label, for the front page and the question pages.

    One button for each kind of Mac (2026-11-27, user 001). Apple silicon is the dark one, because most
    Macs sold since 2020 have it; Intel is a full button beside it, lighter, and not small print.
    Where the browser can say which chip this Mac has, MINE_JS tags that button "Your Mac" and makes
    it the dark one (2026-12-06, the maintainer); Safari cannot say, so
    there both stay as they are. Both buttons are always there."""
    e = html.escape
    arrow = ('<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M8 2v8.5M4.2 7.2 8 11l3.8-3.8'
             'M3 13.5h10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    dl = lambda href, chip, click, kind, words: (
        f'<a class="btn {kind}" href="{href}" data-chip="{chip}" data-goatcounter-click="{click}" aria-label="{e(t["get"])}: {e(words[0])}">'
        f'{arrow}<span><b>{e(words[0])}</b><small>{e(words[1])}</small></span>'
        f'<i class="mine" hidden>{e(t["mine"])}</i></a>')
    return (f'<div class="dl"><p>{e(t["get"])}</p>'
            + dl(DOWNLOAD, "arm", "download-mac", "primary", t["download"])
            + dl(DOWNLOAD_INTEL, "x86", "download-intel", "secondary", t["download_intel"]) + '</div>')


def build(dst, base):
    base = base.rstrip("/")
    os.makedirs(os.path.join(dst, "zh"), exist_ok=True)
    for t in (EN, ZH):
        with open(os.path.join(dst, t["path"], "index.html"), "w", encoding="utf-8") as f:
            f.write(page(t, base))
    # A question page has one download block, so its "Your Mac" script travels with it.
    mine = f"<script>{MINE_JS}</script>"
    stops = road.build(dst, base, CSS, REPO, {"en": downloads(EN) + mine, "zh": downloads(ZH) + mine}, counter_tag())
    stops += privacy.build(dst, base, CSS, REPO, GH, counter_tag())
    with open(os.path.join(dst, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"  <url><loc>{base}/{p}</loc></url>\n" for p in ["", "zh/", "dashboard.html"] + stops)
                + "</urlset>\n")
    if not urlparse(base).path.strip("/"):
        with open(os.path.join(dst, "robots.txt"), "w", encoding="utf-8") as f:
            f.write(f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n")
        with open(os.path.join(dst, "llms.txt"), "w", encoding="utf-8") as f:
            f.write(llms(base))
    shutil.copy(os.path.join(REPO, "docs", "logo.svg"), dst)
    shutil.copy(os.path.join(REPO, "dashboards", "finance_dashboard.html"), os.path.join(dst, "dashboard.html"))
    shutil.copytree(os.path.join(REPO, "docs", "screens"), os.path.join(dst, "screens"), dirs_exist_ok=True)
    broken = dead_links(dst)
    if broken:
        raise SystemExit("links that point nowhere:\n  " + "\n  ".join(broken))


# llms.txt (2026-11-28, user 001: "llms.txt 做"): the site described for an AI that answers
# questions, in the usual shape — a name, a summary, facts, lists of links. English, with the two
# Chinese entrances at the end. Written only at a domain's root, like robots.txt. No service has
# said it reads the file, so this is cheap, not proven. Every fact is one the front page states;
# the privacy line is the user's own sentence and must stay word for word the one in the FAQ,
# so the build stops if the two part. The question pages are listed from the published stops.
PROMISE = ("FIRE Toad never sends your financial data to anyone. The only exception is if you turn on "
           "AI assist and choose an online AI. Then your shop names are sent to it. If the AI runs on "
           "your own computer, nothing is sent.")


def llms(base):
    if not any(PROMISE in a for _, a in EN["faq"]):
        raise SystemExit("llms.txt: the privacy sentence is no longer the one in the English FAQ")
    stops = sorted(road.stops(REPO), key=lambda s: [int(x) for x in s["id"].split(".")])
    questions = "".join(f"- [{s['en']['title']}]({base}/path/{s['slug']}/): {s['en']['line']}\n" for s in stops)
    return f"""# FIRE Toad

> FIRE Toad is a free, open-source Mac app for people in Canada. It reads your bank statements and tells you how many years until financial independence, and how long your money lasts after you stop working. It runs on your computer, with no bank login and no account.

- Price: free. The code is open source under the MIT licence.
- Computers: Mac. Apple silicon needs macOS 11 or later. Intel needs macOS 10.15 or later. There is no phone or Windows version.
- Safety: the download is signed and notarised by Apple, which means Apple has checked it for known malware.
- Banks: it reads RBC and BMO PDF statements and Wealthsimple exports directly. Most other Canadian banks work through an OFX or QFX download.
- Canadian accounts and pensions: TFSA, RRSP and FHSA count toward one net worth. CPP and OAS are part of the plan.
- Privacy: {PROMISE}

## The app

- [Front page]({base}/): what it does, how setup and the monthly import work, common questions, download
- [Live demo]({base}/dashboard.html): the dashboard on sample data, in a browser
- [Source code]({GH}): the repository, releases and install notes

## FIRE questions

{questions}
## 中文

- [中文首页]({base}/zh/)
- [FIRE 问答]({base}/zh/path/)
"""


def dead_links(dst):
    """Every relative href and src in the built site that names no file: a page links only to a
    page that was written (a stop not yet published is never linked)."""
    bad = []
    for d, _, files in os.walk(dst):
        for n in files:
            if not n.endswith(".html") or n == "dashboard.html":
                continue
            src = os.path.join(d, n)
            for ref in re.findall(r'(?:href|src)="([^"#?]*)', open(src, encoding="utf-8").read()):
                if not ref or re.match(r"[a-z]+:", ref):
                    continue
                target = os.path.normpath(os.path.join(d, ref))
                if os.path.isdir(target) or ref.endswith("/"):
                    target = os.path.join(target, "index.html")
                if not os.path.exists(target):
                    bad.append(f"{os.path.relpath(src, dst)} → {ref}")
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--base", required=True, help="the site's own address, no trailing slash")
    a = ap.parse_args()
    build(a.out, a.base)
    print(f"site written to {a.out}")
