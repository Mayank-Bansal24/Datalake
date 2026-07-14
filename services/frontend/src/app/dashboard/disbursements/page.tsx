'use client'
import { useEffect, useState } from 'react'
import { getMonthlyDisbursements, type MonthlyDisbursement, formatINR, loanTypeLabel, CHART_COLORS } from '@/lib/api'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, BarChart, Bar } from 'recharts'
import DataTable from '@/components/DataTable'
import { LoadingSpinner, ErrorMessage, PageHeader } from '@/components/ui'

export default function DisbursementsPage() {
  const [data, setData] = useState<MonthlyDisbursement[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getMonthlyDisbursements().then(setData).catch(e => setError(String(e))).finally(() => setLoading(false))
    const t = setInterval(() => getMonthlyDisbursements().then(setData).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [])

  // Pivot data for line chart: { month, [loan_type]: amount }
  const months = [...new Set(data.map(d => d.month))].sort()
  const loanTypes = [...new Set(data.map(d => d.loan_type))]

  const lineData = months.map(month => {
    const row: Record<string, unknown> = { month }
    loanTypes.forEach(lt => {
      const entry = data.find(d => d.month === month && d.loan_type === lt)
      row[lt] = entry?.total_amount || 0
    })
    return row
  })

  // Summary by loan type
  const summaryByType = loanTypes.map(lt => {
    const entries = data.filter(d => d.loan_type === lt)
    return {
      loan_type: lt,
      total: entries.reduce((s, d) => s + d.total_amount, 0),
      count: entries.reduce((s, d) => s + d.disbursement_count, 0),
      months: entries.length,
    }
  }).sort((a, b) => b.total - a.total)

  if (loading) return <div className="p-8"><LoadingSpinner /></div>

  return (
    <div className="p-8">
      <PageHeader title="Monthly Disbursements" subtitle="Disbursement volume and amount trends by loan type over time" />
      {error && <div className="mb-6"><ErrorMessage message={error} /></div>}

      {/* Summary cards */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4 mb-6">
        {summaryByType.map((s, i) => (
          <div key={s.loan_type} className="card">
            <div className="w-2.5 h-2.5 rounded-full mb-2" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
            <p className="text-xs text-slate-500 mb-1">{loanTypeLabel[s.loan_type] || s.loan_type}</p>
            <p className="text-lg font-bold text-white">{formatINR(s.total)}</p>
            <p className="text-xs text-slate-500 mt-1">{s.count} disbursements</p>
          </div>
        ))}
      </div>

      {/* Line Chart */}
      {lineData.length > 0 && (
        <div className="card mb-6">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Disbursement Trend by Loan Type (Monthly)</h3>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={lineData} margin={{ top: 0, right: 20, bottom: 0, left: 20 }}>
              <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false}
                tickFormatter={v => `₹${(v / 1e5).toFixed(0)}L`} />
              <Tooltip
                contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f1f5f9' }}
                formatter={(v: number, name: string) => [formatINR(v), loanTypeLabel[name] || name]}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} formatter={name => loanTypeLabel[name] || name} />
              {loanTypes.map((lt, i) => (
                <Line key={lt} type="monotone" dataKey={lt} stroke={CHART_COLORS[i % CHART_COLORS.length]}
                  strokeWidth={2} dot={false} activeDot={{ r: 4 }} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Bar: count per month */}
      {lineData.length > 0 && (
        <div className="card mb-6">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Number of Disbursements per Month</h3>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={months.map(m => {
              const total = data.filter(d => d.month === m).reduce((s, d) => s + d.disbursement_count, 0)
              return { month: m, count: total }
            })}>
              <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <Tooltip contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8 }} />
              <Bar dataKey="count" fill="#7c3aed" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      <div className="card">
        <h3 className="text-sm font-semibold text-slate-300 mb-4">Raw Monthly Data</h3>
        <DataTable
          data={data}
          keyField="month"
          emptyMessage="No disbursement data yet"
          columns={[
            { key: 'month', header: 'Month' },
            { key: 'loan_type', header: 'Loan Type', render: r => loanTypeLabel[r.loan_type as string] || String(r.loan_type) },
            { key: 'disbursement_count', header: 'Count', align: 'right' },
            { key: 'total_amount', header: 'Total Disbursed', align: 'right', render: r => <span className="text-emerald-400 font-medium">{formatINR(r.total_amount as number)}</span> },
            { key: 'avg_amount', header: 'Avg per Loan', align: 'right', render: r => formatINR(r.avg_amount as number) },
          ]}
        />
      </div>
    </div>
  )
}
