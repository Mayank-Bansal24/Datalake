'use client'
import { useEffect, useState, useCallback } from 'react'
import { useForm } from 'react-hook-form'
import { getAccounts, getCustomers, createRepayment, type LoanAccount, type Customer, formatINR, loanTypeLabel } from '@/lib/api'
import { useToast, PageHeader } from '@/components/ui'

/** Next EMI due date = disbursed_at + emiNumber months */
function calcDueDate(disbursedAt: string | undefined, emiNumber: number): string {
  if (!disbursedAt || !emiNumber) return ''
  const d = new Date(disbursedAt)
  d.setMonth(d.getMonth() + emiNumber)
  return d.toISOString().split('T')[0]
}

/** Reducing balance split: returns { principal, interest } for EMI number n */
function calcComponents(principal: number, annualRate: number, emiAmount: number, emiNumber: number) {
  if (!principal || !annualRate || !emiAmount || !emiNumber) return { principal: 0, interest: 0 }
  const r = annualRate / 12 / 100
  // Outstanding at start of period n: P * (1+r)^(n-1) - EMI * ((1+r)^(n-1) - 1) / r
  const pow = Math.pow(1 + r, emiNumber - 1)
  const outstanding = principal * pow - emiAmount * (pow - 1) / r
  const interestPart = Math.round(outstanding * r)
  const principalPart = Math.round(emiAmount - interestPart)
  return { principal: Math.max(0, principalPart), interest: Math.max(0, interestPart) }
}

interface RepaymentForm {
  account_id: string; customer_id: string; emi_number: number
  due_date: string; paid_date: string; emi_amount: number
  principal_component: number; interest_component: number
  penalty_amount: number; total_paid: number
  payment_mode: string; status: string; days_overdue: number
}

const MODES = ['online', 'cash', 'cheque', 'neft', 'upi']
const STATUSES = ['paid', 'pending', 'late', 'defaulted']

