"use client"

import type React from "react"
import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import api from "../../api"
import { AlertCircle, ArrowLeft, Wallet, ShoppingBag, ShoppingCart, Store, KeyRound, LogOut, ChevronRight, TrendingUp, CalendarDays, Receipt, BadgeCheck } from "lucide-react"
import {
  ResponsiveContainer,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  Legend,
} from "recharts"
import { Card, CardContent } from "../../components/ui/card"
import { Button } from "../../components/ui/button"
import Navbar from "../../components/Navbar"
import { useAuth } from "../../context/AuthContext"
import { useWallet } from "../../context/WalletContext"

interface UserProfile {
  _id: string
  name: string
  email: string
  role: string
  roll_no?: string | null
  year?: string | null
  department?: string | null
  is_verified?: boolean
}

// Minimal order shape for spending analytics
interface MinimalOrderForSpending {
  _id: string
  createdAt?: string
  created_at?: string
  total_price?: number
  totalPrice?: number
  is_paid?: boolean
  isPaid?: boolean
  shop?: { name?: string }
  order_items?: Array<{
    name?: string
    price?: number | string
    quantity?: number
    shop_name?: string
  }>
}

interface SpendingDetails {
  totalSpent: number
  ordersCount: number
  averageOrderValue: number
  last7Days: number
  last30Days: number
  byShop: Array<{ shop: string; amount: number }>
  topItems: Array<{ item: string; qty: number; amount: number }>
  perDay?: Array<{ date: string; amount: number; orders: number }>
  medianOrderValue?: number
  minOrderValue?: number
  maxOrderValue?: number
}

