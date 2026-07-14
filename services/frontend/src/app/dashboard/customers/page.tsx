'use client'
import { useEffect, useState } from 'react'
import { getCustomerCreditProfile, type CreditProfile, formatINR, formatPct, CHART_COLORS } from '@/lib/api'
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, RadarChart, Radar, PolarGrid, PolarAngleAxis } from 'recharts'
import DataTable from '@/components/DataTable'
import { LoadingSpinner, ErrorMessage, PageHeader } from '@/components/ui'
import clsx from 'clsx'

const BAND_CONFIG: Record<string, { label: string; color: string; textColor: string; badgeClass: string }> = {
  EXCELLENT: { label: 'Excellent (750+)', color: '#10b981', textColor: 'text-emerald-400', badgeClass: 'badge-green' },
  GOOD: { label: 'Good (700–749)', color: '#3b82f6', textColor: 'text-blue-400', badgeClass: 'badge-blue' },
  FAIR: { label: 'Fair (650–699)', color: '#f59e0b', textColor: 'text-amber-400', badgeClass: 'badge-yellow' },
  POOR: { label: 'Poor (600–649)', color: '#ef4444', textColor: 'text-red-400', badgeClass: 'badge-red' },
  VERY_POOR: { label: 'Very Poor (<600)', color: '#7f1d1d', textColor: 'text-red-600', badgeClass: 'badge-red' },
}

export default function CustomersPage() {
  const [data, setData] = useState<CreditProfile[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getCustomerCreditProfile().then(setData).catch(e => setError(String(e))).finally(() => setLoading(false))
    const t = setInterval(() => getCustomerCreditProfile().then(setData).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [])

  const totalCustomers = data.reduce((s, d) => s + d.customer_count, 0)
  const pieData = data.map(d => ({
    name: BAND_CONFIG[d.credit_band]?.label || d.credit_band,
    value: d.customer_count,
    color: BAND_CONFIG[d.credit_band]?.color || '#7c3aed',
  }))

  const highRisk = data.filter(d => ['POOR', 'VERY_POOR'].includes(d.credit_band)).reduce((s, d) => s + d.customer_count, 0)
  const highQuality = data.filter(d => ['EXCELLENT', 'GOOD'].includes(d.credit_band)).reduce((s, d) => s + d.customer_count, 0)

  if (loading) return <div className="p-8"><LoadingSpinner /></div>

  return (
    <div className="p-8">
      <PageHeader title="Credit Risk Segmentation" subtitle="Customer base distributed by credit score band — identifies risk concentration" />
      {error && <div className="mb-6"><ErrorMessage message={error} /></div>}

      {/* Summary */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="card">
          <p className="text-xs text-slate-500 uppercase tracking-wider mb-2">Total Customers</p>
          <p className="text-2xl font-bold text-white">{totalCustomers}</p>
        </div>
        <div className="card">
          <p className="text-xs text-slate-500 uppercase tracking-wider mb-2">High Quality (Excellent+Good)</p>
          <p className="text-2xl font-bold text-emerald-400">{highQuality}</p>
          <p className="text-xs text-slate-500 mt-1">{totalCustomers > 0 ? formatPct(highQuality / totalCustomers) : '—'} of book</p>
        </div>
        <div className="card">
          <p className="text-xs text-slate-500 uppercase tracking-wider mb-2">High Risk (Poor+Very Poor)</p>
          <p className="text-2xl font-bold text-red-400">{highRisk}</p>
          <p className="text-xs text-slate-500 mt-1">{totalCustomers > 0 ? formatPct(highRisk / totalCustomers) : '—'} of book</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        {/* Donut */}
        <div className="card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Credit Band Distribution</h3>
          {pieData.length > 0 ? (
            <div className="flex items-center gap-6">
              <ResponsiveContainer width={200} height={200}>
                <PieChart>
                  <Pie data={pieData} cx="50%" cy="50%" innerRadius={55} outerRadius={85} paddingAngle={2} dataKey="value">
                    {pieData.map((d, i) => <Cell key={i} fill={d.color} />)}
                  </Pie>
                  <Tooltip contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f1f5f9' }} />
                </PieChart>
              </ResponsiveContainer>
              <div className="flex-1 space-y-2">
                {pieData.map(d => (
                  <div key={d.name} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <div className="w-2.5 h-2.5 rounded-full" style={{ background: d.color }} />
                      <span className="text-slate-400">{d.name}</span>
                    </div>
                    <div className="text-right">
                      <span className="text-white font-medium">{d.value}</span>
                      <span className="text-slate-500 ml-1">({totalCustomers > 0 ? ((d.value / totalCustomers) * 100).toFixed(1) : 0}%)</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : <div className="text-slate-500 text-sm text-center py-8">No data yet</div>}
        </div>

        {/* Default Rate by Band */}
        <div className="card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Default Rate by Credit Band</h3>
          <div className="space-y-4 mt-2">
            {[...data].sort((a, b) => b.default_rate - a.default_rate).map(d => {
              const conf = BAND_CONFIG[d.credit_band]
              return (
                <div key={d.credit_band}>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-slate-400">{conf?.label || d.credit_band}</span>
                    <span className={clsx('font-semibold', conf?.textColor)}>{formatPct(d.default_rate)}</span>
                  </div>
                  <div className="h-2 bg-white/10 rounded-full overflow-hidden">
                    <div className="h-full rounded-full" style={{ width: `${d.default_rate * 100}%`, background: conf?.color }} />
                  </div>
                </div>
              )
            })}
            {data.length === 0 && <div className="text-slate-500 text-sm text-center py-6">No data yet</div>}
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="card">
        <h3 className="text-sm font-semibold text-slate-300 mb-4">Detailed Credit Segmentation</h3>
        <DataTable
          data={data}
          keyField="credit_band"
          emptyMessage="No customer credit data yet"
          columns={[
            { key: 'credit_band', header: 'Credit Band', render: r => <span className={BAND_CONFIG[r.credit_band as string]?.textColor || 'text-white'}>{BAND_CONFIG[r.credit_band as string]?.label || r.credit_band}</span> },
            { key: 'customer_count', header: 'Customers', align: 'right' },
            { key: 'avg_income', header: 'Avg Annual Income', align: 'right', render: r => formatINR(r.avg_income as number) },
            { key: 'avg_loan_amount', header: 'Avg Loan', align: 'right', render: r => formatINR(r.avg_loan_amount as number) },
            { key: 'total_loan_amount', header: 'Total Exposure', align: 'right', render: r => <span className="font-medium">{formatINR(r.total_loan_amount as number)}</span> },
            { key: 'default_rate', header: 'Default Rate', align: 'right', render: r => <span className={(r.default_rate as number) > 0.1 ? 'text-red-400 font-semibold' : 'text-emerald-400'}>{formatPct(r.default_rate as number)}</span> },
          ]}
        />
      </div>
    </div>
  )
}
