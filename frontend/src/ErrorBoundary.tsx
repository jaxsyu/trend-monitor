import { Component, type ErrorInfo, type ReactNode } from 'react'

type Props = { children: ReactNode }

type State = { error: Error | null }

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('UI error:', error, info.componentStack)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="min-h-screen bg-neutral-950 text-slate-200 p-8 font-sans">
          <h1 className="text-xl font-semibold text-white">页面加载出错</h1>
          <p className="text-sm text-slate-400 mt-2">
            多为前端依赖缓存过期。可在项目里执行：
          </p>
          <pre className="mt-3 text-xs bg-black/50 border border-white/10 rounded-lg p-4 overflow-x-auto">
            cd frontend{'\n'}rm -rf node_modules/.vite{'\n'}npm install{'\n'}npm run dev
          </pre>
          <p className="text-xs text-rose-300/90 mt-4 font-mono">{this.state.error.message}</p>
        </div>
      )
    }
    return this.props.children
  }
}