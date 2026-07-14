'use client'
import { useEffect, useState } from 'react'
import { getRepaymentHealth, type RepaymentHealth, formatINR, formatPct, loanTypeLabel, CHART_COLORS } from '@/lib/api'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { LoadingSpinner, ErrorMessage, PageHeader } from '@/components/ui'
import clsx from 'clsx'

export default function RepaymentsPage() {
  const [data, setData] = useState<RepaymentHealth[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getRepaymentHealth().then(setData).catch(e => setError(String(e))).finally(() => setLoading(false))
    const t = setInterval(() => getRepaymentHealth().then(setData).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [])

  const chartData = data.map(d => ({
    name: loanTypeLabel[d.loan_type] || d.loan_type,
    'On-Time': d.on_time_count,
    'Late': d.late_count,
    'Defaulted': d.defaulted_count,
  }))

  const totalOnTime = data.reduce((s, d) => s + d.on_time_count, 0)
  const totalLate = data.reduce((s, d) => s + d.late_count, 0)
  const totalDefaulted = data.reduce((s, d) => s + d.defaulted_count, 0)
  const totalPenalty = data.reduce((s, d) => s + d.total_penalty, 0)
  const totalEmis = totalOnTime + totalLate + totalDefaulted
  const overallOnTimeRate = totalEmis > 0 ? totalOnTime / totalEmis : 0

  if (loading) return <div className="p-8"><LoadingSpinner /></div>

  return (
    <div className="p-8">
      <PageHeader title="Repayment Health" subtitle="EMI on-time rate, defaults, and penalty analysis by loan type" />
      {error && <div className="mb-6"><ErrorMessage message={error} /></div>}

      {/* Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {[
          { label: 'Overall On-Time Rate', value: formatPct(overallOnTimeRate), color: overallOnTimeRate > 0.8 ? 'text-emerald-400' : 'text-amber-400' },
          { label: 'Total EMIs Tracked', value: totalEmis.toLocaleString('en-IN'), color: 'text-white' },
          { label: 'Late Payments', value: totalLate.toLocaleString('en-IN'), color: 'text-amber-400' },
          { label: 'Total Penalties', value: formatINR(totalPenalty), color: 'text-red-400' },
        ].map(({ label, value, color }) => (
          <div key={label} className="card">
            <p className="text-xs text-slate-500 uppercase tracking-wider mb-2">{label}</p>
            <p className={clsx('text-2xl font-bold', color)}>{value}</p>
          </div>
        ))}
      </div>

      {/* Stacked Bar */}
      {chartData.length > 0 && (
        <div className="card mb-6">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">EMI Status Breakdown by Loan Type</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={chartData} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <Tooltip contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f1f5f9' }} />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
              <Bar dataKey="On-Time" stackId="a" fill="#10b981" />
              <Bar dataKey="Late" stackId="a" fill="#f59e0b" />
              <Bar dataKey="Defaulted" stackId="a" fill="#ef4444" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Per loan type cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {data.map((d, i) => (
          <div key={d.loan_type} className="card">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h4 className="text-sm font-semibold text-white">{loanTypeLabel[d.loan_type] || d.loan_type}</h4>
                <p className="text-xs text-slate-500 mt-0.5">{d.total_emis} total EMIs</p>
              </div>
              <div className={clsx('text-lg font-bold', d.on_time_rate > 0.8 ? 'text-emerald-400' : d.on_time_rate > 0.6 ? 'text-amber-400' : 'text-red-400')}>
                {formatPct(d.on_time_rate)}
              </div>
            </div>
            <div className="space-y-2 text-xs">
              {[
                { label: 'On-Time', count: d.on_time_count, color: 'text-emerald-400', bar: 'bg-emerald-500' },
                { label: 'Late', count: d.late_count, color: 'text-amber-400', bar: 'bg-amber-500' },
                { label: 'Defaulted', count: d.defaulted_count, color: 'text-red-400', bar: 'bg-red-500' },
              ].map(({ label, count, color, bar }) => (
                <div key={label}>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-400">{label}</span>
                    <span className={color}>{count}</span>
                  </div>
                  <div className="h-1 bg-white/10 rounded-full overflow-hidden">
                    <div className={`h-full ${bar}`} style={{ width: `${d.total_emis > 0 ? (count / d.total_emis) * 100 : 0}%` }} />
                  </div>
                </div>
              ))}
              <div className="flex justify-between pt-2 border-t border-white/[0.06]">
                <span className="text-slate-500">Avg Days Overdue</span>
                <span className={d.avg_days_overdue > 0 ? 'text-amber-400' : 'text-slate-400'}>{d.avg_days_overdue?.toFixed(1) ?? 0}d</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Penalties Collected</span>
                <span className="text-red-400">{formatINR(d.total_penalty)}</span>
              </div>
            </div>
          </div>
        ))}
        {data.length === 0 && (
          <div className="col-span-3 card text-center text-slate-500 py-12">No repayment data yet — waiting for ETL</div>
        )}
      </div>
    </div>
  )
}
