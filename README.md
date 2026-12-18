<a id="en"></a>

# Automated Ticket Sales Data Pipeline

**English** | [中文](#zh)

An ETL pipeline that pulls daily ticket sales from multiple ticketing platforms, reconciles their different data formats, computes day-over-day metrics, and emails a daily report.

> **Real-world impact:** I built the original version of this pipeline in a previous role in ticketing operations, where it **cut the daily sales reporting process from about 1 hour to 3 minutes**. This repository is an open-source rebuild of that system: the production APIs and company data are replaced by a mock server that generates realistic fake data, so the full workflow can be run end to end without touching any confidential information.

## The problem

Every morning, a ticketing specialist had to:

1. Log in to several ticketing platforms and export the previous day's sales.
2. Reconcile files whose field names and date formats differ from platform to platform.
3. Calculate totals and day-over-day changes in a spreadsheet.
4. Write up the numbers and send them to the team.

This took about an hour a day and was prone to copy-paste and formula errors.

## How it works

```mermaid
flowchart LR
    A["Platform A API<br/>orders"] --> E
    B["Platform B API<br/>sales"] --> E
    H["History API<br/>previous-day totals"] --> M
    E["Extract<br/>fetch one day of orders"] --> T["Transform<br/>map both schemas onto one table,<br/>parse dates, drop personal data"]
    T --> M["Analyze<br/>totals, day-over-day change,<br/>revenue by show and platform"]
    M --> R["Report<br/>plain-text summary"]
    R --> S["Email<br/>SMTP (Gmail)"]
```

| Step | What happens | Code |
|---|---|---|
| Extract | Pulls one day of orders from each platform's API. A failed platform is recorded instead of crashing the run. | `extract()` |
| Transform | Renames each platform's fields to one shared schema (`trans_id` / `order_id` → `Order_ID`, `pay_final` / `total_price` → `Revenue`, …), parses both date formats, and drops fields the report doesn't need, including customer phone numbers. | `transform()` |
| Analyze | Revenue, orders and tickets sold; percentage change vs. the previous day; revenue by show and by platform. | `compute_metrics()` |
| Report & email | Formats a plain-text report and sends it over SMTP. | `format_report()`, `email_sender.py` |

## Sample report

<!-- TODO: replace with a screenshot of the email in Gmail -->

```text
Daily Ticket Sales Report: Thu, Dec 17, 2026
Compared with Wed, Dec 16, 2026

SUMMARY
- Revenue: $29,274.00 (-36.5% vs. $46,098.00)
- Orders: 79 (-19.4% vs. 98)
- Tickets sold: 316

REVENUE BY SHOW
- Friends: $10,319.50 (35.3%)
- Cats: $9,962.50 (34.0%)
- Chicago: $8,992.00 (30.7%)

REVENUE BY PLATFORM
- Platform A: $16,702.00 (57.1%)
- Platform B: $12,572.00 (42.9%)

-- Generated automatically by the ticket sales pipeline.
```

If a platform or the previous-day baseline can't be reached, the report is still sent, with a **WARNINGS** section at the top saying which numbers are incomplete, so a partial total is never mistaken for a real drop in sales.

## Design highlights

- **Schema reconciliation by configuration.** Each platform's endpoint and field mapping lives in one `PLATFORMS` dictionary; adding a platform means adding an entry, not new code.
- **Data minimization.** Customer phone numbers are dropped during cleaning and never reach the report.
- **Fails loudly, not silently.** Network errors, a missing platform and a missing baseline each produce a clear message or report warning, and the script exits with a non-zero status when no report can be built.
- **Realistic, reproducible mock data.** Two platforms with different field names, date formats and phone formats; shows run on a weekly schedule (dark on Mondays), and tickets can be bought up to 30 days ahead and right up until curtain time. Data is seeded by platform and date, so the same day always returns the same orders.
- **Secrets stay out of the code.** Email credentials are read from a local `.env` file, which is excluded from Git.

## Project structure

```text
.
├── mock_server.py     # Flask mock of the two ticketing platforms and the history API
├── etl_pipeline.py    # Extract → transform → analyze → report → email
├── email_sender.py    # SMTP sender (SSL on port 465, STARTTLS on 587)
├── .env.example       # Template for email settings
└── requirements.txt
```

## Quick start

Requires Python 3.10 or later.

**1. Install dependencies**

```bash
pip install -r requirements.txt
```

**2. Start the mock ticketing platforms** (leave this terminal running)

```bash
python mock_server.py
```

**3. Preview the report** in a second terminal; no email setup needed

```bash
python etl_pipeline.py --dry-run
```

**4. Send the report by email (Gmail)**

Gmail requires an *App Password* rather than your normal password: turn on 2-Step Verification, then create one at <https://myaccount.google.com/apppasswords>.

Copy the template and fill in your address, App Password and recipients once. The pipeline reads `.env` automatically on every run.

```bash
cp .env.example .env
```

```bash
python etl_pipeline.py
```

## Usage

```text
python etl_pipeline.py [--date YYYY-MM-DD] [--dry-run]
```

| Option | Default | Description |
|---|---|---|
| `--date` | yesterday | Sales day to report on; it is compared with the day before. |
| `--dry-run` | off | Print the report without sending email. |

### Configuration (`.env`)

| Variable | Example | Description |
|---|---|---|
| `MAIL_USER` | `you@gmail.com` | Sender address |
| `MAIL_PASS` | 16-character App Password | Not your Gmail login password |
| `MAIL_TO` | `a@example.com,b@example.com` | Recipients, comma-separated |
| `SMTP_HOST` | `smtp.gmail.com` | |
| `SMTP_PORT` | `465` | 465 = SSL, 587 = STARTTLS |
| `API_BASE_URL` | `http://127.0.0.1:5001` | Where the ticketing APIs live |

### Mock API endpoints

All endpoints accept `?date=YYYY-MM-DD` (default: yesterday).

| Endpoint | Returns |
|---|---|
| `GET /api/platform_a/orders` | Platform A orders for the day |
| `GET /api/platform_b/sales` | Platform B orders for the day (different field names and date format) |
| `GET /api/history/daily_total` | Total revenue and order count for the day |

## Roadmap

- [ ] Scheduled daily run (cron / GitHub Actions)
- [ ] Unit tests for cleaning and day-over-day calculations

---

<a id="zh"></a>

# 多平台票务数据自动化汇总与日报推送

[English](#en) | **中文**

一套 ETL 数据管道：每天自动从多个售票平台拉取销售数据，统一不同平台的数据格式，计算环比指标，并通过邮件发送日报。

> **真实成果：** 这套流程的原始版本是我在之前的票务工作中搭建的，**把每天整理销售日报的时间从约 1 小时缩短到 3 分钟**。本仓库是该系统的开源重建版：用 Mock Server 生成逼真的模拟数据代替真实生产 API 和公司数据，在不涉及任何保密信息的前提下完整复现整个流程。

## 要解决的问题

票务专员每天早上需要：

1. 登录多个售票平台，导出前一天的销售数据；
2. 合并字段名、日期格式各不相同的文件；
3. 在表格里计算总数和环比；
4. 整理成文字发给团队。

整个过程每天约 1 小时，而且复制粘贴和公式很容易出错。

## 工作流程

```mermaid
flowchart LR
    A["平台 A 接口<br/>订单"] --> E
    B["平台 B 接口<br/>销售"] --> E
    H["历史接口<br/>前一天汇总"] --> M
    E["抽取<br/>拉取一天的订单"] --> T["转换<br/>统一字段、解析日期、<br/>去除个人信息"]
    T --> M["分析<br/>总数、环比、<br/>按剧目和平台拆分"]
    M --> R["生成日报<br/>纯文本"]
    R --> S["发送邮件<br/>SMTP (Gmail)"]
```

| 步骤 | 做什么 | 代码 |
|---|---|---|
| 抽取 | 从各平台接口拉取一天的订单。某个平台失败时记录下来，不会让整个程序崩溃。 | `extract()` |
| 转换 | 把各平台字段统一成同一套结构（`trans_id` / `order_id` → `Order_ID`，`pay_final` / `total_price` → `Revenue` 等），解析两种日期格式，并去掉日报用不到的字段，包括客户手机号。 | `transform()` |
| 分析 | 收入、订单数、售出票数；与前一天相比的变化百分比；按剧目、按平台的收入拆分。 | `compute_metrics()` |
| 日报与邮件 | 生成纯文本日报，通过 SMTP 发送。 | `format_report()`、`email_sender.py` |

## 日报示例

日报为英文，内容见上方英文部分的 [Sample report](#sample-report)。如果某个平台或前一天数据拉取失败，日报仍会发送，并在顶部加上 **WARNINGS**，说明哪些数字不完整，避免把数据缺失误认为销量下滑。

## 设计要点

- **用配置统一数据结构：** 每个平台的接口地址和字段映射都写在 `PLATFORMS` 字典里，新增平台只需加一项配置，不用改代码。
- **数据最小化：** 客户手机号在清洗阶段就被去除，不会出现在日报中。
- **出错时明确提示：** 网络错误、某个平台缺失、前一天数据缺失，都会给出清楚的提示或日报警告；无法生成日报时程序以非零状态退出。
- **逼真且可复现的模拟数据：** 两个平台的字段名、日期格式、电话格式都不同；演出按每周排期进行（周一休演），可提前 30 天购票，直到开演前都能买。数据按"平台+日期"固定生成，同一天每次返回的订单都一样。
- **密码不写进代码：** 邮箱凭据从本地 `.env` 文件读取，该文件不会提交到 Git。

## 项目结构

```text
.
├── mock_server.py     # 用 Flask 模拟两个售票平台和历史数据接口
├── etl_pipeline.py    # 抽取 → 转换 → 分析 → 生成日报 → 发送邮件
├── email_sender.py    # SMTP 发信（465 端口用 SSL，587 端口用 STARTTLS）
├── .env.example       # 邮箱配置模板
└── requirements.txt
```

## 快速开始

需要 Python 3.10 或以上版本。

**1. 安装依赖**

```bash
pip install -r requirements.txt
```

**2. 启动模拟售票平台**（保持该终端运行）

```bash
python mock_server.py
```

**3. 在另一个终端预览日报**，无需配置邮箱

```bash
python etl_pipeline.py --dry-run
```

**4. 通过邮件发送日报（Gmail）**

Gmail 需要使用"应用专用密码"（App Password），不是登录密码：先开启两步验证，再到 <https://myaccount.google.com/apppasswords> 生成。

复制模板，填写一次邮箱、应用专用密码和收件人即可，之后每次运行都会自动读取 `.env`。

```bash
cp .env.example .env
```

```bash
python etl_pipeline.py
```

## 用法

```text
python etl_pipeline.py [--date YYYY-MM-DD] [--dry-run]
```

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--date` | 昨天 | 要统计的销售日期，并与其前一天对比 |
| `--dry-run` | 关闭 | 只打印日报，不发送邮件 |

### 配置（`.env`）

| 变量 | 示例 | 说明 |
|---|---|---|
| `MAIL_USER` | `you@gmail.com` | 发件邮箱 |
| `MAIL_PASS` | 16 位应用专用密码 | 不是 Gmail 登录密码 |
| `MAIL_TO` | `a@example.com,b@example.com` | 收件人，多个用逗号分隔 |
| `SMTP_HOST` | `smtp.gmail.com` | |
| `SMTP_PORT` | `465` | 465 = SSL，587 = STARTTLS |
| `API_BASE_URL` | `http://127.0.0.1:5001` | 售票平台接口地址 |

### 模拟接口

所有接口都支持 `?date=YYYY-MM-DD`（默认昨天）。

| 接口 | 返回 |
|---|---|
| `GET /api/platform_a/orders` | 平台 A 当天的订单 |
| `GET /api/platform_b/sales` | 平台 B 当天的订单（字段名和日期格式不同） |
| `GET /api/history/daily_total` | 当天的总收入和订单数 |

## 后续计划

- [ ] 每天定时自动运行（cron / GitHub Actions）
- [ ] 为数据清洗和环比计算添加单元测试
