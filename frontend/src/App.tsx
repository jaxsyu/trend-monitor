import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { api, type Domain, type FeedItem, type FeedSort, type Notification, type Watch } from './api'
import { BackgroundGradient } from './components/aceternity/BackgroundGradient'
import { CardSpotlight } from './components/aceternity/CardSpotlight'
import { MovingBorderButton } from './components/aceternity/MovingBorderButton'
import { Spotlight } from './components/aceternity/Spotlight'
import { cn } from './lib/utils'

type Tab = 'radar' | 'outpost' | 'alerts'

const SOURCE_LABELS: Record<string, string> = {
  x: 'X / Twitter',
  rss: 'RSS',
  web_search: '网页搜索',
  search_news: '新闻搜索',
  search_weibo: '微博',
  search_bilibili: '哔哩哔哩',
  bilibili: '哔哩哔哩',
}

function sourceLabel(source: string) {
  return SOURCE_LABELS[source] ?? source
}

function formatPublished(iso: string | null | undefined, missing = '未标注') {
  if (!iso) return missing
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return missing
  return d.toLocaleString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatCount(n: number | null | undefined) {
  if (n == null || Number.isNaN(n)) return null
  if (n >= 100_000_000) return `${(n / 100_000_000).toFixed(1).replace(/\.0$/, '')}亿`
  if (n >= 10_000) return `${(n / 10_000).toFixed(1).replace(/\.0$/, '')}万`
  return n.toLocaleString('zh-CN')
}

type MetricChip = { key: string; label: string; value: string }

function engagementChips(source: string, engagement: FeedItem['engagement']): MetricChip[] {
  if (!engagement) return []
  const e = engagement
  const push = (chips: MetricChip[], key: keyof NonNullable<FeedItem['engagement']>, label: string) => {
    const formatted = formatCount(e[key] as number | null | undefined)
    if (formatted != null) chips.push({ key, label, value: formatted })
  }
  const chips: MetricChip[] = []
  if (source === 'x') {
    push(chips, 'views', '浏览')
    push(chips, 'likes', '赞')
    push(chips, 'retweets', '转')
    push(chips, 'replies', '评')
  } else if (source === 'bilibili' || source === 'search_bilibili') {
    push(chips, 'views', '播放')
    push(chips, 'likes', '赞')
    push(chips, 'danmaku', '弹幕')
    push(chips, 'favorites', '藏')
    push(chips, 'coins', '币')
  }
  return chips
}

function EngagementRow({ source, engagement }: { source: string; engagement: FeedItem['engagement'] }) {
  const chips = engagementChips(source, engagement)
  if (chips.length === 0) return null
  return (
    <div className="flex flex-wrap gap-1.5 mt-2">
      {chips.map((c) => (
        <span
          key={c.key}
          className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded-md bg-slate-800/80 text-slate-300 border border-white/[0.06]"
        >
          <span className="text-slate-500">{c.label}</span>
          <span>{c.value}</span>
        </span>
      ))}
    </div>
  )
}

const TABS: { id: Tab; label: string; hint: string }[] = [
  { id: 'radar', label: '热点流', hint: '先看这里' },
  { id: 'outpost', label: '监控管理', hint: '关键词与领域' },
  { id: 'alerts', label: '通知', hint: '第一时间提醒' },
]

function RelevanceBar({ score }: { score: number }) {
  const pct = Math.round(score * 100)
  const tone =
    score >= 0.75 ? 'from-cyan-400 to-cyan-300' : score >= 0.5 ? 'from-amber-400 to-amber-300' : 'from-rose-400 to-rose-300'
  return (
    <div className="mt-3">
      <div className="flex items-center justify-between text-[11px] text-slate-400 font-mono">
        <span>相关性</span>
        <span className="text-slate-300">{pct}%</span>
      </div>
      <div className="h-1 mt-1.5 rounded-full bg-slate-800 overflow-hidden">
        <div className={cn('h-full rounded-full bg-gradient-to-r', tone)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function FeedCard({ item, onRemove }: { item: FeedItem; onRemove?: (id: number) => void }) {
  return (
    <CardSpotlight className="p-4 md:p-5 relative">
      <div className="flex flex-wrap gap-2 items-center">
        <span className="text-[10px] uppercase tracking-wider font-mono text-cyan-400/90 bg-cyan-400/10 px-2 py-0.5 rounded-md">
          {sourceLabel(item.source)}
        </span>
        {item.watch_keyword && (
          <span className="text-[11px] text-violet-300 font-medium">#{item.watch_keyword}</span>
        )}
        {item.domain_name && <span className="text-[11px] text-slate-400">@{item.domain_name}</span>}
        {item.author && (item.source === 'x' || item.source === 'bilibili' || item.source === 'search_bilibili') && (
          <span className="text-[11px] text-emerald-300/90">
            {item.source === 'x' ? `@${item.author.replace(/^@/, '')}` : item.author}
          </span>
        )}
        {item.is_official && (
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-amber-400/15 text-amber-300 border border-amber-400/20">
            官号
          </span>
        )}
        {item.keyword_mentioned !== undefined && (
          <span
            className={cn(
              'text-[10px] font-mono px-2 py-0.5 rounded',
              item.keyword_mentioned ? 'bg-violet-400/15 text-violet-300' : 'bg-slate-700/50 text-slate-400',
            )}
          >
            {item.keyword_mentioned ? '含关键词字面' : '关联命中'}
          </span>
        )}
      </div>
      <p className="text-[11px] text-slate-500 font-mono mt-2 flex flex-wrap gap-x-3 gap-y-1">
        <span>发布 {formatPublished(item.published_at, '未标注（检索结果）')}</span>
        {item.fetched_at && (
          <span className="text-slate-600">抓取 {formatPublished(item.fetched_at)}</span>
        )}
      </p>
      <EngagementRow source={item.source} engagement={item.engagement} />
      <h3 className="font-display text-lg md:text-xl font-semibold text-slate-50 mt-1 leading-snug">{item.title}</h3>
      {item.summary_zh && <p className="text-sm text-slate-400 mt-2 leading-relaxed">{item.summary_zh}</p>}
      {item.relation_zh && (
        <p className="text-sm text-slate-300/90 mt-2 leading-relaxed border-l-2 border-cyan-500/30 pl-3">
          {item.relation_zh}
        </p>
      )}
      <RelevanceBar score={item.relevance_score} />
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
        <a
          href={item.url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1 text-xs font-medium text-cyan-400 hover:text-cyan-300 transition-colors"
        >
          打开原文继续深挖 →
        </a>
        {onRemove && (
          <button
            type="button"
            onClick={() => onRemove(item.id)}
            className="text-[11px] px-2.5 py-1 rounded-md text-slate-500 border border-white/[0.06] hover:text-rose-300 hover:border-rose-500/25 transition-colors"
          >
            移出热点流
          </button>
        )}
      </div>
    </CardSpotlight>
  )
}

function NotificationCard({
  note,
  onRead,
  onDelete,
}: {
  note: Notification
  onRead: (id: number) => void
  onDelete: (id: number) => void
}) {
  return (
    <CardSpotlight
      className={cn('p-4', note.read ? 'opacity-75' : 'border-cyan-500/20 shadow-[0_0_24px_-12px_rgba(34,211,238,0.35)]')}
    >
      <div className="flex justify-between gap-3">
        <div className="min-w-0">
          {!note.read && (
            <span className="inline-block text-[10px] font-mono text-cyan-300 bg-cyan-400/10 px-2 py-0.5 rounded mb-2">
              新
            </span>
          )}
          <p className="text-[10px] font-mono uppercase tracking-wider text-slate-500">{note.kind}</p>
          <h3 className="font-display font-semibold text-slate-100 mt-1">{note.title}</h3>
          <p className="text-sm text-slate-400 mt-2 whitespace-pre-wrap leading-relaxed">{note.body}</p>
          {note.url && (
            <a
              className="text-xs text-cyan-400 mt-2 inline-block hover:text-cyan-300"
              href={note.url}
              target="_blank"
              rel="noreferrer"
            >
              查看链接
            </a>
          )}
        </div>
        <div className="shrink-0 flex flex-col gap-1.5">
          {!note.read && (
            <button
              type="button"
              onClick={() => onRead(note.id)}
              className="h-9 px-3 rounded-lg border border-white/10 text-xs text-slate-300 hover:bg-white/5 hover:border-cyan-500/30 transition-colors"
            >
              标为已读
            </button>
          )}
          <button
            type="button"
            onClick={() => onDelete(note.id)}
            className="h-9 px-3 rounded-lg border border-white/[0.06] text-xs text-slate-500 hover:text-rose-300 hover:border-rose-500/25 transition-colors"
          >
            删除
          </button>
        </div>
      </div>
    </CardSpotlight>
  )
}

function ManageRow({
  label,
  meta,
  enabled = true,
  onToggle,
  toggling,
  onDelete,
  deleting,
}: {
  label: string
  meta?: string
  enabled?: boolean
  onToggle?: () => void
  toggling?: boolean
  onDelete: () => void
  deleting: boolean
}) {
  return (
    <li
      className={cn(
        'flex items-center gap-2 rounded-lg border border-white/[0.06] bg-slate-900/40 px-3 py-2',
        !enabled && 'opacity-70',
      )}
    >
      <div className="min-w-0 flex-1">
        <p className={cn('text-sm truncate', enabled ? 'text-slate-100' : 'text-slate-500')}>{label}</p>
        {meta && <p className="text-[11px] text-slate-500 truncate mt-0.5">{meta}</p>}
        {!enabled && <p className="text-[10px] text-amber-400/80 mt-0.5">已暂停监控</p>}
      </div>
      {onToggle && (
        <button
          type="button"
          role="switch"
          aria-checked={enabled}
          disabled={toggling}
          onClick={onToggle}
          className={cn(
            'shrink-0 w-10 h-6 rounded-full border transition-colors relative disabled:opacity-40',
            enabled ? 'bg-cyan-500/30 border-cyan-500/40' : 'bg-slate-800 border-white/10',
          )}
          aria-label={enabled ? '关闭监控' : '开启监控'}
        >
          <span
            className={cn(
              'absolute top-0.5 w-5 h-5 rounded-full bg-slate-100 shadow transition-transform',
              enabled ? 'left-[18px]' : 'left-0.5',
            )}
          />
        </button>
      )}
      <button
        type="button"
        onClick={onDelete}
        disabled={deleting}
        className="shrink-0 text-xs px-2.5 py-1.5 rounded-md text-rose-300/90 border border-rose-500/20 hover:bg-rose-500/10 disabled:opacity-40 transition-colors"
        aria-label={`删除 ${label}`}
      >
        删除
      </button>
    </li>
  )
}

function StatCard({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <CardSpotlight className="p-4">
      <p className="text-[11px] font-mono uppercase tracking-wider text-slate-500">{label}</p>
      <p className="font-display text-2xl font-semibold text-white mt-1 tabular-nums">{value}</p>
      {hint && <p className="text-[10px] text-slate-600 mt-1">{hint}</p>}
    </CardSpotlight>
  )
}

function PaginationBar({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number
  pageSize: number
  total: number
  onPage: (p: number) => void
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize))
  if (totalPages <= 1) return null
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400 font-mono">
      <span>
        第 {page} / {totalPages} 页 · 共 {total} 条
      </span>
      <div className="flex gap-1">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPage(page - 1)}
          className="px-3 py-1.5 rounded-lg border border-white/10 disabled:opacity-30 hover:bg-white/5"
        >
          上一页
        </button>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPage(page + 1)}
          className="px-3 py-1.5 rounded-lg border border-white/10 disabled:opacity-30 hover:bg-white/5"
        >
          下一页
        </button>
      </div>
    </div>
  )
}

const FEED_SOURCE_OPTIONS = Object.entries(SOURCE_LABELS)

const FEED_SORT_OPTIONS: { value: FeedSort; label: string }[] = [
  { value: 'fetched_desc', label: '抓取时间 ↓' },
  { value: 'fetched_asc', label: '抓取时间 ↑' },
  { value: 'published_desc', label: '发布时间 ↓' },
  { value: 'published_asc', label: '发布时间 ↑' },
  { value: 'relevance_desc', label: '相关性 ↓' },
  { value: 'relevance_asc', label: '相关性 ↑' },
]

export default function App() {
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('radar')
  const [kw, setKw] = useState('')
  const [domainName, setDomainName] = useState('')
  const [domainScope, setDomainScope] = useState('')
  const [jobToken, setJobToken] = useState('')
  const [showTokenField, setShowTokenField] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [deletingWatchId, setDeletingWatchId] = useState<number | null>(null)
  const [deletingDomainId, setDeletingDomainId] = useState<number | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<
    { type: 'watch'; id: number; label: string } | { type: 'domain'; id: number; label: string } | null
  >(null)
  const [confirmClear, setConfirmClear] = useState<'feed' | 'notifications' | null>(null)
  const [feedPage, setFeedPage] = useState(1)
  const [feedSource, setFeedSource] = useState('')
  const [feedKeyword, setFeedKeyword] = useState('')
  const [feedTodayOnly, setFeedTodayOnly] = useState(false)
  const [feedMinRel, setFeedMinRel] = useState('')
  const [feedSort, setFeedSort] = useState<FeedSort>('fetched_desc')
  const [notifPage, setNotifPage] = useState(1)
  const [notifReadFilter, setNotifReadFilter] = useState<'all' | 'unread' | 'read'>('all')
  const [togglingWatchId, setTogglingWatchId] = useState<number | null>(null)

  const feedQuery = useMemo(
    () => ({
      page: feedPage,
      page_size: 20,
      source: feedSource || undefined,
      watch_keyword: feedKeyword || undefined,
      today_only: feedTodayOnly,
      min_relevance: feedMinRel ? Number(feedMinRel) : undefined,
      sort: feedSort,
    }),
    [feedPage, feedSource, feedKeyword, feedTodayOnly, feedMinRel, feedSort],
  )

  const notifQuery = useMemo(
    () => ({ page: notifPage, page_size: 20, read_filter: notifReadFilter }),
    [notifPage, notifReadFilter],
  )

  const health = useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 60_000 })
  const stats = useQuery({ queryKey: ['stats'], queryFn: api.stats, refetchInterval: 30_000 })
  const watches = useQuery({ queryKey: ['watches'], queryFn: api.watches })
  const domains = useQuery({ queryKey: ['domains'], queryFn: api.domains })
  const feed = useQuery({
    queryKey: ['feed', feedQuery],
    queryFn: () => api.feed(feedQuery),
    refetchInterval: 30_000,
  })
  const notifications = useQuery({
    queryKey: ['notifications', notifQuery],
    queryFn: () => api.notifications(notifQuery),
    refetchInterval: 15_000,
  })
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: api.jobs, refetchInterval: 30_000 })

  const unreadCount = stats.data?.notifications_unread ?? 0

  const invalidateFeed = () => {
    qc.invalidateQueries({ queryKey: ['feed'] })
    qc.invalidateQueries({ queryKey: ['stats'] })
  }

  const invalidateNotifications = () => {
    qc.invalidateQueries({ queryKey: ['notifications'] })
    qc.invalidateQueries({ queryKey: ['stats'] })
  }

  useEffect(() => {
    const es = new EventSource('/api/v1/notifications/stream')
    es.onmessage = () => {
      qc.invalidateQueries({ queryKey: ['notifications'] })
      qc.invalidateQueries({ queryKey: ['feed'] })
      qc.invalidateQueries({ queryKey: ['stats'] })
    }
    return () => es.close()
  }, [qc])

  const invalidateMonitor = () => {
    qc.invalidateQueries({ queryKey: ['watches'] })
    qc.invalidateQueries({ queryKey: ['domains'] })
  }

  const createWatch = useMutation({
    mutationFn: () => api.createWatch(kw.trim()),
    onSuccess: () => {
      setKw('')
      invalidateMonitor()
      qc.invalidateQueries({ queryKey: ['stats'] })
    },
  })

  const deleteWatch = useMutation({
    mutationFn: (id: number) => api.deleteWatch(id),
    onMutate: (id) => setDeletingWatchId(id),
    onSuccess: () => {
      setActionError(null)
      invalidateMonitor()
      qc.invalidateQueries({ queryKey: ['stats'] })
    },
    onError: (err: Error) => setActionError(err.message || '删除关键词失败'),
    onSettled: () => setDeletingWatchId(null),
  })

  const patchWatch = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) => api.patchWatch(id, { enabled }),
    onMutate: ({ id }) => setTogglingWatchId(id),
    onSuccess: () => {
      setActionError(null)
      invalidateMonitor()
      qc.invalidateQueries({ queryKey: ['stats'] })
    },
    onError: (err: Error) => setActionError(err.message || '更新关键词失败'),
    onSettled: () => setTogglingWatchId(null),
  })

  const createDomain = useMutation({
    mutationFn: () =>
      api.createDomain({
        name: domainName.trim(),
        query_scope: domainScope.trim(),
        interval_minutes: 120,
      }),
    onSuccess: () => {
      setDomainName('')
      setDomainScope('')
      invalidateMonitor()
    },
  })

  const deleteDomain = useMutation({
    mutationFn: (id: number) => api.deleteDomain(id),
    onMutate: (id) => setDeletingDomainId(id),
    onSuccess: () => {
      setActionError(null)
      invalidateMonitor()
    },
    onError: (err: Error) => setActionError(err.message || '删除领域失败'),
    onSettled: () => setDeletingDomainId(null),
  })

  const runJobs = useMutation({
    mutationFn: () => api.runJobs('all', jobToken || undefined),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      invalidateFeed()
      invalidateNotifications()
      qc.invalidateQueries({ queryKey: ['health'] })
    },
  })

  const markRead = useMutation({
    mutationFn: (id: number) => api.markRead(id),
    onSuccess: () => invalidateNotifications(),
  })

  const deleteFeedItem = useMutation({
    mutationFn: (id: number) => api.deleteFeedItem(id),
    onSuccess: () => invalidateFeed(),
  })

  const clearFeed = useMutation({
    mutationFn: () => api.clearFeed(),
    onSuccess: () => {
      setFeedPage(1)
      invalidateFeed()
    },
  })

  const deleteNotification = useMutation({
    mutationFn: (id: number) => api.deleteNotification(id),
    onSuccess: () => invalidateNotifications(),
  })

  const clearNotifications = useMutation({
    mutationFn: () => api.clearNotifications(),
    onSuccess: () => {
      setNotifPage(1)
      invalidateNotifications()
    },
  })

  const resetFeedFilters = () => {
    setFeedPage(1)
    setFeedSource('')
    setFeedKeyword('')
    setFeedTodayOnly(false)
    setFeedMinRel('')
    setFeedSort('fetched_desc')
  }

  return (
    <div className="relative min-h-screen">
      <Spotlight />
      <div className="relative z-10">
        <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-neutral-950/75 backdrop-blur-xl">
          <div className="max-w-6xl mx-auto px-4 py-4 flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-[11px] font-mono text-cyan-500/80 tracking-wide">为创作者抢时间</p>
              <h1 className="font-display text-2xl md:text-3xl font-bold text-white tracking-tight">
                实时热点雷达
              </h1>
              <p className="text-sm text-slate-400 mt-1 max-w-md">
                少刷噪音，多抓值得分享的变更——发现、鉴别、通知，一条龙。
              </p>
            </div>
            <button
              type="button"
              onClick={() => setTab('alerts')}
              className="relative mt-1 rounded-xl border border-white/10 bg-slate-900/80 px-4 py-2.5 text-sm text-slate-200 hover:border-cyan-500/30 transition-colors min-h-[44px]"
            >
              通知
              {unreadCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 min-w-5 h-5 px-1 rounded-full bg-cyan-400 text-neutral-950 text-[10px] font-bold grid place-items-center">
                  {unreadCount}
                </span>
              )}
            </button>
          </div>
          <nav className="max-w-6xl mx-auto px-4 pb-3 flex flex-wrap gap-2" aria-label="主导航">
            {TABS.map(({ id, label, hint }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={cn(
                  'min-h-[44px] px-4 py-2 rounded-xl text-sm transition-colors border text-left',
                  tab === id
                    ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-50'
                    : 'border-transparent bg-slate-900/50 text-slate-400 hover:text-slate-200 hover:bg-slate-800/60',
                )}
              >
                <span className="font-medium">{label}</span>
                <span className="hidden sm:inline text-slate-500 text-xs ml-2">· {hint}</span>
              </button>
            ))}
          </nav>
        </header>

        <main className="max-w-6xl mx-auto px-4 py-6 lg:py-8 grid lg:grid-cols-[minmax(0,280px)_1fr] gap-6 lg:gap-8">
          <aside className="space-y-4 lg:sticky lg:top-36 lg:self-start">
            <BackgroundGradient animate className="bg-neutral-950/90 p-4 border border-white/[0.06]">
              <h2 className="font-display text-sm font-semibold text-slate-100">扫描状态</h2>
              <dl className="mt-3 space-y-2 text-xs text-slate-400">
                <div className="flex justify-between gap-2">
                  <dt>关键词轮询</dt>
                  <dd className="font-mono text-slate-300">每 {health.data?.watch_interval_minutes ?? '—'} 分钟</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>上次任务</dt>
                  <dd className="font-mono text-slate-300">{health.data?.last_watch_job?.status ?? '—'}</dd>
                </div>
              </dl>
              <div className="mt-4 space-y-2">
                <MovingBorderButton onClick={() => runJobs.mutate()} disabled={runJobs.isPending}>
                  {runJobs.isPending ? '正在拉取信号…' : '立即扫描全网信号'}
                </MovingBorderButton>
                <button
                  type="button"
                  onClick={() => setShowTokenField((v) => !v)}
                  className="w-full text-[11px] text-slate-500 hover:text-slate-400 py-1"
                >
                  {showTokenField ? '收起口令' : '后端开了扫描口令？点这里填写'}
                </button>
                {showTokenField && (
                  <div className="space-y-1">
                    <input
                      value={jobToken}
                      onChange={(e) => setJobToken(e.target.value)}
                      placeholder="手动扫描口令（.env 未配置可留空）"
                      className="w-full rounded-lg bg-slate-900 border border-white/10 px-3 py-2 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-cyan-500/40"
                    />
                    <p className="text-[10px] leading-relaxed text-slate-500">
                      若在服务端设置了 <span className="font-mono text-slate-400">JOB_TRIGGER_TOKEN</span>
                      ，手动扫描时需填写同一口令，防止他人误触发。
                    </p>
                  </div>
                )}
              </div>
            </BackgroundGradient>

            <section className="rounded-xl border border-white/[0.06] bg-slate-900/40 p-4">
              <h2 className="text-xs font-mono uppercase tracking-wider text-slate-500">当前监控</h2>
              <ul className="mt-2 space-y-1 text-sm text-slate-300 max-h-36 overflow-y-auto">
                {(watches.data || []).length === 0 && (domains.data || []).length === 0 && (
                  <li className="text-xs text-slate-500 py-2">还没有监控项</li>
                )}
                {(watches.data || []).map((w: Watch) => (
                  <li key={w.id} className={cn('truncate', !w.enabled && 'text-slate-600')}>
                    <span className="text-violet-400">#</span>
                    {w.keyword}
                    {!w.enabled && <span className="text-[10px] text-amber-500/80 ml-1">停</span>}
                  </li>
                ))}
                {(domains.data || []).map((d: Domain) => (
                  <li key={d.id} className="truncate">
                    <span className="text-cyan-500">@</span>
                    {d.name}
                  </li>
                ))}
              </ul>
            </section>
          </aside>

          <section className="min-w-0">
            {tab === 'radar' && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <StatCard label="热点总数" value={stats.data?.feed_total ?? '—'} />
                  <StatCard label="今日新增" value={stats.data?.feed_today ?? '—'} hint="按鉴别入库（北京时间自然日）" />
                  <StatCard
                    label="关键词（启用）"
                    value={stats.data?.watches_enabled ?? '—'}
                    hint={
                      stats.data && stats.data.watches_total > stats.data.watches_enabled
                        ? `共 ${stats.data.watches_total} 个含已暂停`
                        : undefined
                    }
                  />
                </div>
                <RadarFeedHeader
                  unread={unreadCount}
                  total={feed.data?.total ?? 0}
                  onClear={() => setConfirmClear('feed')}
                  clearing={clearFeed.isPending}
                />
                <div className="rounded-xl border border-white/[0.06] bg-slate-900/30 p-3 space-y-3">
                  <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    <label className="text-[11px] text-slate-500">
                      来源
                      <select
                        value={feedSource}
                        onChange={(e) => {
                          setFeedPage(1)
                          setFeedSource(e.target.value)
                        }}
                        className="mt-1 w-full rounded-lg bg-slate-900 border border-white/10 px-2 py-2 text-xs text-slate-200"
                      >
                        <option value="">全部</option>
                        {FEED_SOURCE_OPTIONS.map(([k, label]) => (
                          <option key={k} value={k}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="text-[11px] text-slate-500">
                      关联关键词
                      <select
                        value={feedKeyword}
                        onChange={(e) => {
                          setFeedPage(1)
                          setFeedKeyword(e.target.value)
                        }}
                        className="mt-1 w-full rounded-lg bg-slate-900 border border-white/10 px-2 py-2 text-xs text-slate-200"
                      >
                        <option value="">全部</option>
                        {(watches.data || []).map((w) => (
                          <option key={w.id} value={w.keyword}>
                            {w.keyword}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="text-[11px] text-slate-500">
                      排序
                      <select
                        value={feedSort}
                        onChange={(e) => {
                          setFeedPage(1)
                          setFeedSort(e.target.value as FeedSort)
                        }}
                        className="mt-1 w-full rounded-lg bg-slate-900 border border-white/10 px-2 py-2 text-xs text-slate-200"
                      >
                        {FEED_SORT_OPTIONS.map((o) => (
                          <option key={o.value} value={o.value}>
                            {o.label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="text-[11px] text-slate-500">
                      最低相关性
                      <select
                        value={feedMinRel}
                        onChange={(e) => {
                          setFeedPage(1)
                          setFeedMinRel(e.target.value)
                        }}
                        className="mt-1 w-full rounded-lg bg-slate-900 border border-white/10 px-2 py-2 text-xs text-slate-200"
                      >
                        <option value="">不限</option>
                        <option value="0.5">≥ 50%</option>
                        <option value="0.7">≥ 70%</option>
                        <option value="0.85">≥ 85%</option>
                      </select>
                    </label>
                    <label className="flex items-center gap-2 text-xs text-slate-400 sm:col-span-2 lg:col-span-2 mt-4 sm:mt-6">
                      <input
                        type="checkbox"
                        checked={feedTodayOnly}
                        onChange={(e) => {
                          setFeedPage(1)
                          setFeedTodayOnly(e.target.checked)
                        }}
                        className="rounded border-white/20"
                      />
                      仅今日新增
                    </label>
                  </div>
                  <button
                    type="button"
                    onClick={resetFeedFilters}
                    className="text-[11px] text-slate-500 hover:text-cyan-400"
                  >
                    重置筛选
                  </button>
                </div>
                <PaginationBar
                  page={feed.data?.page ?? feedPage}
                  pageSize={feed.data?.page_size ?? 20}
                  total={feed.data?.total ?? 0}
                  onPage={setFeedPage}
                />
                <div className="space-y-3">
                  {(feed.data?.items || []).map((item) => (
                    <FeedCard
                      key={item.id}
                      item={item}
                      onRemove={(id) => deleteFeedItem.mutate(id)}
                    />
                  ))}
                  {(feed.data?.items || []).length === 0 && (
                    <CardSpotlight className="p-8 text-center">
                      <p className="font-display text-lg text-slate-200">目前还没有命中</p>
                      <p className="text-sm text-slate-500 mt-2">
                        去「监控管理」加几个你在跟的关键词，或点左侧「立即扫描」。
                      </p>
                    </CardSpotlight>
                  )}
                </div>
                <PaginationBar
                  page={feed.data?.page ?? feedPage}
                  pageSize={feed.data?.page_size ?? 20}
                  total={feed.data?.total ?? 0}
                  onPage={setFeedPage}
                />
              </div>
            )}

            {tab === 'outpost' && (
              <div className="space-y-6">
                {actionError && (
                  <div className="rounded-lg border border-rose-500/30 bg-rose-950/30 px-3 py-2 text-xs text-rose-200">
                    {actionError}
                  </div>
                )}
                <CardSpotlight className="p-5">
                  <h2 className="font-display text-lg font-semibold text-white">关键词</h2>
                  <p className="text-xs text-slate-500 mt-1">模型名、产品名、你准备在内容里写的那个词。</p>
                  <div className="mt-4 flex flex-col sm:flex-row gap-2">
                    <input
                      value={kw}
                      onChange={(e) => setKw(e.target.value)}
                      placeholder="例如 DeepSeek、Claude、Cursor"
                      className="flex-1 rounded-lg bg-slate-900/80 border border-white/10 px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-500/40"
                      onKeyDown={(e) => e.key === 'Enter' && kw.trim() && createWatch.mutate()}
                    />
                    <button
                      type="button"
                      onClick={() => createWatch.mutate()}
                      disabled={!kw.trim() || createWatch.isPending}
                      className="rounded-lg bg-cyan-500 text-neutral-950 font-semibold px-5 py-2.5 text-sm hover:bg-cyan-400 disabled:opacity-40 min-h-[44px]"
                    >
                      添加
                    </button>
                  </div>
                  <ul className="mt-4 space-y-2">
                    {(watches.data || []).map((w) => (
                      <ManageRow
                        key={w.id}
                        label={`# ${w.keyword}`}
                        enabled={w.enabled}
                        toggling={togglingWatchId === w.id}
                        onToggle={() => patchWatch.mutate({ id: w.id, enabled: !w.enabled })}
                        onDelete={() => setConfirmDelete({ type: 'watch', id: w.id, label: w.keyword })}
                        deleting={deletingWatchId === w.id}
                      />
                    ))}
                    {(watches.data || []).length === 0 && (
                      <p className="text-xs text-slate-500">暂无关键词</p>
                    )}
                  </ul>
                </CardSpotlight>

                <CardSpotlight className="p-5">
                  <h2 className="font-display text-lg font-semibold text-white">领域热点</h2>
                  <p className="text-xs text-slate-500 mt-1">定期产出简报，帮你看一片战场而不是一个词。</p>
                  <div className="mt-4 grid gap-2 sm:grid-cols-2">
                    <input
                      value={domainName}
                      onChange={(e) => setDomainName(e.target.value)}
                      placeholder="名称，如 AI 编程"
                      className="rounded-lg bg-slate-900/80 border border-white/10 px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-500/40"
                    />
                    <input
                      value={domainScope}
                      onChange={(e) => setDomainScope(e.target.value)}
                      placeholder="检索语义，如 AI coding agents"
                      className="sm:col-span-2 rounded-lg bg-slate-900/80 border border-white/10 px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-500/40"
                    />
                    <button
                      type="button"
                      onClick={() => createDomain.mutate()}
                      disabled={!domainName.trim() || !domainScope.trim() || createDomain.isPending}
                      className="sm:col-span-2 rounded-lg border border-cyan-500/30 text-cyan-100 py-2.5 text-sm hover:bg-cyan-500/10 disabled:opacity-40 min-h-[44px]"
                    >
                      添加领域（默认每 2 小时简报）
                    </button>
                  </div>
                  <ul className="mt-4 space-y-2">
                    {(domains.data || []).map((d) => (
                      <ManageRow
                        key={d.id}
                        label={`@ ${d.name}`}
                        meta={d.query_scope}
                        onDelete={() => setConfirmDelete({ type: 'domain', id: d.id, label: d.name })}
                        deleting={deletingDomainId === d.id}
                      />
                    ))}
                    {(domains.data || []).length === 0 && (
                      <p className="text-xs text-slate-500">暂无领域</p>
                    )}
                  </ul>
                </CardSpotlight>

                <section className="rounded-xl border border-white/[0.06] bg-slate-900/30 p-4">
                  <h2 className="font-display text-sm font-semibold text-slate-200">任务日志</h2>
                  <ul className="mt-3 space-y-2 max-h-56 overflow-y-auto font-mono text-[11px] text-slate-500">
                    {(jobs.data || []).map((j) => (
                      <li key={j.id} className="border-b border-white/[0.04] pb-2 last:border-0">
                        <span className="text-slate-400">#{j.id}</span> {j.job_type} ·{' '}
                        <span className={j.status === 'success' ? 'text-emerald-500/90' : 'text-amber-500/90'}>
                          {j.status}
                        </span>
                      </li>
                    ))}
                  </ul>
                </section>
              </div>
            )}

            {tab === 'alerts' && (
              <div className="space-y-3">
                <AlertsToolbar
                  unreadCount={unreadCount}
                  readFilter={notifReadFilter}
                  onReadFilterChange={(f) => {
                    setNotifPage(1)
                    setNotifReadFilter(f)
                  }}
                  onReadAll={() => api.markAllRead().then(() => invalidateNotifications())}
                  onClear={() => setConfirmClear('notifications')}
                  clearing={clearNotifications.isPending}
                />
                <PaginationBar
                  page={notifications.data?.page ?? notifPage}
                  pageSize={notifications.data?.page_size ?? 20}
                  total={notifications.data?.total ?? 0}
                  onPage={setNotifPage}
                />
                {(notifications.data?.items || []).map((n) => (
                  <NotificationCard
                    key={n.id}
                    note={n}
                    onRead={(id) => markRead.mutate(id)}
                    onDelete={(id) => deleteNotification.mutate(id)}
                  />
                ))}
                {(notifications.data?.items || []).length === 0 && (
                  <CardSpotlight className="p-8 text-center text-sm text-slate-500">暂无通知</CardSpotlight>
                )}
                <PaginationBar
                  page={notifications.data?.page ?? notifPage}
                  pageSize={notifications.data?.page_size ?? 20}
                  total={notifications.data?.total ?? 0}
                  onPage={setNotifPage}
                />
              </div>
            )}
          </section>
        </main>
      </div>

      {confirmClear && (
        <div
          role="presentation"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
          onClick={() => setConfirmClear(null)}
        >
          <CardSpotlight className="w-full max-w-sm p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="font-display font-semibold text-white">
              {confirmClear === 'feed' ? '清空热点流？' : '清空全部通知？'}
            </h3>
            <p className="text-sm text-slate-400 mt-2">
              {confirmClear === 'feed'
                ? '将移除当前热点流中的全部条目（保留底层去重记录，同一链接通常不会再次进入流）。此操作不可撤销。'
                : '将永久删除所有通知记录。此操作不可撤销。'}
            </p>
            <div className="mt-4 flex gap-2 justify-end">
              <button
                type="button"
                onClick={() => setConfirmClear(null)}
                className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:bg-white/5"
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => {
                  const kind = confirmClear
                  setConfirmClear(null)
                  if (kind === 'feed') clearFeed.mutate()
                  else clearNotifications.mutate()
                }}
                className="px-4 py-2 rounded-lg text-sm font-medium bg-rose-500/90 text-white hover:bg-rose-500"
              >
                确认清空
              </button>
            </div>
          </CardSpotlight>
        </div>
      )}

      {confirmDelete && (
        <div
          role="presentation"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
          onClick={() => setConfirmDelete(null)}
        >
          <CardSpotlight className="w-full max-w-sm p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="font-display font-semibold text-white">确认删除？</h3>
            <p className="text-sm text-slate-400 mt-2">
              {confirmDelete.type === 'watch' ? '关键词' : '领域'}「{confirmDelete.label}」将从监控列表移除，历史采集条目会保留。
            </p>
            <div className="mt-4 flex gap-2 justify-end">
              <button
                type="button"
                onClick={() => setConfirmDelete(null)}
                className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:bg-white/5"
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => {
                  const item = confirmDelete
                  setConfirmDelete(null)
                  if (item.type === 'watch') deleteWatch.mutate(item.id)
                  else deleteDomain.mutate(item.id)
                }}
                className="px-4 py-2 rounded-lg text-sm font-medium bg-rose-500/90 text-white hover:bg-rose-500"
              >
                删除
              </button>
            </div>
          </CardSpotlight>
        </div>
      )}
    </div>
  )
}

function RadarFeedHeader({
  unread,
  total,
  onClear,
  clearing,
}: {
  unread: number
  total: number
  onClear: () => void
  clearing: boolean
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 className="font-display text-xl font-semibold text-white">值得跟进的热点</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          {unread > 0 ? `有 ${unread} 条新通知等你处理` : '保持刷新，有料会弹上来'}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-mono text-slate-500">当前筛选 {total} 条</span>
        {total > 0 && (
          <button
            type="button"
            disabled={clearing}
            onClick={onClear}
            className="text-xs text-rose-400/90 hover:text-rose-300 min-h-[36px] px-2 disabled:opacity-40"
          >
            清空热点流
          </button>
        )}
      </div>
    </div>
  )
}

function AlertsToolbar({
  unreadCount,
  readFilter,
  onReadFilterChange,
  onReadAll,
  onClear,
  clearing,
}: {
  unreadCount: number
  readFilter: 'all' | 'unread' | 'read'
  onReadFilterChange: (f: 'all' | 'unread' | 'read') => void
  onReadAll: () => void
  onClear: () => void
  clearing: boolean
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-display text-xl font-semibold text-white">通知中心</h2>
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={readFilter}
          onChange={(e) => onReadFilterChange(e.target.value as 'all' | 'unread' | 'read')}
          className="rounded-lg bg-slate-900 border border-white/10 px-2 py-2 text-xs text-slate-200 min-h-[36px]"
        >
          <option value="all">全部</option>
          <option value="unread">未读</option>
          <option value="read">已读</option>
        </select>
        {unreadCount > 0 && (
          <button
            type="button"
            onClick={onReadAll}
            className="text-xs text-cyan-400 hover:text-cyan-300 min-h-[36px] px-2"
          >
            全部标为已读
          </button>
        )}
        <button
          type="button"
          disabled={clearing}
          onClick={onClear}
          className="text-xs text-rose-400/90 hover:text-rose-300 min-h-[36px] px-2 disabled:opacity-40"
        >
          清空通知
        </button>
      </div>
    </div>
  )
}