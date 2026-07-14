'use client'
import { useEffect, useState, useCallback } from 'react'
import { getStats, getPortfolio, type Stats, type Portfolio, formatINR, formatPct } from '@/lib/api'
import StatCard from '@/components/StatCard'
import { LoadingSpinner, ErrorMessage, PageHeader } from '@/components/ui'
import { Users, FileText, Banknote, ShieldAlert, TrendingDown, RotateCcw, RefreshCw } from 'lucide-react'

export default function OverviewPage() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [lastRefresh, setLastRefresh] = useState(new Date())

  const load = useCallback(async () => {
    try {
      const [s, p] = await Promise.all([getStats(), getPortfolio()])
      setStats(s); setPortfolio(p); setError(null)
      setLastRefresh(new Date())
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 30000)
    return () => clearInterval(t)
  }, [load])

  if (loading) return <div className="p-8"><LoadingSpinner /></div>

  const collectionEff = portfolio && portfolio.total_principal > 0
    ? (portfolio.total_collected / portfolio.total_principal)
    : null

  const npaRatio = portfolio && portfolio.total_loans > 0
    ? portfolio.npa_count / portfolio.total_loans
    : null

  return (
    <div className="p-8">
      <PageHeader
        title="Portfolio Overview"
        subtitle="Real-time loan book summary — refreshes every 30s"
      >
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500">
            Updated {lastRefresh.toLocaleTimeString('en-IN')}
          </span>
          <button onClick={load} className="btn-secondary flex items-center gap-2">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </PageHeader>

      {error && <div className="mb-6"><ErrorMessage message={error} /></div>}

      {/* Primary KPIs */}
      <div className="grid grid-cols-2 xl:grid-cols-3 gap-4 mb-6">
        <StatCard title="Total Customers" value={stats?.total_customers ?? '—'} subtitle="KYC onboarded" accent="purple" icon={<Users className="w-5 h-5" />} />
        <StatCard title="Loan Applications" value={stats?.total_applications ?? '—'} subtitle="Lifetime submitted" accent="blue" icon={<FileText className="w-5 h-5" />} />
        <StatCard title="Total Disbursed" value={stats ? formatINR(stats.total_disbursed) : '—'} subtitle="Principal sanctioned" accent="emerald" icon={<Banknote className="w-5 h-5" />} />
        <StatCard title="Active Loans" value={stats?.active_loans ?? '—'} subtitle="Currently serviced" accent="blue" />
        <StatCard title="NPA / Defaulted" value={stats?.defaulted_loans ?? '—'} subtitle={npaRatio !== null ? `${formatPct(npaRatio)} of book` : 'Loans in default'} accent="red" icon={<ShieldAlert className="w-5 h-5" />} />
        <StatCard title="Outstanding Balance" value={stats ? formatINR(stats.total_outstanding) : '—'} subtitle="Remaining principal + interest" accent="amber" icon={<TrendingDown className="w-5 h-5" />} />
      </div>

      {/* Portfolio Health */}
      {portfolio && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-6">
          {/* Collection Efficiency */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Collection Efficiency</h3>
            <div className="flex items-end gap-3 mb-3">
              <span className={`text-3xl font-bold ${collectionEff && collectionEff > 0.8 ? 'text-emerald-400' : collectionEff && collectionEff > 0.6 ? 'text-amber-400' : 'text-red-400'}`}>
                {collectionEff !== null ? formatPct(collectionEff) : '—'}
              </span>
              <span className="text-xs text-slate-500 mb-1">collected vs disbursed</span>
            </div>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-400">Total Disbursed</span>
                <span className="text-white font-medium">{formatINR(portfolio.total_principal)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Collected</span>
                <span className="text-emerald-400 font-medium">{formatINR(portfolio.total_collected)}</span>
              </div>
              <div className="flex justify-between border-t border-white/[0.06] pt-2">
                <span className="text-slate-400">Outstanding</span>
                <span className="text-amber-400 font-medium">{formatINR(portfolio.total_outstanding)}</span>
              </div>
            </div>
          </div>

          {/* NPA Summary */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">NPA / Default Risk</h3>
            <div className="flex items-end gap-3 mb-3">
              <span className="text-3xl font-bold text-red-400">{portfolio.npa_count}</span>
              <span className="text-xs text-slate-500 mb-1">accounts in NPA</span>
            </div>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-400">NPA Amount</span>
                <span className="text-red-400 font-medium">{formatINR(portfolio.npa_amount)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">NPA Ratio</span>
                <span className="text-red-400 font-medium">{npaRatio !== null ? formatPct(npaRatio) : '—'}</span>
              </div>
              <div className="flex justify-between border-t border-white/[0.06] pt-2">
                <span className="text-slate-400">Total Accounts</span>
                <span className="text-white font-medium">{portfolio.total_loans}</span>
              </div>
            </div>
          </div>

          {/* Book Composition */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Book Composition</h3>
            <div className="space-y-3">
              {[
                { label: 'Active', count: portfolio.active_loans, total: portfolio.total_loans, color: 'bg-emerald-500' },
                { label: 'Closed', count: portfolio.closed_loans, total: portfolio.total_loans, color: 'bg-blue-500' },
                { label: 'Defaulted', count: portfolio.defaulted_loans, total: portfolio.total_loans, color: 'bg-red-500' },
              ].map(({ label, count, total, color }) => {
                const pct = total > 0 ? (count / total) * 100 : 0
                return (
                  <div key={label}>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-400">{label}</span>
                      <span className="text-white">{count} <span className="text-slate-500">({pct.toFixed(1)}%)</span></span>
                    </div>
                    <div className="h-1.5 bg-white/10 rounded-full overflow-hidden">
                      <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                )
              })}
              <div className="flex justify-between text-xs pt-2 border-t border-white/[0.06]">
                <span className="text-slate-400">Avg Interest Rate</span>
                <span className="text-white font-medium">{portfolio.avg_interest_rate?.toFixed(2) ?? '—'}% p.a.</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ETL Freshness Notice */}
      <div className="flex items-center gap-3 p-4 bg-purple-950/30 border border-purple-500/20 rounded-xl">
        <RotateCcw className="w-4 h-4 text-purple-400 flex-shrink-0" />
        <p className="text-xs text-slate-400">
          Analytics powered by <span className="text-purple-400 font-medium">Apache Iceberg Gold layer</span> via Nessie catalog.
          ETL pipeline runs every 30s: PostgreSQL → Kafka → Bronze → Silver → Gold.
        </p>
      </div>
    </div>
  )
}
