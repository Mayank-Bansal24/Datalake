'use client'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { getBranches, getCustomers, createCustomer, type Branch, type Customer } from '@/lib/api'
import DataTable from '@/components/DataTable'
import { useToast, PageHeader, LoadingSpinner } from '@/components/ui'

interface CustomerForm {
  full_name: string; date_of_birth: string; gender: string; pan_number: string
  aadhar_number: string; email: string; phone: string; address: string
  city: string; state: string; pincode: string; annual_income: number
  credit_score: number; kyc_status: string; branch_id: string
}

export default function CustomerFormPage() {
  const [branches, setBranches] = useState<Branch[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<CustomerForm>()
  const { showToast, ToastUI } = useToast()

  const loadData = async () => {
    const [b, c] = await Promise.all([getBranches(), getCustomers()])
    setBranches(b); setCustomers(c)
  }

  useEffect(() => { loadData() }, [])

  const onSubmit = async (data: CustomerForm) => {
    try {
      await createCustomer({ ...data, annual_income: Number(data.annual_income), credit_score: Number(data.credit_score) })
      showToast('success', 'Customer created successfully!')
      reset(); loadData()
    } catch (e) {
      showToast('error', `Failed: ${String(e)}`)
    }
  }

  return (
    <div className="p-8">
      <PageHeader title="Add Customer" subtitle="Onboard a new loan customer with KYC details" />
      {ToastUI}

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        {/* Form */}
        <div className="xl:col-span-2 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-5">Customer Details</h3>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label className="form-label">Full Name *</label>
                <input className="form-input" placeholder="Rahul Sharma" {...register('full_name', { required: true })} />
              </div>
              <div>
                <label className="form-label">Date of Birth *</label>
                <input type="date" className="form-input" {...register('date_of_birth', { required: true })} />
              </div>
              <div>
                <label className="form-label">Gender *</label>
                <select className="form-input" {...register('gender', { required: true })}>
                  <option value="">Select</option>
                  <option value="M">Male</option>
                  <option value="F">Female</option>
                  <option value="O">Other</option>
                </select>
              </div>
              <div>
                <label className="form-label">PAN Number *</label>
                <input className="form-input" placeholder="ABCDE1234F" {...register('pan_number', { required: true })} />
              </div>
              <div>
                <label className="form-label">Aadhar Number *</label>
                <input className="form-input" placeholder="1234 5678 9012" {...register('aadhar_number', { required: true })} />
              </div>
              <div>
                <label className="form-label">Email *</label>
                <input type="email" className="form-input" placeholder="rahul@email.com" {...register('email', { required: true })} />
              </div>
              <div>
                <label className="form-label">Phone *</label>
                <input className="form-input" placeholder="+91 98765 43210" {...register('phone', { required: true })} />
              </div>
              <div className="col-span-2">
                <label className="form-label">Address *</label>
                <input className="form-input" placeholder="123, MG Road" {...register('address', { required: true })} />
              </div>
              <div>
                <label className="form-label">City *</label>
                <input className="form-input" placeholder="Mumbai" {...register('city', { required: true })} />
              </div>
              <div>
                <label className="form-label">State *</label>
                <input className="form-input" placeholder="Maharashtra" {...register('state', { required: true })} />
              </div>
              <div>
                <label className="form-label">Pincode *</label>
                <input className="form-input" placeholder="400001" {...register('pincode', { required: true })} />
              </div>
              <div>
                <label className="form-label">Annual Income (₹) *</label>
                <input type="number" className="form-input" placeholder="600000" {...register('annual_income', { required: true, min: 0 })} />
              </div>
              <div>
                <label className="form-label">Credit Score (300–900) *</label>
                <input type="number" className="form-input" placeholder="750" {...register('credit_score', { required: true, min: 300, max: 900 })} />
              </div>
              <div>
                <label className="form-label">KYC Status *</label>
                <select className="form-input" {...register('kyc_status', { required: true })}>
                  <option value="pending">Pending</option>
                  <option value="verified">Verified</option>
                  <option value="rejected">Rejected</option>
                </select>
              </div>
              <div className="col-span-2">
                <label className="form-label">Branch *</label>
                <select className="form-input" {...register('branch_id', { required: true })}>
                  <option value="">Select Branch</option>
                  {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.branch_name} — {b.city}</option>)}
                </select>
              </div>
            </div>
            <button type="submit" disabled={isSubmitting} className="btn-primary w-full mt-2">
              {isSubmitting ? 'Creating...' : 'Create Customer'}
            </button>
          </form>
        </div>

        {/* List */}
        <div className="xl:col-span-3 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Existing Customers ({customers.length})</h3>
          <DataTable
            data={customers} keyField="customer_id"
            emptyMessage="No customers yet"
            columns={[
              { key: 'customer_code', header: 'Code' },
              { key: 'full_name', header: 'Name' },
              { key: 'email', header: 'Email' },
              { key: 'city', header: 'City' },
              { key: 'credit_score', header: 'Score', align: 'right',
                render: r => <span className={Number(r.credit_score) >= 750 ? 'text-emerald-400 font-semibold' : Number(r.credit_score) >= 650 ? 'text-amber-400 font-semibold' : 'text-red-400 font-semibold'}>{r.credit_score as number}</span> },
              { key: 'kyc_status', header: 'KYC',
                render: r => <span className={r.kyc_status === 'verified' ? 'badge-green' : r.kyc_status === 'rejected' ? 'badge-red' : 'badge-yellow'}>{r.kyc_status as string}</span> },
            ]}
          />
        </div>
      </div>
    </div>
  )
}
