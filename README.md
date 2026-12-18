# Automated-Ticket-Sales-Data-Pipeline 
## （Ticket Sales Aggregation & Daily Report Delivery）
## 1. Background

In real-world ticketing operations, there is a common pain point: every morning, ticketing specialists need to log in to multiple ticketing platforms, pull the previous day’s sales data, merge and clean datasets with inconsistent schemas, calculate key metrics such as day-over-day (DoD) growth, and then format a daily report to share with the team.

Because each platform returns data in different formats, doing this manually is not only time-consuming but also error-prone.

To address this repetitive workflow, this project provides a lightweight automation solution:

Automatically fetch multi-platform data → Clean & merge → Compute growth rate and key metrics → Generate daily report → Send via email (schedule-ready/extendable)

Note: Due to data sensitivity and security concerns, this project does not connect to any real production APIs. Instead, a Flask-based Mock Server is used to simulate upstream business systems and reproduce the end-to-end workflow.

## 2.Project Structure

1) mock_server.py: Mock ticketing platform API service (for local demo/testing)  

  Order details for one day:  /api/platform_a/orders   /api/platform_b/sales

  Daily summary (baseline):  /api/history/daily_total

  All endpoints accept ?date=YYYY-MM-DD (default: yesterday).

2) etl_pipeline.py: ETL main pipeline (fetch, clean, merge, analyze, generate report)

3) email_sender.py: Email sender module (SMTP). Email credentials are loaded via environment variables for security.

## 3.How to Run

0）Install dependencies

    pip install -r requirements.txt

1）Start the mock platform server
    
    python mock_server.py

2）Configure email (Gmail)

Gmail requires an App Password instead of your normal password:
turn on 2-Step Verification, then create one at https://myaccount.google.com/apppasswords.

Copy the template and fill in your own values once; the pipeline reads `.env` automatically
(`.env` is in `.gitignore`, so your credentials are never committed):

    cp .env.example .env

3）Run ETL and send the daily report email (reports on yesterday by default)

    python etl_pipeline.py

To preview the report without sending email (no email setup needed):

    python etl_pipeline.py --dry-run

To report on a specific day:

    python etl_pipeline.py --date 2026-01-04


# 多平台票务数据自动化汇总与日报推送
## 1.项目背景
在真实的票务场景中，我们面临着一个痛点：票务专员每天早上需要登录多个不同的售票平台，拉取前一天的销售数据，再把不同格式的数据合并清洗，计算昨日环比等关键指标，最后整理成日报发到工作群。由于各平台数据格式不统一，人工合并数据计算等不仅耗时，还容易出现错误。

为了解决这一“重复性劳动”问题，本项目提供一套轻量级的自动化方案：

自动拉取多平台数据 → 清洗合并 → 计算增长率等指标 → 自动生成日报 → 邮件推送（可扩展定时发送）

说明：考虑到商业数据的敏感性与安全性，本项目没有直接连接真实的生产环境 API。我使用 Flask 构建Mock Server来模拟上游业务系统的行为，完整复现全流程。


## 2.项目结构：
1) mock_server.py：模拟票务平台 API 服务（用于本地演示）
单日明细：/api/platform_a/orders、/api/platform_b/sales   单日汇总：/api/history/daily_total（均支持 ?date=YYYY-MM-DD，默认昨天）

2) etl_pipeline.py：ETL 主流程（拉取、清洗、合并、分析、生成日报）

3) email_sender.py：邮件发送模块（SMTP），使用环境变量读取邮箱配置

## 3.如何运行
0）安装依赖

    pip install -r requirements.txt

1）启动模拟平台
    
    python mock_server.py
2）配置邮箱（Gmail）

Gmail 需要使用“应用专用密码”（App Password），不是登录密码：先开启两步验证，再到 https://myaccount.google.com/apppasswords 生成。

复制模板并填写一次即可，程序会自动读取 `.env`（该文件已在 `.gitignore` 中，不会被上传）：

    cp .env.example .env

3）运行ETL并发送日报邮件（默认统计昨天）

    python etl_pipeline.py

只预览日报、不发邮件（无需配置邮箱）：

    python etl_pipeline.py --dry-run
