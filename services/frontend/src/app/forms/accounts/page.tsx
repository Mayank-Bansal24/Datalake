'use client'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { getBranches, getCustomers, getAccounts, getApplications, createAccount, type Branch, type Customer, type LoanAccount, type LoanApplication, formatINR, loanTypeLabel } from '@/lib/api'
import DataTable from '@/components/DataTable'
import { useToast, PageHeader } from '@/components/ui'

interface AccountForm {
  application_id: string; customer_id: string; branch_id: string; loan_type: string
  principal_amount: number; interest_rate: number; tenure_months: number; emi_amount: number
  disbursed_at: string; maturity_date: string; status: string
}

const LOAN_TYPES = ['home_loan', 'personal_loan', 'business_loan', 'education_loan', 'vehicle_loan']

export default function AccountFormPage() {
  const [branches, setBranches] = useState<Branch[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [accounts, setAccounts] = useState<LoanAccount[]>([])
  const [applications, setApplications] = useState<LoanApplication[]>([])
  const [selectedApp, setSelectedApp] = useState<LoanApplication | null>(null)
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null)

  const { register, handleSubmit, reset, watch, setValue, formState: { isSubmitting } } = useForm<AccountForm>({ defaultValues: { status: 'active' } })
  const { showToast, ToastUI } = useToast()

  const watchedApp = watch('application_id')
  const watchedCustomer = watch('customer_id')

  const loadData = async () => {
    const [b, c, a, apps] = await Promise.all([getBranches(), getCustomers(), getAccounts(), getApplications()])
    setBranches(b); setCustomers(c); setAccounts(a)
    // Only show approved/disbursed applications that don't have an account yet
    const accountedAppIds = new Set(a.map(acc => acc.application_id).filter(Boolean))
    setApplications(apps.filter(ap => ['approved', 'disbursed'].includes(ap.status) && !accountedAppIds.has(ap.application_id)))
  }
  useEffect(() => { loadData() }, [])

  // Autofill from application
  useEffect(() => {
    if (!watchedApp) { setSelectedApp(null); return }
    const app = applications.find(a => a.application_id === watchedApp) || null
    setSelectedApp(app)
    if (app) {
      setValue('customer_id', app.customer_id)
      setValue('branch_id', app.branch_id)
      setValue('loan_type', app.loan_type)
      setValue('principal_amount', app.amount_requested)
      setValue('tenure_months', app.tenure_months)
    }
  }, [watchedApp, applications])

  // Autofill customer details
  useEffect(() => {
    if (!watchedCustomer) { setSelectedCustomer(null); return }
    const cust = customers.find(c => c.customer_id === watchedCustomer) || null
    setSelectedCustomer(cust)
  }, [watchedCustomer, customers])

  const onSubmit = async (data: AccountForm) => {
    try {
      await createAccount({
        ...data,
        principal_amount: Number(data.principal_amount), interest_rate: Number(data.interest_rate),
        tenure_months: Number(data.tenure_months), emi_amount: Number(data.emi_amount)
      })
      showToast('success', 'Loan account created!')
      reset({ status: 'active' }); setSelectedApp(null); setSelectedCustomer(null); loadData()
    } catch (e) { showToast('error', `Failed: ${String(e)}`) }
  }

  return (
    <div className="p-8">
      <PageHeader title="Create Loan Account" subtitle="Disburse a loan by linking to an approved application" />
      {ToastUI}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        <div className="xl:col-span-2 space-y-4">
          {/* Application Autofill */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Step 1 — Link to Application</h3>
            <select className="form-input" {...register('application_id')}>
              <option value="">Select Approved Application (optional)</option>
              {applications.map(a => (
                <option key={a.application_id} value={a.application_id}>
                  {a.application_number} — {loanTypeLabel[a.loan_type] || a.loan_type} — {formatINR(a.amount_requested)}
                </option>
              ))}
            </select>
            {selectedApp && (
              <div className="mt-3 p-3 bg-emerald-950/30 border border-emerald-500/20 rounded-lg space-y-1 text-xs">
                <p className="text-emerald-400 font-medium mb-1">✓ Auto-filled from application</p>
                <div className="flex justify-between"><span className="text-slate-500">Customer</span><span className="text-slate-300">{selectedApp.customer_name}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Loan Type</span><span className="text-slate-300">{loanTypeLabel[selectedApp.loan_type] || selectedApp.loan_type}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Amount</span><span className="text-slate-300">{formatINR(selectedApp.amount_requested)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Tenure</span><span className="text-slate-300">{selectedApp.tenure_months} months</span></div>
              </div>
            )}
          </div>

          {/* Account Form */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Step 2 — Account Details</h3>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div>
                <label className="form-label">Customer *</label>
                <select className="form-input" {...register('customer_id', { required: true })}>
                  <option value="">Select Customer</option>
                  {customers.map(c => <option key={c.customer_id} value={c.customer_id}>{c.full_name}</option>)}
                </select>
                {selectedCustomer && (
                  <div className="mt-2 p-2 bg-white/[0.03] rounded text-xs flex gap-4">
                    <span className="text-slate-500">Credit Score: <span className="text-white font-medium">{selectedCustomer.credit_score ?? '—'}</span></span>
                    <span className="text-slate-500">KYC: <span className="text-white font-medium">{selectedCustomer.kyc_status}</span></span>
                  </div>
                )}
              </div>
              <div>
                <label className="form-label">Branch *</label>
                <select className="form-input" {...register('branch_id', { required: true })}>
                  <option value="">Select Branch</option>
                  {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.branch_name} — {b.city}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="form-label">Loan Type *</label>
                  <select className="form-input" {...register('loan_type', { required: true })}>
                    <option value="">Select</option>
                    {LOAN_TYPES.map(t => <option key={t} value={t}>{loanTypeLabel[t]}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Status</label>
                  <select className="form-input" {...register('status')}>
                    {['active', 'closed', 'defaulted', 'npa'].map(s => <option key={s} value={s}>{s.toUpperCase()}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Principal (₹) *</label>
                  <input type="number" className="form-input" placeholder="500000" {...register('principal_amount', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Rate (% p.a.) *</label>
                  <input type="number" step="0.01" className="form-input" placeholder="10.5" {...register('interest_rate', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Tenure (months) *</label>
                  <input type="number" className="form-input" placeholder="60" {...register('tenure_months', { required: true })} />
                </div>
                <div>
                  <label className="form-label">EMI Amount (₹) *</label>
                  <input type="number" className="form-input" placeholder="10750" {...register('emi_amount', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Disbursed On *</label>
                  <input type="date" className="form-input" {...register('disbursed_at', { required: true })} />
                </div>
                <div>
                  <label className="form-label">Maturity Date *</label>
                  <input type="date" className="form-input" {...register('maturity_date', { required: true })} />
                </div>
              </div>
              <button type="submit" disabled={isSubmitting} className="btn-primary w-full">{isSubmitting ? 'Creating...' : 'Create Account'}</button>
            </form>
          </div>
        </div>

        <div className="xl:col-span-3 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Loan Accounts ({accounts.length})</h3>
          <DataTable data={accounts} keyField="account_id" emptyMessage="No accounts yet"
            columns={[
              { key: 'account_number', header: 'Account No.' },
              { key: 'customer_name', header: 'Customer', render: r => <span className="font-medium">{r.customer_name as string || '—'}</span> },
              { key: 'loan_type', header: 'Type', render: r => loanTypeLabel[r.loan_type as string] || String(r.loan_type) },
              { key: 'principal_amount', header: 'Principal', align: 'right', render: r => formatINR(r.principal_amount as number) },
              { key: 'emi_amount', header: 'EMI', align: 'right', render: r => r.emi_amount ? formatINR(r.emi_amount as number) : '—' },
              { key: 'status', header: 'Status', render: r => {
                const s = r.status as string
                return <span className={s === 'active' ? 'badge-green' : s === 'closed' ? 'badge-blue' : 'badge-red'}>{s.toUpperCase()}</span>
              }},
            ]}
          />
        </div>
      </div>
    </div>
  )
}