const ProfilePage: React.FC = () => {
  const navigate = useNavigate()
  const { logout, user } = useAuth()
  const { balance } = useWallet()
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [spending, setSpending] = useState<{ total: number; thisMonth: number }>({ total: 0, thisMonth: 0 })
  const [spendingDetails, setSpendingDetails] = useState<SpendingDetails>({
    totalSpent: 0,
    ordersCount: 0,
    averageOrderValue: 0,
    last7Days: 0,
    last30Days: 0,
    byShop: [],
    topItems: [],
    perDay: [],
    medianOrderValue: 0,
    minOrderValue: 0,
    maxOrderValue: 0,
  })
  const [paidOrders, setPaidOrders] = useState<MinimalOrderForSpending[]>([])
  const [timeFilter] = useState<'all' | 'lastMonth'>('all')
  const [yearNames, setYearNames] = useState<Record<string, string>>({})
  const [deptNames, setDeptNames] = useState<Record<string, string>>({})

  useEffect(() => {
    const toMap = (d: any) => Object.fromEntries((Array.isArray(d) ? d : d?.results || []).map((x: any) => [x.code, x.name]))
    api.get('/api/startup/academic-years/').then(({ data }) => setYearNames(toMap(data))).catch(() => {})
    api.get('/api/startup/departments/').then(({ data }) => setDeptNames(toMap(data))).catch(() => {})
  }, [])

  useEffect(() => {
    const fetchProfile = async () => {
      try {
        const timeoutPromise = new Promise(resolve => setTimeout(resolve, 300))
        const profilePromise = api.get("/api/users/profile/")
        const [_, { data }] = await Promise.all([timeoutPromise, profilePromise])
        setProfile(data)
        setLoading(false)
        
        // Log view profile for students/staff
        if (['student', 'staff'].includes(data.role)) {
          import('../../utils/studentLogger').then(({ logViewProfile }) => {
            logViewProfile()
          })
        }
      } catch (err) {
        console.error("Failed to load profile:", err)
        setError("Failed to load profile")
        setLoading(false)
      }
    }

    fetchProfile()
  }, [])

  // Load spending analytics
  useEffect(() => {
    const fetchSpending = async () => {
      try {
        const { data } = await api.get<any>("/api/orders/myorders")
        const maybeResults = (data as any)?.results
        const orders: MinimalOrderForSpending[] = Array.isArray(maybeResults)
          ? maybeResults
          : Array.isArray(data)
          ? (data as MinimalOrderForSpending[])
          : []

        const getPaid = (o: MinimalOrderForSpending) => Boolean(o.is_paid ?? o.isPaid)
        const getAmount = (o: MinimalOrderForSpending) => Number(o.total_price ?? o.totalPrice ?? 0)
        const getDate = (o: MinimalOrderForSpending) => new Date((o.createdAt ?? o.created_at) as string)

        const paid = orders.filter(getPaid)
        setPaidOrders(paid)

        const totalAll = paid.reduce((sum: number, o: MinimalOrderForSpending) => sum + getAmount(o), 0)
        const now = new Date()
        const currentMonth = now.getMonth()
        const currentYear = now.getFullYear()
        const thisMonthTotal = paid.reduce((sum: number, o: MinimalOrderForSpending) => {
          const d = getDate(o)
          if (d.getMonth() === currentMonth && d.getFullYear() === currentYear) {
            return sum + getAmount(o)
          }
          return sum
        }, 0)
        setSpending({ total: totalAll, thisMonth: thisMonthTotal })
      } catch (err) {
        console.warn("Failed to load spending analytics", err)
        setPaidOrders([])
        setSpending({ total: 0, thisMonth: 0 })
        setSpendingDetails({
          totalSpent: 0,
          ordersCount: 0,
          averageOrderValue: 0,
          last7Days: 0,
          last30Days: 0,
          byShop: [],
          topItems: [],
          perDay: [],
          medianOrderValue: 0,
          minOrderValue: 0,
          maxOrderValue: 0,
        })
      }
    }
    fetchSpending()
  }, [])

  useEffect(() => {
    const compute = (source: MinimalOrderForSpending[], range: 'all' | 'lastMonth') => {
      const getAmount = (o: MinimalOrderForSpending) => Number(o.total_price ?? o.totalPrice ?? 0)
      const getDate = (o: MinimalOrderForSpending) => new Date((o.createdAt ?? o.created_at) as string)

      let filtered = source
      if (range === 'lastMonth') {
        const now = new Date()
        const firstOfThisMonth = new Date(now.getFullYear(), now.getMonth(), 1)
        const lastOfPrevMonth = new Date(firstOfThisMonth.getTime() - 1)
        const firstOfPrevMonth = new Date(lastOfPrevMonth.getFullYear(), lastOfPrevMonth.getMonth(), 1)
        filtered = source.filter((o) => {
          const d = getDate(o)
          return d >= firstOfPrevMonth && d <= lastOfPrevMonth
        })
      }

      const total = filtered.reduce((sum, o) => sum + getAmount(o), 0)
      const ordersCount = filtered.length
      const averageOrderValue = ordersCount > 0 ? total / ordersCount : 0

      const now = new Date()
      const msInDay = 24 * 60 * 60 * 1000
      const last7DaysThreshold = new Date(now.getTime() - 7 * msInDay)
      const last30DaysThreshold = new Date(now.getTime() - 30 * msInDay)

      const last7Days = filtered
        .filter((o) => getDate(o) >= last7DaysThreshold)
        .reduce((sum, o) => sum + getAmount(o), 0)

      const last30Days = filtered
        .filter((o) => getDate(o) >= last30DaysThreshold)
        .reduce((sum, o) => sum + getAmount(o), 0)

      const byShopMap = new Map<string, number>()
      const itemAgg = new Map<string, { qty: number; amount: number }>()
      const values: number[] = []
      for (const o of filtered) {
        const amount = getAmount(o)
        values.push(amount)
        const shopName = o.shop?.name || o.order_items?.[0]?.shop_name || "Unknown"
        byShopMap.set(shopName, (byShopMap.get(shopName) || 0) + amount)
        for (const it of o.order_items || []) {
          const key = it.name || "Unknown"
          const priceNum = Number(it.price ?? 0)
          const qtyNum = Number(it.quantity ?? 0)
          const prev = itemAgg.get(key) || { qty: 0, amount: 0 }
          itemAgg.set(key, { qty: prev.qty + qtyNum, amount: prev.amount + priceNum * qtyNum })
        }
      }
      const byShop = Array.from(byShopMap.entries())
        .map(([shop, amount]) => ({ shop, amount }))
        .sort((a, b) => b.amount - a.amount)
      const topItems = Array.from(itemAgg.entries())
        .map(([item, v]) => ({ item, qty: v.qty, amount: v.amount }))
        .sort((a, b) => b.amount - a.amount)
        .slice(0, 5)

      // Per-day for last 30 days
      const perDayMap = new Map<string, { amount: number; orders: number }>()
      const cutoff30 = new Date(now.getTime() - 30 * msInDay)
      for (const o of filtered) {
        const d = getDate(o)
        if (isNaN(d.getTime()) || d < cutoff30) continue
        const key = d.toISOString().slice(0, 10)
        const prev = perDayMap.get(key) || { amount: 0, orders: 0 }
        perDayMap.set(key, { amount: prev.amount + getAmount(o), orders: prev.orders + 1 })
      }
      const perDay = Array.from(perDayMap.entries())
        .map(([date, v]) => ({ date, amount: v.amount, orders: v.orders }))
        .sort((a, b) => (a.date < b.date ? 1 : -1))

      let medianOrderValue = 0, minOrderValue = 0, maxOrderValue = 0
      if (values.length > 0) {
        const sorted = [...values].sort((a, b) => a - b)
        const mid = Math.floor(sorted.length / 2)
        medianOrderValue = sorted.length % 2 !== 0 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2
        minOrderValue = sorted[0]
        maxOrderValue = sorted[sorted.length - 1]
      }

      setSpendingDetails({
        totalSpent: total,
        ordersCount,
        averageOrderValue,
        last7Days,
        last30Days,
        byShop,
        topItems,
        perDay,
        medianOrderValue,
        minOrderValue,
        maxOrderValue,
      })
    }
    compute(paidOrders, timeFilter)
  }, [paidOrders, timeFilter])

  const SkeletonLoader = () => (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <div className="bg-white shadow-sm border-b pt-20 md:pt-32">
        <div className="max-w-4xl mx-auto px-4 py-6">
          <div className="flex items-center space-x-4">
            <div className="w-8 h-8 bg-gray-200 rounded-full animate-pulse"></div>
            <div>
              <div className="w-32 h-6 bg-gray-200 rounded animate-pulse mb-2"></div>
              <div className="w-48 h-4 bg-gray-200 rounded animate-pulse"></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )

  if (loading) return <SkeletonLoader />

  if (error || !profile) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="pt-20 md:pt-32">
          <div className="max-w-7xl mx-auto px-4 py-8">
            <div className="flex items-center justify-center h-64">
              <Card className="max-w-md w-full">
                <CardContent className="p-8 text-center">
                  <AlertCircle className="mx-auto text-red-500 mb-4" size={48} />
                  <p className="text-red-600 mb-4 text-lg">{error}</p>
                  <Button onClick={() => window.location.reload()} className="bg-purple-600 hover:bg-purple-700">
                    Retry
                  </Button>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </div>
    )
  }

  const initials = (profile.name || profile.email || '?').trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase()
  const yearLabel = profile.year ? (yearNames[profile.year] || `Year ${profile.year}`) : ''
  const deptLabel = profile.department ? (deptNames[profile.department] || profile.department) : ''
  const maxShop = Math.max(1, ...spendingDetails.byShop.map((s) => s.amount))

  const handleLogout = () => {
    logout()
    if (user?.role === 'admin') navigate('/backoffice/login', { replace: true })
    else if (user?.role === 'shopAdmin') navigate('/shopadmin/login', { replace: true })
    else navigate('/login', { replace: true })
  }

  const menu = [
    { icon: Receipt, title: 'My Orders', sub: `${spendingDetails.ordersCount} paid order${spendingDetails.ordersCount === 1 ? '' : 's'} · track status and bills`, to: '/orders' },
    { icon: ShoppingCart, title: 'Cart', sub: 'Items waiting for checkout', to: '/cart' },
    { icon: Store, title: 'Browse shops', sub: 'Canteens and stores on campus', to: '/' },
    { icon: KeyRound, title: 'Change password', sub: 'Reset with an OTP sent to your email', to: '/forgot-password' },
  ]

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <Navbar />

      <div className="w-full max-w-3xl mx-auto px-4 pt-24 md:pt-32 pb-10 space-y-4">
        <button
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 px-0 text-sm font-medium text-purple-600 hover:text-purple-700"
        >
          <ArrowLeft size={18} /> Back
        </button>

        {/* Profile */}
        <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 flex items-center gap-4">
          <div className="h-16 w-16 shrink-0 rounded-full bg-gradient-to-br from-purple-500 to-purple-700 text-white flex items-center justify-center text-xl font-bold shadow-md">
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5">
              <h1 className="text-lg sm:text-xl font-bold text-gray-900 truncate">{profile.name}</h1>
              {profile.is_verified !== false && <BadgeCheck size={18} className="shrink-0 text-purple-600" aria-label="Verified" />}
            </div>
            <p className="text-sm text-gray-500 truncate">{profile.email}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-xs font-medium capitalize text-purple-700">{profile.role}</span>
              {profile.roll_no && <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-700">{profile.roll_no}</span>}
              {yearLabel && <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-700">{yearLabel}</span>}
            </div>
            {deptLabel && <p className="mt-1.5 text-xs text-gray-500 line-clamp-2">{deptLabel}</p>}
          </div>
        </section>

        {/* Wallet */}
        <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-purple-600 via-purple-700 to-indigo-700 p-5 text-white shadow-lg">
          <div aria-hidden className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-white/10" />
          <div aria-hidden className="absolute -right-4 bottom-[-3rem] h-32 w-32 rounded-full bg-white/5" />
          <div className="relative flex items-start justify-between gap-4">
            <div>
              <p className="flex items-center gap-2 text-sm text-purple-100"><Wallet size={16} /> REC Wallet</p>
              <p className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight">₹{(Number(balance) || 0).toFixed(2)}</p>
              <p className="mt-1 text-sm text-purple-100">Available for payments at all campus shops</p>
            </div>
          </div>
        </section>

        {/* Quick stats */}
        <section className="grid grid-cols-3 gap-3">
          {[
            { icon: TrendingUp, label: 'Total spent', value: `₹${spending.total.toFixed(0)}` },
            { icon: CalendarDays, label: 'This month', value: `₹${spending.thisMonth.toFixed(0)}` },
            { icon: ShoppingBag, label: 'Orders', value: String(spendingDetails.ordersCount) },
          ].map(({ icon: Icon, label, value }) => (
            <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-3 sm:p-4">
              <Icon size={18} className="text-purple-600" />
              <p className="mt-2 text-lg sm:text-xl font-bold text-gray-900 truncate">{value}</p>
              <p className="text-xs text-gray-500">{label}</p>
            </div>
          ))}
        </section>

        {/* Menu */}
        <section className="bg-white rounded-2xl border border-gray-100 shadow-sm divide-y divide-gray-100 overflow-hidden">
          {menu.map(({ icon: Icon, title, sub, to }) => (
            <button
              key={title}
              onClick={() => navigate(to)}
              className="w-full flex items-center gap-3 px-4 py-3.5 text-left hover:bg-gray-50 active:bg-gray-100 transition-colors"
            >
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-purple-50 text-purple-600"><Icon size={19} /></span>
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold text-gray-900">{title}</span>
                <span className="block text-xs text-gray-500 truncate">{sub}</span>
              </span>
              <ChevronRight size={18} className="shrink-0 text-gray-400" />
            </button>
          ))}
        </section>

        {/* Spending insights */}
        {spendingDetails.ordersCount > 0 && (
          <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-gray-900">Your spending</h2>
              <span className="text-xs text-gray-500">avg ₹{spendingDetails.averageOrderValue.toFixed(0)} / order</span>
            </div>
            {spendingDetails.byShop.length > 0 && (
              <div className="space-y-3">
                <p className="text-xs font-medium uppercase tracking-wider text-gray-500">Where you spend</p>
                {spendingDetails.byShop.slice(0, 5).map((s) => (
                  <div key={s.shop}>
                    <div className="flex justify-between text-sm"><span className="text-gray-800 truncate pr-2">{s.shop}</span><span className="font-semibold text-gray-900">₹{s.amount.toFixed(0)}</span></div>
                    <div className="mt-1 h-2 rounded-full bg-gray-100"><div className="h-2 rounded-full bg-gradient-to-r from-purple-500 to-purple-700" style={{ width: `${Math.max(4, (s.amount / maxShop) * 100)}%` }} /></div>
                  </div>
                ))}
              </div>
            )}
            {spendingDetails.topItems.length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-gray-500 mb-2">Your favourites</p>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie data={spendingDetails.topItems} dataKey="amount" nameKey="item" innerRadius={45} outerRadius={80} paddingAngle={2}>
                        {spendingDetails.topItems.map((_, idx) => (
                          <Cell key={`cell-${idx}`} fill={["#7c3aed", "#6366f1", "#22c55e", "#f59e0b", "#ef4444"][idx % 5]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(v: any, _n: any, e: any) => [`₹${Number(v).toFixed(2)}`, (e && e.payload && e.payload.item) || 'Item']} />
                      <Legend layout="horizontal" verticalAlign="bottom" align="center" wrapperStyle={{ fontSize: 12 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </section>
        )}

        {/* Logout */}
        <button
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 rounded-2xl border border-red-100 bg-white py-3.5 text-sm font-semibold text-red-600 shadow-sm hover:bg-red-50 active:bg-red-100 transition-colors"
        >
          <LogOut size={18} /> Log out
        </button>
        <p className="text-center text-xs text-gray-400">REC Kiosk · Rajalakshmi Engineering College</p>
      </div>
    </div>
  )
}

export default ProfilePage