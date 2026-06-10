import { useEffect, useState, useCallback, useRef } from 'react'
import { apiFetch } from '@/lib/utils'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Switch } from '@/components/ui/switch'
import { 
  Trash2, RefreshCw, ToggleLeft, ToggleRight, 
  Globe2, ShieldCheck, CircleOff, Activity, 
  Download, CheckCircle, XCircle, Clock, Zap,
  RotateCcw, Database, Filter, Wand2,
  ArrowRight
} from 'lucide-react'

type ProxySource = {
  name: string
  label: string
  enabled: boolean
  proxy_type: string
  timeout: number
  max_proxies: number
}

type FreeProxy = {
  ip: string
  port: number
  type: string
  source: string
  url: string
  country?: string
  working?: boolean
  last_tested?: string
  response_time?: number
  anonymity?: string
  quality?: number
  score?: number
  residential?: boolean  // 是否为住宅代理
  proxy_type?: string    // residential / datacenter / vpn
  isp?: string          // ISP信息
}

export default function Proxies() {
  // 本地代理池状态
  const [proxies, setProxies] = useState<any[]>([])
  const [newProxy, setNewProxy] = useState('')
  const [region, setRegion] = useState('')
  const [checking, setChecking] = useState(false)
  
  // 智能解析预览状态
  const [parsePreview, setParsePreview] = useState<any>(null)
  const [parsing, setParsing] = useState(false)
  const [importing, setImporting] = useState(false)
  const [showPreview, setShowPreview] = useState(false)
  const parseTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  
  // 免费代理源状态
  const [sources, setSources] = useState<ProxySource[]>([])
  const [freeProxies, setFreeProxies] = useState<FreeProxy[]>([])
  const [loadingFree, setLoadingFree] = useState(false)
  
  // 自动更新设置
  const [autoUpdate, setAutoUpdate] = useState(() => {
    const saved = localStorage.getItem('proxy-auto-update')
    return saved ? JSON.parse(saved) : false
  })
  const [updateInterval, setUpdateInterval] = useState(() => {
    const saved = localStorage.getItem('proxy-update-interval')
    return saved ? parseInt(saved) : 30 // 默认30分钟
  })
  const [nextUpdate, setNextUpdate] = useState<Date | null>(null)
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null)
  
  // 筛选状态
  const [showFreeProxies, setShowFreeProxies] = useState(false)
  const [selectedSource, setSelectedSource] = useState<string>('all')

  const load = useCallback(() => apiFetch('/proxies').then(setProxies), [])
  const loadSources = useCallback(() => apiFetch('/api/proxies/sources').then(setSources), [])

  useEffect(() => { 
    load() 
    loadSources()
  }, [load, loadSources])
  
  // 自动更新定时器
  useEffect(() => {
    if (!autoUpdate) {
      setNextUpdate(null)
      return
    }
    
    const intervalMs = updateInterval * 60 * 1000
    const timer = setInterval(() => {
      handleRefreshFreeProxies()
    }, intervalMs)
    
    // 计算下次更新时间
    const next = new Date(Date.now() + intervalMs)
    setNextUpdate(next)
    
    return () => clearInterval(timer)
  }, [autoUpdate, updateInterval])

  // 智能解析代理文本（实时预览）
  const parseProxyText = useCallback(async (text: string) => {
    if (!text.trim()) {
      setParsePreview(null)
      setShowPreview(false)
      return
    }
    setParsing(true)
    try {
      const data = await apiFetch('/proxies/parse', {
        method: 'POST',
        body: JSON.stringify({ text }),
      })
      setParsePreview(data)
      setShowPreview(true)
    } catch (e) {
      console.error('解析代理失败:', e)
    } finally {
      setParsing(false)
    }
  }, [])

  // 输入变化时延时解析（防抖）
  const handleProxyInput = useCallback((value: string) => {
    setNewProxy(value)
    if (parseTimerRef.current) {
      clearTimeout(parseTimerRef.current)
    }
    parseTimerRef.current = setTimeout(() => {
      parseProxyText(value)
    }, 600)
  }, [parseProxyText])

  // 智能导入
  const smartImport = async () => {
    if (!newProxy.trim()) return
    setImporting(true)
    try {
      const data = await apiFetch('/proxies/smart-import', {
        method: 'POST',
        body: JSON.stringify({ 
          text: newProxy, 
          region,
          skip_invalid: true 
        }),
      })
      if (data.ok) {
        setNewProxy('')
        setParsePreview(null)
        setShowPreview(false)
        load()
        const msg = data.imported > 0 
          ? `成功导入 ${data.imported} 个代理` + (data.skipped > 0 ? `，跳过 ${data.skipped} 个（重复/无效）` : '')
          : `没有新代理被导入` + (data.skipped > 0 ? `（${data.skipped} 个已存在或无效）` : '')
        alert(msg)
      }
    } catch (e) {
      console.error('智能导入失败:', e)
      alert('导入代理失败')
    } finally {
      setImporting(false)
    }
  }

  const add = async () => {
    if (!newProxy.trim()) return
    // 使用智能导入代替原来的简单添加
    await smartImport()
  }

  const del = async (id: number) => {
    await apiFetch(`/proxies/${id}`, { method: 'DELETE' })
    load()
  }

  const toggle = async (id: number) => {
    await apiFetch(`/proxies/${id}/toggle`, { method: 'PATCH' })
    load()
  }

  const check = async () => {
    setChecking(true)
    await apiFetch('/proxies/check', { method: 'POST' })
    setTimeout(() => { load(); setChecking(false) }, 3000)
  }
  
  // 切换代理源启用状态
  const toggleSource = async (name: string, enabled: boolean) => {
    await apiFetch(`/proxies/sources/${name}/toggle?enabled=${enabled}`, { method: 'POST' })
    loadSources()
  }
  
  // 获取免费代理
  const handleFetchFreeProxies = async () => {
    setLoadingFree(true)
    try {
      const sourceParam = selectedSource !== 'all' ? `&sources=${selectedSource}` : ''
      const data = await apiFetch(`/proxies/free?count=20&test=true${sourceParam}`)
      setFreeProxies(data.proxies || [])
      setLastUpdate(new Date())
    } catch (e) {
      console.error('获取免费代理失败:', e)
    } finally {
      setLoadingFree(false)
    }
  }
  
  // 刷新免费代理
  const handleRefreshFreeProxies = async () => {
    setLoadingFree(true)
    try {
      const data = await apiFetch('/proxies/refresh', { method: 'POST' })
      setFreeProxies(data.proxies || [])
      setLastUpdate(new Date())
    } catch (e) {
      console.error('刷新免费代理失败:', e)
    } finally {
      setLoadingFree(false)
    }
  }
  
  // 导入免费代理到代理池
  const handleImportToPool = async () => {
    setImporting(true)
    try {
      const data = await apiFetch('/proxies/import-to-pool?count=10&region=AUTO', { method: 'POST' })
      if (data.ok) {
        load() // 刷新代理池列表
        alert(`成功导入 ${data.imported} 个代理到代理池`)
      }
    } catch (e) {
      console.error('导入代理失败:', e)
      alert('导入代理失败')
    } finally {
      setImporting(false)
    }
  }
  
  // 切换自动更新
  const handleToggleAutoUpdate = (enabled: boolean) => {
    setAutoUpdate(enabled)
    localStorage.setItem('proxy-auto-update', JSON.stringify(enabled))
    if (enabled) {
      const next = new Date(Date.now() + updateInterval * 60 * 1000)
      setNextUpdate(next)
    } else {
      setNextUpdate(null)
    }
  }
  
  // 更改更新间隔
  const handleChangeInterval = (minutes: number) => {
    setUpdateInterval(minutes)
    localStorage.setItem('proxy-update-interval', String(minutes))
    if (autoUpdate) {
      const next = new Date(Date.now() + minutes * 60 * 1000)
      setNextUpdate(next)
    }
  }

  const activeCount = proxies.filter((item) => item.is_active).length
  const totalSuccess = proxies.reduce((sum, item) => sum + Number(item.success_count || 0), 0)
  const totalFail = proxies.reduce((sum, item) => sum + Number(item.fail_count || 0), 0)
  const metricCards = [
    { label: '代理数', value: proxies.length, icon: Globe2, tone: 'text-[var(--accent)]' },
    { label: '启用', value: activeCount, icon: ShieldCheck, tone: 'text-emerald-400' },
    { label: '成功次数', value: totalSuccess, icon: Activity, tone: 'text-[var(--accent)]' },
    { label: '失败次数', value: totalFail, icon: CircleOff, tone: 'text-red-400' },
  ]

  return (
    <div className="space-y-4">
      {/* 头部统计 */}
      <Card className="overflow-hidden p-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <div className="text-sm font-semibold text-[var(--text-primary)]">代理</div>
            <Badge variant="default">总量 {proxies.length}</Badge>
            <Badge variant="secondary">活跃 {activeCount}</Badge>
          </div>
          <div className="flex items-center gap-2">
            <Button 
              variant="outline" 
              size="sm" 
              onClick={() => setShowFreeProxies(!showFreeProxies)}
            >
              <Download className="h-4 w-4 mr-1.5" />
              {showFreeProxies ? '隐藏免费代理' : '获取免费代理'}
            </Button>
            <Button variant="outline" size="sm" onClick={check} disabled={checking}>
              <RefreshCw className={`h-4 w-4 mr-1.5 ${checking ? 'animate-spin' : ''}`} />
              检测全部
            </Button>
          </div>
        </div>
      </Card>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {metricCards.map(({ label, value, icon: Icon, tone }) => (
          <Card key={label} className="bg-transparent">
            <div className="flex items-center justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-[0.18em] text-[var(--text-muted)]">{label}</div>
                <div className="mt-1.5 text-xl font-semibold tracking-[-0.03em] text-[var(--text-primary)]">{value}</div>
              </div>
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-soft)] bg-[var(--chip-bg)]">
                <Icon className={`h-5 w-5 ${tone}`} />
              </div>
            </div>
          </Card>
        ))}
      </div>
      
      {/* 免费代理源面板 */}
      {showFreeProxies && (
        <Card className="overflow-hidden">
          <div className="border-b border-[var(--border)] px-4 py-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Zap className="h-4 w-4 text-amber-400" />
                <span className="text-sm font-semibold text-[var(--text-primary)]">免费代理资源</span>
              </div>
              <div className="flex items-center gap-2">
                {/* 自动更新开关 */}
                <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[var(--bg-pane)]/60">
                  <Clock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  <span className="text-xs text-[var(--text-secondary)]">自动更新</span>
                  <Switch 
                    checked={autoUpdate} 
                    onCheckedChange={handleToggleAutoUpdate}
                    className="scale-75"
                  />
                  {autoUpdate && (
                    <select
                      value={updateInterval}
                      onChange={(e) => handleChangeInterval(Number(e.target.value))}
                      className="text-xs bg-transparent border-none text-[var(--text-secondary)] cursor-pointer"
                    >
                      <option value={10}>10分钟</option>
                      <option value={30}>30分钟</option>
                      <option value={60}>1小时</option>
                      <option value={120}>2小时</option>
                    </select>
                  )}
                </div>
                
                <Button 
                  variant="outline" 
                  size="sm" 
                  onClick={handleRefreshFreeProxies}
                  disabled={loadingFree}
                >
                  <RotateCcw className={`h-4 w-4 mr-1.5 ${loadingFree ? 'animate-spin' : ''}`} />
                  刷新
                </Button>
                <Button 
                  size="sm" 
                  onClick={handleImportToPool}
                  disabled={importing || freeProxies.length === 0}
                >
                  <Database className="h-4 w-4 mr-1.5" />
                  {importing ? '导入中...' : '导入到代理池'}
                </Button>
              </div>
            </div>
            
            {/* 自动更新状态 */}
            {autoUpdate && (
              <div className="mt-2 flex items-center gap-4 text-xs text-[var(--text-muted)]">
                {lastUpdate && (
                  <span>上次更新: {lastUpdate.toLocaleTimeString('zh-CN')}</span>
                )}
                {nextUpdate && (
                  <span>下次更新: {nextUpdate.toLocaleTimeString('zh-CN')}</span>
                )}
              </div>
            )}
          </div>
          
          <div className="p-4 space-y-4">
            {/* 代理源列表 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-[var(--text-muted)]">代理源 (点击切换启用状态)</span>
                <div className="flex items-center gap-2">
                  <Filter className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  <select
                    value={selectedSource}
                    onChange={(e) => setSelectedSource(e.target.value)}
                    className="text-xs control-surface py-1"
                  >
                    <option value="all">全部源</option>
                    {sources.map(s => (
                      <option key={s.name} value={s.name}>{s.label}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {sources.map(source => (
                  <button
                    key={source.name}
                    onClick={() => toggleSource(source.name, !source.enabled)}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs transition-colors ${
                      source.enabled 
                        ? 'bg-emerald-500/15 text-emerald-400 hover:bg-emerald-500/25' 
                        : 'bg-[var(--bg-pane)] text-[var(--text-muted)] hover:bg-[var(--bg-hover)]'
                    }`}
                  >
                    {source.enabled ? <CheckCircle className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                    {source.label}
                  </button>
                ))}
              </div>
            </div>
            
            {/* 免费代理列表 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-[var(--text-muted)]">
                  可用免费代理 ({freeProxies.length})
                </span>
                <Button 
                  variant="ghost" 
                  size="sm" 
                  onClick={handleFetchFreeProxies}
                  disabled={loadingFree}
                >
                  {loadingFree ? '获取中...' : '获取代理'}
                </Button>
              </div>
              
              {freeProxies.length === 0 ? (
                <div className="text-center py-8 text-sm text-[var(--text-muted)] bg-[var(--bg-pane)]/40 rounded-lg">
                  暂无免费代理，点击"获取代理"或"刷新"按钮获取
                </div>
              ) : (
                <div className="space-y-2">
                  {/* 表头 */}
                  <div className="flex items-center px-3 py-1 text-[10px] text-[var(--text-muted)] border-b border-[var(--border)]">
                    <span className="flex-1">代理地址</span>
                    <span className="w-12 text-center">类型</span>
                    <span className="w-14 text-center">响应</span>
                    <span className="w-12 text-center">评分</span>
                    <span className="w-8"></span>
                  </div>
                  <div className="grid gap-1 max-h-48 overflow-y-auto">
                    {freeProxies.map((proxy, idx) => (
                      <div 
                        key={idx}
                        className="flex items-center px-3 py-2 rounded-lg bg-[var(--bg-pane)]/40 hover:bg-[var(--bg-hover)]"
                      >
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs text-[var(--text-secondary)] truncate">{proxy.url}</span>
                            {/* 住宅代理标识 */}
                            {proxy.residential && (
                              <span className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 shrink-0" title={`住宅代理 - ${proxy.isp || 'Residential ISP'}`}>
                                🏠 住宅
                              </span>
                            )}
                            <Badge variant="secondary" className="text-[9px] px-1 shrink-0">{proxy.source}</Badge>
                            {proxy.country && (
                              <span className="text-[9px] text-[var(--text-muted)] shrink-0">{proxy.country}</span>
                            )}
                          </div>
                        </div>
                        {/* 代理类型 */}
                        <div className="w-12 text-center">
                          <span className={`text-[9px] px-1 py-0.5 rounded ${
                            proxy.proxy_type === 'residential' ? 'bg-blue-500/20 text-blue-400' :
                            proxy.proxy_type === 'datacenter' ? 'bg-purple-500/20 text-purple-400' :
                            'bg-gray-500/20 text-gray-400'
                          }`}>
                            {proxy.proxy_type === 'residential' ? '住宅' :
                             proxy.proxy_type === 'datacenter' ? '机房' : 
                             proxy.type}
                          </span>
                        </div>
                        {/* 响应时间 */}
                        <div className="w-14 text-center">
                          {proxy.response_time && (
                            <span className={`text-[10px] ${
                              proxy.response_time < 2 ? 'text-emerald-400' : 
                              proxy.response_time < 5 ? 'text-amber-400' : 'text-red-400'
                            }`}>
                              {proxy.response_time.toFixed(1)}s
                            </span>
                          )}
                        </div>
                        {/* 质量评分 */}
                        <div className="w-12 text-center">
                          {proxy.score !== undefined && (
                            <span className={`text-[10px] font-medium ${
                              proxy.score >= 80 ? 'text-emerald-400' : 
                              proxy.score >= 60 ? 'text-amber-400' : 'text-red-400'
                            }`}>
                              {proxy.score.toFixed(0)}
                            </span>
                          )}
                        </div>
                        {/* 状态图标 */}
                        <div className="w-8 text-center">
                          {proxy.working && (
                            <CheckCircle className="h-3.5 w-3.5 text-emerald-400 mx-auto" />
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </Card>
      )}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,330px)_minmax(0,1fr)]">
        <Card className="bg-[var(--bg-pane)]/60">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-[11px] uppercase tracking-[0.18em] text-[var(--text-muted)]">新增</div>
                <div className="mt-1 text-sm font-medium text-[var(--text-primary)]">添加代理或批量导入</div>
              </div>
              <div className="flex items-center gap-1.5">
                {parsing && (
                  <span className="text-[10px] text-[var(--text-muted)] flex items-center gap-1">
                    <RefreshCw className="h-3 w-3 animate-spin" />
                    解析中...
                  </span>
                )}
                {parsePreview && parsePreview.valid > 0 && (
                  <Badge variant="success" className="text-[9px]">
                    识别 {parsePreview.valid} 条
                  </Badge>
                )}
              </div>
            </div>
            <textarea
              value={newProxy}
              onChange={e => handleProxyInput(e.target.value)}
              placeholder={`支持多种格式自动识别，例如：\nhttp://user:pass@host:port\nsocks5://host:port\nuser:pass@host:port\nhost:port:user:pass\n1.2.3.4:8080\n\n也可批量粘贴，每行一个代理`}
              rows={8}
              className="control-surface control-surface-mono resize-none"
            />
            <input
              value={region}
              onChange={e => setRegion(e.target.value)}
              placeholder="地区标签 (如 US, SG) — 留空则自动从代理信息提取"
              className="control-surface"
            />
            
            {/* 智能解析预览面板 */}
            {showPreview && parsePreview && (
              <div className="rounded-lg border border-[var(--border-soft)] bg-[var(--bg-pane)]/80 px-3.5 py-3 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Wand2 className="h-3.5 w-3.5 text-[var(--accent)]" />
                    <span className="text-xs font-medium text-[var(--text-primary)]">格式识别结果</span>
                  </div>
                  <button 
                    onClick={() => setShowPreview(false)}
                    className="text-[10px] text-[var(--text-muted)] hover:text-[var(--text-secondary)]"
                  >
                    收起
                  </button>
                </div>
                
                {/* 统计概览 */}
                <div className="flex flex-wrap gap-3 text-[10px]">
                  <span className="text-emerald-400">✓ 有效 {parsePreview.valid}</span>
                  {parsePreview.invalid > 0 && (
                    <span className="text-red-400">✗ 无效 {parsePreview.invalid}</span>
                  )}
                  {Object.entries(parsePreview.formats || {}).map(([fmt, count]: [string, any]) => (
                    <span key={fmt} className="text-[var(--text-muted)]">
                      {fmt}: {count}
                    </span>
                  ))}
                </div>
                
                {/* 协议分布 */}
                {Object.keys(parsePreview.protocols || {}).length > 1 && (
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(parsePreview.protocols).map(([proto, count]: [string, any]) => (
                      <span key={proto} className="text-[9px] px-1.5 py-0.5 rounded bg-[var(--chip-bg)] text-[var(--text-secondary)]">
                        {proto}: {count}
                      </span>
                    ))}
                  </div>
                )}
                
                {/* 自动检测的地区 */}
                {Object.keys(parsePreview.regions || {}).length > 0 && !region && (
                  <div className="flex flex-wrap gap-1.5">
                    <span className="text-[9px] text-[var(--text-muted)]">自动识别地区:</span>
                    {Object.entries(parsePreview.regions).map(([reg, count]: [string, any]) => (
                      <span key={reg} className="text-[9px] px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-400">
                        {reg} ({count})
                      </span>
                    ))}
                  </div>
                )}
                
                {/* 解析详情列表 */}
                <div className="max-h-48 overflow-y-auto space-y-1 mt-1">
                  {(parsePreview.results || []).map((r: any, idx: number) => (
                    <div 
                      key={idx} 
                      className={`flex items-center gap-2 px-2 py-1.5 rounded text-[10px] ${
                        r.valid 
                          ? 'bg-[var(--bg-pane)]/60' 
                          : 'bg-red-500/5 border border-red-500/10'
                      }`}
                    >
                      {/* 状态图标 */}
                      {r.valid ? (
                        <CheckCircle className="h-3 w-3 text-emerald-400 shrink-0" />
                      ) : (
                        <XCircle className="h-3 w-3 text-red-400 shrink-0" />
                      )}
                      
                      {/* 原始文本 */}
                      <span className="text-[var(--text-muted)] truncate max-w-[120px]" title={r.original}>
                        {r.original.length > 25 ? r.original.slice(0, 25) + '...' : r.original}
                      </span>
                      
                      {/* 转换箭头 */}
                      {r.valid && (
                        <ArrowRight className="h-3 w-3 text-[var(--text-muted)] shrink-0" />
                      )}
                      
                      {/* 标准化结果 */}
                      {r.valid ? (
                        <span className="font-mono text-[var(--text-secondary)] truncate flex-1" title={r.normalized}>
                          {r.normalized}
                        </span>
                      ) : (
                        <span className="text-red-400 truncate flex-1">
                          {r.format_detected}
                        </span>
                      )}
                      
                      {/* 地区标签 */}
                      {r.region && (
                        <span className="text-[8px] px-1 py-0.5 rounded bg-blue-500/15 text-blue-400 shrink-0">
                          {r.region}
                        </span>
                      )}
                      
                      {/* 协议标签 */}
                      {r.valid && r.protocol !== 'http' && (
                        <span className="text-[8px] px-1 py-0.5 rounded bg-purple-500/15 text-purple-400 shrink-0">
                          {r.protocol}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
            
            <div className="rounded-lg border border-[var(--border-soft)] bg-[var(--bg-pane)]/45 px-3.5 py-2.5 text-xs leading-5 text-[var(--text-secondary)]">
              <span className="text-[var(--accent)]">✨ 智能识别</span> 粘贴代理后自动识别格式并转换为标准格式。支持 protocol://user:pass@host:port、host:port:user:pass、逗号分隔等多种格式，地区标签自动提取。
            </div>
            <Button onClick={add} disabled={importing || !newProxy.trim()} className="w-full">
              {importing ? (
                <>
                  <RefreshCw className="h-4 w-4 mr-1.5 animate-spin" />
                  导入中...
                </>
              ) : (
                <>
                  <Wand2 className="h-4 w-4 mr-1.5" />
                  智能导入到代理池
                </>
              )}
            </Button>
          </div>
        </Card>

        <Card className="overflow-hidden p-0">
          <div className="border-b border-[var(--border)] px-4 py-3 text-sm font-medium text-[var(--text-primary)]">
            代理列表
          </div>
        <div className="glass-table-wrap">
        <table className="w-full min-w-[760px] text-sm">
          <thead>
            <tr className="border-b border-[var(--border)] text-[var(--text-muted)]">
              <th className="px-4 py-2.5 text-left">代理地址</th>
              <th className="px-4 py-2.5 text-left">地区</th>
              <th className="px-4 py-2.5 text-left">成功/失败</th>
              <th className="px-4 py-2.5 text-left">状态</th>
              <th className="px-4 py-2.5 text-left">操作</th>
            </tr>
          </thead>
          <tbody>
            {proxies.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8">
                  <div className="empty-state-panel">当前代理池为空，可以先从左侧输入一个或批量导入，或使用上方"获取免费代理"功能。</div>
                </td>
              </tr>
            )}
            {proxies.map(p => (
              <tr key={p.id} className="border-b border-[var(--border)]/40 hover:bg-[var(--bg-hover)]/70">
                <td className="px-4 py-2.5 font-mono text-xs text-[var(--text-secondary)]">{p.url}</td>
                <td className="px-4 py-2.5 text-[var(--text-muted)]">{p.region || '-'}</td>
                <td className="px-4 py-2.5">
                  <span className="text-emerald-400">{p.success_count}</span>
                  <span className="text-[var(--text-muted)]"> / </span>
                  <span className="text-red-400">{p.fail_count}</span>
                </td>
                <td className="px-4 py-2.5">
                  <Badge variant={p.is_active ? 'success' : 'danger'}>
                    {p.is_active ? '活跃' : '禁用'}
                  </Badge>
                </td>
                <td className="px-4 py-2.5">
                  <div className="flex items-center gap-2">
                    <button onClick={() => toggle(p.id)} className="table-action-btn">
                      {p.is_active ? <ToggleRight className="mr-1.5 h-4 w-4" /> : <ToggleLeft className="mr-1.5 h-4 w-4" />}
                      {p.is_active ? '停用' : '启用'}
                    </button>
                    <button onClick={() => del(p.id)} className="table-action-btn table-action-btn-danger">
                      <Trash2 className="mr-1.5 h-4 w-4" />
                      删除
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
        </Card>
      </div>
    </div>
  )
}
