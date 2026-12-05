# Trend Monitor · 信号雷达

轻量热点监控：关键词命中 + 领域简报，DeepSeek 鉴别真伪，Web 站内通知。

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

1. 「监控管理」添加关键词（如 `DeepSeek`）和领域（如 `AI 编程`），并可**删除**列表项。
2. 点击「立即扫描」，在「任务日志」看到 `watch` / `domain` 任务完成。
3. 「热点流」出现带可信度条的情报卡片（需 API Key 有效且有新内容）。
4. 「通知中心」出现命中或领域简报通知；SSE 连接后新通知自动刷新。
5. 重复扫描同一内容不应重复通知（`external_id` 去重）。

## Web 使用说明

- 顶栏标题为 **实时热点雷达**；主导航：**热点流 / 监控管理 / 通知**。
- **手动扫描口令**：仅在 `.env` 配置了 `JOB_TRIGGER_TOKEN` 时需要填写；未配置可留空。
- **删除监控**：删除关键词或领域后，历史 `raw_items` 会保留，仅解除关联，不会清空热点流。

## API 速览

- `GET /api/v1/health`
- `POST /api/v1/watches` · `DELETE /api/v1/watches/{id}`
- `POST /api/v1/domains` · `DELETE /api/v1/domains/{id}`
- `POST /api/v1/jobs/run` `{ "job_type": "all", "token": null }`（可选口令）
- `GET /api/v1/notifications/stream` (SSE)

## 测试

```bash
cd backend && source .venv/bin/activate && pytest -q
```

## 说明

- 邮件/Webhook 通知接口已预留，当前仅站内通知。
- Cursor Agent Skill：`.cursor/skills/trend-monitor/SKILL.md`