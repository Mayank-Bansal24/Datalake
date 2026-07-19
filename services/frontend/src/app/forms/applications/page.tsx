'use client'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { getBranches, getCustomers, getOfficers, getApplications, createApplication, type Branch, type Customer, type Officer, type LoanApplication, formatINR, loanTypeLabel } from '@/lib/api'
import DataTable from '@/components/DataTable'
import { useToast, PageHeader } from '@/components/ui'

interface AppForm {
  customer_id: string; officer_id: string; branch_id: string
  loan_type: string; amount_requested: number; tenure_months: number
  purpose: string; status: string
}

const LOAN_TYPES = ['home_loan', 'personal_loan', 'business_loan', 'education_loan', 'vehicle_loan']
const STATUSES = ['applied', 'pending', 'under_review', 'approved', 'rejected', 'disbursed']

export default function ApplicationFormPage() {
  const [branches, setBranches] = useState<Branch[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [officers, setOfficers] = useState<Officer[]>([])
  const [applications, setApplications] = useState<LoanApplication[]>([])
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null)
  const [filteredOfficers, setFilteredOfficers] = useState<Officer[]>([])

  const { register, handleSubmit, reset, watch, setValue, formState: { isSubmitting } } = useForm<AppForm>({ defaultValues: { status: 'pending' } })
  const { showToast, ToastUI } = useToast()

  const watchedCustomer = watch('customer_id')
  const watchedBranch = watch('branch_id')

  const loadData = async () => {
    const [b, c, o, a] = await Promise.all([getBranches(), getCustomers(), getOfficers(), getApplications()])
    setBranches(b); setCustomers(c); setOfficers(o); setApplications(a)
    setFilteredOfficers(o.filter(x => x.is_active))
  }
  useEffect(() => { loadData() }, [])

  // Autofill branch when customer is selected
  useEffect(() => {
    if (!watchedCustomer) { setSelectedCustomer(null); return }
    const cust = customers.find(c => c.customer_id === watchedCustomer) || null
    setSelectedCustomer(cust)
    if (cust?.branch_id) {
      setValue('branch_id', cust.branch_id)
    }
  }, [watchedCustomer, customers])

  // Filter officers by branch
  useEffect(() => {
    if (!watchedBranch) { setFilteredOfficers(officers.filter(o => o.is_active)); return }
    const byBranch = officers.filter(o => o.is_active && (o.branch_id === watchedBranch || !o.branch_id))
    setFilteredOfficers(byBranch.length ? byBranch : officers.filter(o => o.is_active))
  }, [watchedBranch, officers])

  const onSubmit = async (data: AppForm) => {
    try {
      await createApplication({ ...data, amount_requested: Number(data.amount_requested), tenure_months: Number(data.tenure_months) })
      showToast('success', 'Loan application submitted!')
      reset({ status: 'pending' }); setSelectedCustomer(null); loadData()
    } catch (e) { showToast('error', `Failed: ${String(e)}`) }
  }

  const creditColor = (score: number | undefined) =>
    !score ? 'text-slate-400' : score >= 750 ? 'text-emerald-400' : score >= 650 ? 'text-amber-400' : 'text-red-400'

  return (
    <div className="p-8">
      <PageHeader title="New Loan Application" subtitle="Submit a loan application for an existing customer" />
      {ToastUI}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        <div className="xl:col-span-2 space-y-4">
          {/* Customer Autofill Card */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Step 1 — Select Customer</h3>
            <select className="form-input" {...register('customer_id', { required: true })}>
              <option value="">Select Customer</option>
              {customers.map(c => <option key={c.customer_id} value={c.customer_id}>{c.full_name} — {c.customer_code}</option>)}
            </select>
            {selectedCustomer && (
              <div className="mt-3 p-3 bg-white/[0.04] rounded-lg space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-500">Email</span>
                  <span className="text-slate-300">{selectedCustomer.email}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Phone</span>
                  <span className="text-slate-300">{selectedCustomer.phone}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">City</span>
                  <span className="text-slate-300">{selectedCustomer.city || '—'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Annual Income</span>
                  <span className="text-slate-300">{selectedCustomer.annual_income ? formatINR(selectedCustomer.annual_income) : '—'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Credit Score</span>
                  <span className={`font-bold ${creditColor(selectedCustomer.credit_score)}`}>{selectedCustomer.credit_score ?? '—'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">KYC</span>
                  <span className={selectedCustomer.kyc_status === 'verified' ? 'badge-green' : selectedCustomer.kyc_status === 'rejected' ? 'badge-red' : 'badge-yellow'}>{selectedCustomer.kyc_status}</span>
                </div>
                {selectedCustomer.branch_name && (
                  <div className="flex justify-between">
                    <span className="text-slate-500">Home Branch</span>
                    <span className="text-slate-300">{selectedCustomer.branch_name}</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Rest of form */}
          <div className="card">
            <h3 className="text-sm font-semibold text-slate-300 mb-4">Step 2 — Loan Details</h3>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div>
                <label className="form-label">Assigned Officer</label>
                <select className="form-input" {...register('officer_id')}>
                  <option value="">Select Officer (optional)</option>
                  {filteredOfficers.map(o => <option key={o.officer_id} value={o.officer_id}>{o.full_name} ({o.designation})</option>)}
                </select>
              </div>
              <div>
                <label className="form-label">Branch *</label>
                <select className="form-input" {...register('branch_id', { required: true })}>
                  <option value="">Select Branch</option>
                  {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.branch_name} — {b.city}</option>)}
                </select>
                {selectedCustomer?.branch_id && <p className="text-xs text-slate-500 mt-1">↑ Auto-filled from customer's home branch</p>}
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
                    {STATUSES.map(s => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}
                  </select>
                </div>
                <div>
                  <label className="form-label">Amount (₹) *</label>
                  <input type="number" className="form-input" placeholder="500000" {...register('amount_requested', { required: true, min: 1000 })} />
                </div>
                <div>
                  <label className="form-label">Tenure (months) *</label>
                  <input type="number" className="form-input" placeholder="60" {...register('tenure_months', { required: true, min: 1 })} />
                </div>
              </div>
              <div>
                <label className="form-label">Purpose *</label>
                <textarea className="form-input" rows={3} placeholder="Describe purpose..." {...register('purpose', { required: true })} />
              </div>
              <button type="submit" disabled={isSubmitting || !watchedCustomer} className="btn-primary w-full">
                {isSubmitting ? 'Submitting...' : 'Submit Application'}
              </button>
            </form>
          </div>
        </div>

        <div className="xl:col-span-3 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Recent Applications ({applications.length})</h3>
          <DataTable data={applications} keyField="application_id" emptyMessage="No applications yet"
            columns={[
              { key: 'application_number', header: 'App. No.' },
              { key: 'customer_name', header: 'Customer', render: r => <span className="font-medium">{r.customer_name as string || '—'}</span> },
              { key: 'loan_type', header: 'Type', render: r => loanTypeLabel[r.loan_type as string] || String(r.loan_type) },
              { key: 'amount_requested', header: 'Amount', align: 'right', render: r => formatINR(r.amount_requested as number) },
              { key: 'customer_credit_score', header: 'Score', align: 'right', render: r => {
                const s = r.customer_credit_score as number | undefined
                return <span className={creditColor(s)}>{s ?? '—'}</span>
              }},
              { key: 'status', header: 'Status', render: r => {
                const s = r.status as string
                const cls = s === 'approved' || s === 'disbursed' ? 'badge-green' : s === 'rejected' ? 'badge-red' : s === 'under_review' ? 'badge-blue' : 'badge-yellow'
                return <span className={cls}>{s.replace('_', ' ')}</span>
              }},
            ]}
          />
        </div>
      </div>
    </div>
  )
}