export default function RepaymentFormPage() {
  const [accounts, setAccounts] = useState<LoanAccount[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [selectedAccount, setSelectedAccount] = useState<LoanAccount | null>(null)
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null)

  const { register, handleSubmit, reset, watch, setValue, formState: { isSubmitting } } = useForm<RepaymentForm>({
    defaultValues: { penalty_amount: 0, days_overdue: 0, status: 'paid', payment_mode: 'online' }
  })
  const { showToast, ToastUI } = useToast()

  const watchedAccount  = watch('account_id')
  const watchedEmiNum   = watch('emi_number')
  const watchedEmi      = watch('emi_amount')
  const watchedPenalty  = watch('penalty_amount')
  const watchedCustomer = watch('customer_id')

  const loadData = useCallback(async () => {
    const [a, c] = await Promise.all([getAccounts(), getCustomers()])
    setAccounts(a.filter(x => x.status === 'active'))
    setCustomers(c)
  }, [])

  useEffect(() => { loadData() }, [loadData])

  // Autofill from account — also auto-set next EMI number
  useEffect(() => {
    if (!watchedAccount) { setSelectedAccount(null); return }
    const acc = accounts.find(a => a.account_id === watchedAccount) || null
    setSelectedAccount(acc)
    if (acc) {
      setValue('customer_id', acc.customer_id)
      if (acc.emi_amount) setValue('emi_amount', acc.emi_amount)
      // Auto-set EMI number to 1 (user can adjust; backend could also compute max+1)
      setValue('emi_number', 1)
    }
  }, [watchedAccount, accounts, setValue])

  // Autofill customer
  useEffect(() => {
    if (!watchedCustomer) { setSelectedCustomer(null); return }
    setSelectedCustomer(customers.find(c => c.customer_id === watchedCustomer) || null)
  }, [watchedCustomer, customers])

  // Auto-compute due date from disbursed_at + emi_number
  useEffect(() => {
    if (selectedAccount?.disbursed_at && watchedEmiNum) {
      const due = calcDueDate(selectedAccount.disbursed_at, Number(watchedEmiNum))
      if (due) setValue('due_date', due)
    }
  }, [watchedEmiNum, selectedAccount, setValue])

  // Auto-compute principal/interest split using reducing balance
  useEffect(() => {
    if (!selectedAccount || !watchedEmiNum) return
    const { principal, interest } = calcComponents(
      selectedAccount.principal_amount,
      selectedAccount.interest_rate,
      Number(watchedEmi) || selectedAccount.emi_amount || 0,
      Number(watchedEmiNum)
    )
    if (principal > 0) setValue('principal_component', principal)
    if (interest > 0) setValue('interest_component', interest)
  }, [watchedEmiNum, watchedEmi, selectedAccount, setValue])

  // Auto-update total paid = EMI + penalty
  useEffect(() => {
    const emi = Number(watchedEmi) || 0
    const penalty = Number(watchedPenalty) || 0
    if (emi > 0) setValue('total_paid', emi + penalty)
  }, [watchedEmi, watchedPenalty, setValue])

  const onSubmit = async (data: RepaymentForm) => {
    try {
      await createRepayment({
        ...data,
        emi_number: Number(data.emi_number), emi_amount: Number(data.emi_amount),
        principal_component: Number(data.principal_component), interest_component: Number(data.interest_component),
        penalty_amount: Number(data.penalty_amount) || 0, total_paid: Number(data.total_paid),
        days_overdue: Number(data.days_overdue) || 0,
      })
      showToast('success', 'EMI repayment recorded!')
      reset({ penalty_amount: 0, days_overdue: 0, status: 'paid', payment_mode: 'online' })
      setSelectedAccount(null); setSelectedCustomer(null)
    } catch (e) { showToast('error', `Failed: ${String(e)}`) }
  }

  return (
    <div className="p-8">
      <PageHeader title="Record EMI Repayment" subtitle="Log an EMI payment against an active loan account" />
      {ToastUI}

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        <div className="xl:col-span-2 space-y-4">
          {/* Account Autofill */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Step 1 — Select Account</h3>
            <select className="form-input" {...register('account_id', { required: true })}>
              <option value="">Select Active Loan Account</option>
              {accounts.map(a => (
                <option key={a.account_id} value={a.account_id}>
                  {a.account_number} — {a.customer_name || 'Customer'} — {loanTypeLabel[a.loan_type] || a.loan_type}
                </option>
              ))}
            </select>

            {selectedAccount && (
              <div className="mt-3 p-3 bg-blue-950/30 border border-blue-500/20 rounded-lg space-y-1.5 text-xs">
                <p className="text-blue-400 font-medium mb-1">✓ Account details auto-filled</p>
                <div className="flex justify-between"><span className="text-slate-500">Customer</span><span className="text-slate-300">{selectedAccount.customer_name}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Loan Type</span><span className="text-slate-300">{loanTypeLabel[selectedAccount.loan_type] || selectedAccount.loan_type}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Principal</span><span className="text-slate-300">{formatINR(selectedAccount.principal_amount)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">EMI Amount</span><span className="text-emerald-400 font-bold">{selectedAccount.emi_amount ? formatINR(selectedAccount.emi_amount) : '—'}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Rate</span><span className="text-slate-300">{selectedAccount.interest_rate}% p.a.</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Outstanding</span><span className="text-amber-400">{selectedAccount.outstanding_balance ? formatINR(selectedAccount.outstanding_balance) : '—'}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Matures</span><span className="text-slate-300">{selectedAccount.maturity_date || '—'}</span></div>
              </div>
            )}
          </div>

          {/* Repayment Form */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Step 2 — Repayment Details</h3>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div>
                <label className="form-label">Customer *</label>
                <select className="form-input" {...register('customer_id', { required: true })}>
                  <option value="">Select Customer</option>
                  {customers.map(c => <option key={c.customer_id} value={c.customer_id}>{c.full_name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="form-label">EMI Number *</label>
                  <input type="number" className="form-input" placeholder="1" min={1} {...register('emi_number', { required: true, min: 1 })} />
                </div>
                <div>
                  <label className="form-label">Status *</label>
                  <select className="form-input" {...register('status')}>
                    {STATUSES.map(s => <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Due Date *</label>
                  <input type="date" className="form-input" {...register('due_date', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Paid Date</label>
                  <input type="date" className="form-input" {...register('paid_date')} />
                </div>
                <div>
                  <label className="form-label">EMI Amount (₹) *</label>
                  <input type="number" step="0.01" className="form-input" {...register('emi_amount', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Payment Mode *</label>
                  <select className="form-input" {...register('payment_mode')}>
                    {MODES.map(m => <option key={m} value={m}>{m.toUpperCase()}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Principal Component (₹) *</label>
                  <input type="number" step="0.01" className="form-input" {...register('principal_component', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Interest Component (₹) *</label>
                  <input type="number" step="0.01" className="form-input" {...register('interest_component', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Penalty (₹)</label>
                  <input type="number" step="0.01" className="form-input" defaultValue={0} {...register('penalty_amount')} />
                </div>
                <div>
                  <label className="form-label">Total Paid (₹) *</label>
                  <input type="number" step="0.01" className="form-input" {...register('total_paid', { required: true })} />
                  <p className="text-xs text-slate-500 mt-1">Auto = EMI + Penalty</p>
                </div>
                <div>
                  <label className="form-label">Days Overdue</label>
                  <input type="number" className="form-input" defaultValue={0} {...register('days_overdue')} />
                </div>
              </div>
              <button type="submit" disabled={isSubmitting || !watchedAccount} className="btn-primary w-full">
                {isSubmitting ? 'Recording...' : 'Record Repayment'}
              </button>
            </form>
          </div>
        </div>

        {/* Info panel */}
        <div className="xl:col-span-3 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Active Accounts ({accounts.length})</h3>
          <div className="overflow-auto" style={{ maxHeight: 480 }}>
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-[#0d0d24]">
                <tr className="text-left text-xs text-slate-500 border-b border-white/[0.08]">
                  {['Account No.', 'Customer', 'Type', 'EMI', 'Outstanding', 'Matures'].map(h => (
                    <th key={h} className="px-3 py-2 font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {accounts.map(a => (
                  <tr key={a.account_id}
                    onClick={() => setValue('account_id', a.account_id)}
                    className={`border-t border-white/[0.04] cursor-pointer hover:bg-white/[0.04] transition-colors ${watchedAccount === a.account_id ? 'bg-blue-950/30' : ''}`}
                  >
                    <td className="px-3 py-2 text-slate-300 font-mono text-xs">{a.account_number}</td>
                    <td className="px-3 py-2 text-white font-medium">{a.customer_name || '—'}</td>
                    <td className="px-3 py-2 text-slate-400">{loanTypeLabel[a.loan_type] || a.loan_type}</td>
                    <td className="px-3 py-2 text-emerald-400">{a.emi_amount ? formatINR(a.emi_amount) : '—'}</td>
                    <td className="px-3 py-2 text-amber-400">{a.outstanding_balance ? formatINR(a.outstanding_balance) : '—'}</td>
                    <td className="px-3 py-2 text-slate-400 text-xs">{a.maturity_date || '—'}</td>
                  </tr>
                ))}
                {accounts.length === 0 && (
                  <tr><td colSpan={6} className="px-3 py-8 text-center text-slate-500">No active accounts yet</td></tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-slate-500 mt-2">💡 Click a row to select the account</p>
        </div>
      </div>
    </div>
  )
}
