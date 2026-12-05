# Trend Monitor · 信号雷达

轻量热点监控：关键词命中 + 领域简报；DeepSeek 做查询扩展与相关性鉴别，Web 站内通知。

文档：[需求分析](./需求分析.md) · [方案设计](./方案设计.md)

## 准备

1. 复制环境变量：

```bash
cp .env.example .env
```

2. 填写密钥：

- `DEEPSEEK_API_KEY` — [DeepSeek Platform](https://platform.deepseek.com/)
- `TWITTERAPI_IO_API_KEY` — [twitterapi.io](https://twitterapi.io/)

3. 调度（可选）：

- `WATCH_INTERVAL_MINUTES=30`（默认每 30 分钟扫描关键词）

## 启动后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## 启动前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 `http://127.0.0.1:5173`。

若页面空白，先关掉所有旧的 `npm run dev` 进程，再执行：

```bash
cd frontend && rm -rf node_modules/.vite && npm install && npm run dev
```

然后 **强制刷新**（Mac：`Cmd+Shift+R`）。

## 验收清单

1. 「监控管理」添加关键词（如 `DeepSeek`）和领域（如 `AI 编程`）；关键词可**开关**暂停监控，也可**删除**。
2. 点击「立即扫描」，在「任务日志」看到 `watch` / `domain` 任务完成。
3. 「热点流」顶部有统计卡；支持筛选、排序与分页；卡片含发布/抓取时间，X/B 站互动数据（新入库条目）、官号与 UP 主展示。
4. 「通知中心」支持分页、未读/已读筛选、单条删除与清空；SSE 连接后新通知自动刷新。
5. 重复扫描同一内容不应重复通知（`external_id` 去重）；清空热点流后同一链接通常不会再次进入流（`raw_items` 去重保留）。

## Web 使用说明

- 顶栏标题为 **实时热点雷达**；主导航：**热点流 / 监控管理 / 通知**。
- **手动扫描口令**：仅在 `.env` 配置了 `JOB_TRIGGER_TOKEN` 时需要填写；未配置可留空。
- **暂停 vs 删除**：关闭关键词开关后定时任务不再扫描该词，配置仍保留；删除关键词或领域后，历史 `raw_items` 会保留并解除关联。
- **清理**：热点流「移出/清空」只删鉴别展示层；通知可单删或一键清空。

## API 速览

- `GET /api/v1/health` · `GET /api/v1/stats`
- `POST /api/v1/watches` · `PATCH /api/v1/watches/{id}` · `DELETE /api/v1/watches/{id}`
- `POST /api/v1/domains` · `DELETE /api/v1/domains/{id}`
- `GET /api/v1/feed`（分页与筛选）· `DELETE /api/v1/feed/{id}` · `DELETE /api/v1/feed`
- `GET /api/v1/notifications`（分页）· `DELETE /api/v1/notifications/{id}` · `DELETE /api/v1/notifications`
- `POST /api/v1/jobs/run` `{ "job_type": "all", "token": null }`（可选口令）
- `GET /api/v1/notifications/stream` (SSE)

## 测试

```bash
cd backend && source .venv/bin/activate && pytest -q
```

## Agent Skill

本仓库提供可携带的 **Agent Skill**，用于对话中按需做热点扫描（仅使用 Skill 的用户无需本地跑 Web 应用、也无需配置本项目的 API Key）。将 [`skills/trend-monitor/`](../skills/trend-monitor/) 安装到你所用 Agent 的 skills 目录即可，**文件夹名请保持 `trend-monitor`**（例如 Cursor、Claude Code 等各自约定的个人 skills 路径）。

## 说明

- 邮件/Webhook 通知接口已预留，当前仅站内通知。
- 需要定时轮询与持久化热点库时，请使用 Web 应用及 `/api/v1` REST API。