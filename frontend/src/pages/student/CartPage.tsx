"use client"

import type React from "react"
import { useCallback, useEffect, useMemo, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import {
  AlertCircle, ArrowLeft, BadgePercent, Check, ChevronDown, CreditCard, Minus, Plus, ShieldCheck,
  ShoppingBag, Store, Tag, Trash2, Wallet, X, Loader2, Sparkles,
} from "lucide-react"
import { toast } from "sonner"
import api from "../../api"
import { getMediaUrl } from "../../lib/utils"
import { useCart } from "../../context/CartContext"
import { useAuth } from "../../context/AuthContext"
import { useSiteConfig } from "../../context/SiteConfigContext"
import { useWallet } from "../../context/WalletContext"
import Navbar from "../../components/Navbar"
import OrderSuccess from "../../components/OrderSuccess"

const idOf = (v: any): string => (typeof v === "object" && v !== null ? v.id : v) || ""
const UUID = /^[0-9a-fA-F-]{36}$/

interface Bill { subtotal: number; discount: number; total: number; offer: { title: string; code: string; summary: string } | null; message: string; error: string; hint: string }
interface AvailableOffer { id: string; title: string; description: string; code: string; automatic: boolean; summary: string; usable: boolean; reason: string }

const CartPage: React.FC = () => {
  const { cartItems, removeFromCart, updateQuantity, getItemsByShop } = useCart()
  const { user } = useAuth()
  const { balance, refreshBalance } = useWallet()
  const { config, isOrderingAllowed } = useSiteConfig()
  const navigate = useNavigate()

  const groups = getItemsByShop()
  const shopIds = Object.keys(groups).filter((id) => UUID.test(id))
  const [shopId, setShopId] = useState<string>("")
  useEffect(() => {
    if (!shopIds.includes(shopId)) setShopId(shopIds[0] || "")
  }, [shopIds.join(","), shopId]) // eslint-disable-line react-hooks/exhaustive-deps

  const items = useMemo(() => (groups[shopId]?.items || []).filter((i) => UUID.test(idOf(i.product_id))), [groups, shopId])
  const shopName = groups[shopId]?.shop_name || "Shop"
  const localTotal = items.reduce((s, i) => s + Number(i.price) * i.quantity, 0)

  const [couponInput, setCouponInput] = useState("")
  const [appliedCode, setAppliedCode] = useState("")
  const [bill, setBill] = useState<Bill | null>(null)
  const [billLoading, setBillLoading] = useState(false)
  const [offers, setOffers] = useState<AvailableOffer[]>([])
  const [showAllOffers, setShowAllOffers] = useState(false)
  const [sheet, setSheet] = useState(false)
  const [agree, setAgree] = useState(false)
  const [paying, setPaying] = useState<"" | "balance" | "payu">("")
  const [success, setSuccess] = useState<{ orderId: string; saved: number } | null>(null)

  const payload = useMemo(() => items.map((i) => ({ product_id: idOf(i.product_id), quantity: i.quantity })), [items])

  // Server-side bill (prices + offers). Re-checked whenever the cart or coupon changes.
  useEffect(() => {
    if (!shopId || payload.length === 0) { setBill(null); return }
    let alive = true
    setBillLoading(true)
    const t = window.setTimeout(async () => {
      try {
        const { data } = await api.post("/api/offers/preview/", { shop_id: shopId, order_items: payload, offer_code: appliedCode || undefined })
        if (!alive) return
        setBill({ subtotal: Number(data.subtotal), discount: Number(data.discount), total: Number(data.total), offer: data.offer, message: data.message, error: data.error, hint: data.hint })
        if (data.error && appliedCode) { toast.error(data.error); setAppliedCode("") }
      } catch (e: any) {
        if (alive) setBill({ subtotal: localTotal, discount: 0, total: localTotal, offer: null, message: "", error: e.response?.data?.error || "", hint: "" })
      } finally {
        if (alive) setBillLoading(false)
      }
    }, 250)
    return () => { alive = false; window.clearTimeout(t) }
  }, [shopId, JSON.stringify(payload), appliedCode]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!shopId) return
    api.get(`/api/offers/available/?shop_id=${shopId}`).then(({ data }) => setOffers(Array.isArray(data) ? data : [])).catch(() => setOffers([]))
  }, [shopId])

  const toPay = bill ? bill.total : localTotal
  const saved = bill?.discount || 0
  const blocked = !!config && (!config.ordering_enabled || !isOrderingAllowed(user?.year, user?.department))
  const blockedMsg = config && !config.ordering_enabled
    ? "Ordering is paused right now. Please try again later."
    : "Ordering is currently restricted for your year or department."

  const applyCode = (code: string) => {
    const c = code.trim().toUpperCase()
    if (!c) return
    setAppliedCode(c)
    setCouponInput("")
  }

  const changeQty = (item: any, q: number) => {
    const pid = idOf(item.product_id), sid = idOf(item.shop_id)
    if (q <= 0) removeFromCart(pid, sid)
    else if (item.stock_mode === "stock" && q > item.stock) toast.error(`Only ${item.stock} left of ${item.name}`)
    else updateQuantity(pid, sid, q)
  }

  const clearThisShop = () => items.forEach((i) => removeFromCart(idOf(i.product_id), idOf(i.shop_id)))

  const placeOrder = useCallback(async (method: "balance" | "payu") => {
    if (blocked) { toast.error(blockedMsg); return }
    if (!agree) { toast.error("Please accept the order and refund rules first"); return }
    if (method === "balance" && balance < toPay) {
      toast.error(`Not enough wallet balance. You need ₹${(toPay - balance).toFixed(2)} more.`)
      return
    }
    setPaying(method)
    try {
      const { data } = await api.post("/api/orders/", {
        order_items: payload, shop_id: shopId, total_price: toPay, paymentMethod: method,
        offer_code: appliedCode || undefined,
      })
      if (method === "payu") {
        const url = data.payu_url, params = data.payu_params
        if (!url || !params) throw new Error("Payment gateway did not respond. Please try again.")
        clearThisShop()
        const form = document.createElement("form")
        form.method = "POST"; form.action = url; form.style.display = "none"
        Object.entries(params).forEach(([k, v]) => {
          const input = document.createElement("input"); input.type = "hidden"; input.name = k; input.value = String(v ?? ""); form.appendChild(input)
        })
        document.body.appendChild(form); form.submit()
        return
      }
      clearThisShop()
      setSheet(false)
      try { await refreshBalance() } catch { /* ignore */ }
      setSuccess({ orderId: data.order.id, saved })
    } catch (error: any) {
      const d = error.response?.data || {}
      if (d.code === "PRICE_CHANGED") toast.error("Prices changed. Your bill has been updated — please check and pay again.")
      else toast.error(d.error || error.message || "Could not place the order")
      if (d.code === "OFFER_INVALID") setAppliedCode("")
      setPaying("")
    }
  }, [agree, appliedCode, balance, blocked, blockedMsg, payload, refreshBalance, saved, shopId, toPay]) // eslint-disable-line react-hooks/exhaustive-deps

  const visibleOffers = showAllOffers ? offers : offers.slice(0, 2)

  // ---------- empty cart
  if (cartItems.length === 0 && !success) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="max-w-xl mx-auto px-4 pt-28 md:pt-36 pb-12 text-center">
          <div className="mx-auto mb-6 flex h-28 w-28 items-center justify-center rounded-full bg-purple-100">
            <ShoppingBag size={52} className="text-purple-600" />
          </div>
          <h1 className="text-2xl font-bold text-gray-900">Your cart is empty</h1>
          <p className="mt-2 text-gray-600">Hungry? Browse the canteens and shops on campus and add something tasty.</p>
          <Link to="/" className="mt-8 inline-flex items-center gap-2 rounded-xl bg-purple-600 px-6 py-3 font-semibold text-white shadow-md hover:bg-purple-700">
            <Store size={18} /> Browse shops
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <OrderSuccess
        open={!!success}
        subtitle={`${shopName} has your order`}
        saved={success?.saved}
        onDone={() => success && navigate(`/order/${success.orderId}`, { replace: true })}
      />

      <div className="max-w-5xl mx-auto px-4 pt-24 md:pt-32 pb-36 lg:pb-12">
        <div className="mb-5 flex items-center gap-3">
          <button onClick={() => navigate(-1)} aria-label="Back" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white p-0 text-gray-700 shadow-sm hover:bg-gray-100">
            <ArrowLeft size={20} />
          </button>
          <div className="min-w-0">
            <h1 className="text-2xl font-bold text-gray-900">Cart</h1>
            <p className="text-sm text-gray-500 truncate">{items.length} item{items.length === 1 ? "" : "s"} from {shopName}</p>
          </div>
        </div>

        {shopIds.length > 1 && (
          <div className="mb-4 rounded-2xl border border-amber-200 bg-amber-50 p-3">
            <p className="text-sm font-medium text-amber-900">You have items from {shopIds.length} shops. Each shop is a separate order — pick one to check out:</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {shopIds.map((id) => (
                <button key={id} onClick={() => setShopId(id)}
                  className={`rounded-full border px-3 py-1.5 text-sm font-medium ${id === shopId ? "border-purple-600 bg-purple-600 text-white" : "border-amber-300 bg-white text-gray-800 hover:bg-amber-100"}`}>
                  {groups[id].shop_name} · {groups[id].items.reduce((n, i) => n + i.quantity, 0)}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="grid gap-4 lg:grid-cols-[1fr_380px] lg:items-start">
          {/* ---------- left: items + offers */}
          <div className="min-w-0 space-y-4">
            <section className="rounded-2xl border border-gray-100 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-gray-100 px-4 py-3">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-purple-50 text-purple-600"><Store size={18} /></span>
                  <p className="font-semibold text-gray-900 truncate">{shopName}</p>
                </div>
                <button onClick={clearThisShop} className="px-0 text-xs font-medium text-gray-500 hover:text-red-600">Clear</button>
              </div>
              <ul className="divide-y divide-gray-100">
                {items.map((item) => (
                  <li key={idOf(item.product_id)} className="flex items-center gap-3 px-4 py-3">
                    <img src={getMediaUrl(item.image)} alt="" className="h-14 w-14 shrink-0 rounded-xl object-cover bg-purple-50" />
                    <div className="min-w-0 flex-1">
                      <p className="font-medium text-gray-900 line-clamp-2">{item.name}</p>
                      <p className="text-sm text-gray-500">₹{Number(item.price).toFixed(2)}</p>
                    </div>
                    <div className="flex flex-col items-end gap-1.5">
                      <div className="flex items-center rounded-lg border border-purple-200 bg-purple-50 text-purple-700">
                        <button onClick={() => changeQty(item, item.quantity - 1)} aria-label={item.quantity === 1 ? "Remove" : "One less"} className="flex h-8 w-8 items-center justify-center p-0 hover:bg-purple-100 rounded-l-lg">
                          {item.quantity === 1 ? <Trash2 size={14} /> : <Minus size={14} />}
                        </button>
                        <span className="w-7 text-center text-sm font-bold">{item.quantity}</span>
                        <button onClick={() => changeQty(item, item.quantity + 1)} aria-label="One more" className="flex h-8 w-8 items-center justify-center p-0 hover:bg-purple-100 rounded-r-lg">
                          <Plus size={14} />
                        </button>
                      </div>
                      <p className="text-sm font-semibold text-gray-900">₹{(Number(item.price) * item.quantity).toFixed(2)}</p>
                    </div>
                  </li>
                ))}
              </ul>
              <Link to={`/shop/${shopId}`} className="flex items-center gap-2 border-t border-gray-100 px-4 py-3 text-sm font-medium text-purple-700 hover:bg-purple-50 rounded-b-2xl">
                <Plus size={16} /> Add more items
              </Link>
            </section>

            {/* Offers */}
            <section className="rounded-2xl border border-gray-100 bg-white p-4 shadow-sm">
              <h2 className="flex items-center gap-2 text-base font-semibold text-gray-900"><BadgePercent size={18} className="text-purple-600" /> Offers & savings</h2>

              {bill?.offer && saved > 0 && (
                <div className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-green-200 bg-green-50 px-3 py-2.5">
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-green-600 text-white"><Check size={15} /></span>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-green-800 truncate">You save ₹{saved.toFixed(2)} with {bill.offer.code || bill.offer.title}</p>
                      <p className="text-xs text-green-700 truncate">{bill.offer.summary}</p>
                    </div>
                  </div>
                  {appliedCode && (
                    <button onClick={() => setAppliedCode("")} className="px-0 text-xs font-semibold text-green-800 hover:underline">Remove</button>
                  )}
                </div>
              )}

              {bill?.hint && (
                <p className="mt-3 flex items-center gap-2 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-800">
                  <Sparkles size={16} className="shrink-0" /> {bill.hint}
                </p>
              )}

              <form onSubmit={(e) => { e.preventDefault(); applyCode(couponInput) }} className="mt-3 flex gap-2">
                <div className="flex flex-1 items-center gap-2 rounded-xl border border-gray-200 bg-gray-50 px-3 focus-within:border-purple-400 focus-within:bg-white">
                  <Tag size={16} className="text-gray-400" />
                  <input value={couponInput} onChange={(e) => setCouponInput(e.target.value.toUpperCase())} placeholder="Enter coupon code"
                    aria-label="Coupon code" maxLength={20}
                    className="h-11 min-w-0 flex-1 !border-0 !bg-transparent !p-0 !shadow-none !ring-0 text-sm font-medium uppercase tracking-wide text-gray-900 placeholder:normal-case placeholder:tracking-normal placeholder:text-gray-400 focus:outline-none" />
                </div>
                <button type="submit" disabled={!couponInput.trim()} className="rounded-xl bg-purple-600 px-4 text-sm font-semibold text-white disabled:opacity-40">Apply</button>
              </form>

              {offers.length > 0 && (
                <ul className="mt-3 space-y-2">
                  {visibleOffers.map((o) => {
                    const isApplied = bill?.offer && ((o.code && bill.offer.code === o.code) || (!o.code && bill.offer.title === o.title))
                    return (
                      <li key={o.id} className={`flex items-center justify-between gap-3 rounded-xl border border-dashed px-3 py-2.5 ${isApplied ? "border-green-300 bg-green-50/50" : "border-purple-200"}`}>
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-gray-900">{o.title}</p>
                          <p className="text-xs text-gray-600">{o.summary}{o.description ? ` · ${o.description}` : ""}</p>
                          {o.code && <span className="mt-1 inline-block rounded-md border border-purple-200 bg-purple-50 px-1.5 py-0.5 font-mono text-[11px] font-bold tracking-wider text-purple-700">{o.code}</span>}
                          {!o.usable && <p className="mt-0.5 text-xs text-red-600">{o.reason}</p>}
                        </div>
                        {isApplied ? (
                          <span className="shrink-0 text-xs font-semibold text-green-700">Applied</span>
                        ) : o.automatic ? (
                          <span className="shrink-0 text-xs text-gray-500">Auto</span>
                        ) : (
                          <button disabled={!o.usable} onClick={() => applyCode(o.code)} className="shrink-0 rounded-lg px-2 text-sm font-semibold text-purple-700 hover:bg-purple-50 disabled:opacity-40">Apply</button>
                        )}
                      </li>
                    )
                  })}
                  {offers.length > 2 && (
                    <button onClick={() => setShowAllOffers((v) => !v)} className="flex items-center gap-1 px-0 text-sm font-medium text-purple-700">
                      {showAllOffers ? "Show fewer" : `View all ${offers.length} offers`} <ChevronDown size={14} className={showAllOffers ? "rotate-180" : ""} />
                    </button>
                  )}
                </ul>
              )}
            </section>
          </div>

          {/* ---------- right: bill */}
          <aside className="min-w-0 space-y-4 lg:sticky lg:top-28">
            <section className="rounded-2xl border border-gray-100 bg-white p-4 shadow-sm">
              <h2 className="text-base font-semibold text-gray-900">Bill details</h2>
              <dl className="mt-3 space-y-2 text-sm">
                <div className="flex justify-between text-gray-700"><dt>Item total</dt><dd>₹{(bill ? bill.subtotal : localTotal).toFixed(2)}</dd></div>
                {saved > 0 && (
                  <div className="flex justify-between text-green-700"><dt>Offer discount{bill?.offer?.code ? ` (${bill.offer.code})` : ""}</dt><dd>− ₹{saved.toFixed(2)}</dd></div>
                )}
                <div className="flex justify-between text-gray-700"><dt>Platform fee</dt><dd className="text-green-700">FREE</dd></div>
                <div className="my-2 border-t border-dashed border-gray-200" />
                <div className="flex justify-between text-base font-bold text-gray-900"><dt>To pay</dt><dd className="flex items-center gap-2">{billLoading && <Loader2 size={14} className="animate-spin text-gray-400" />}₹{toPay.toFixed(2)}</dd></div>
              </dl>
              {saved > 0 && <p className="mt-3 rounded-lg bg-green-50 px-3 py-2 text-center text-sm font-semibold text-green-700">🎉 You're saving ₹{saved.toFixed(2)} on this order</p>}
              {bill?.error && !appliedCode && <p className="mt-3 flex gap-2 text-sm text-red-600"><AlertCircle size={16} className="shrink-0" />{bill.error}</p>}
            </section>

            <section className="rounded-2xl border border-gray-100 bg-white p-4 shadow-sm text-sm text-gray-600">
              <p className="flex items-center gap-2 font-semibold text-gray-900"><ShieldCheck size={17} className="text-purple-600" /> Before you pay</p>
              <ul className="mt-2 space-y-1.5 list-disc pl-5">
                <li>Show your order number at the counter to collect your food.</li>
                <li>Not collected in time? The full amount goes back to your REC wallet automatically.</li>
                <li>Once your order is handed over, it can't be refunded.</li>
              </ul>
            </section>

            <div className="hidden lg:block">
              <button onClick={() => (blocked ? toast.error(blockedMsg) : setSheet(true))} disabled={!bill || items.length === 0}
                className="flex w-full items-center justify-between rounded-2xl bg-purple-600 px-5 py-4 text-white shadow-lg hover:bg-purple-700 disabled:opacity-50">
                <span className="text-left"><span className="block text-lg font-bold">₹{toPay.toFixed(2)}</span><span className="block text-xs text-purple-100">TOTAL</span></span>
                <span className="font-semibold">Proceed to pay →</span>
              </button>
            </div>
          </aside>
        </div>
      </div>

      {/* sticky pay bar on phones */}
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-gray-200 bg-white/95 px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3 backdrop-blur lg:hidden">
        {blocked && <p className="mb-2 text-center text-xs text-red-600">{blockedMsg}</p>}
        <button onClick={() => (blocked ? toast.error(blockedMsg) : setSheet(true))} disabled={!bill || items.length === 0}
          className="flex w-full items-center justify-between rounded-2xl bg-purple-600 px-5 py-3.5 text-white shadow-lg active:bg-purple-700 disabled:opacity-50">
          <span className="text-left"><span className="block text-lg font-bold leading-tight">₹{toPay.toFixed(2)}</span><span className="block text-[11px] text-purple-100">{saved > 0 ? `Saved ₹${saved.toFixed(0)}` : "TOTAL"}</span></span>
          <span className="font-semibold">Proceed to pay →</span>
        </button>
      </div>

      {/* payment sheet */}
      {sheet && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 sm:items-center" onClick={() => !paying && setSheet(false)}>
          <div className="w-full max-w-md rounded-t-3xl bg-white p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] shadow-2xl sm:rounded-3xl" onClick={(e) => e.stopPropagation()}>
            <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-gray-300 sm:hidden" />
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-gray-900">Pay ₹{toPay.toFixed(2)}</h2>
              <button onClick={() => !paying && setSheet(false)} aria-label="Close" className="rounded-full p-1.5 text-gray-500 hover:bg-gray-100"><X size={18} /></button>
            </div>
            <p className="text-sm text-gray-500">{shopName}{saved > 0 ? ` · you save ₹${saved.toFixed(2)}` : ""}</p>

            <div className="mt-4 space-y-3">
              <button onClick={() => placeOrder("balance")} disabled={!!paying || balance < toPay}
                className="flex w-full items-center gap-3 rounded-2xl border-2 border-purple-200 p-4 text-left hover:border-purple-500 hover:bg-purple-50 disabled:cursor-not-allowed disabled:opacity-60">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-purple-600 text-white"><Wallet size={20} /></span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-gray-900">REC Wallet</span>
                  <span className={`block text-xs ${balance < toPay ? "text-red-600" : "text-gray-500"}`}>
                    Balance ₹{Number(balance || 0).toFixed(2)}{balance < toPay ? ` · need ₹${(toPay - balance).toFixed(2)} more` : " · instant, no extra step"}
                  </span>
                </span>
                {paying === "balance" ? <Loader2 className="animate-spin text-purple-600" size={20} /> : null}
              </button>
              <button onClick={() => placeOrder("payu")} disabled={!!paying}
                className="flex w-full items-center gap-3 rounded-2xl border-2 border-gray-200 p-4 text-left hover:border-purple-500 hover:bg-purple-50 disabled:opacity-60">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white"><CreditCard size={20} /></span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-gray-900">UPI, cards & net banking</span>
                  <span className="block text-xs text-gray-500">Secure payment by PayU</span>
                </span>
                {paying === "payu" ? <Loader2 className="animate-spin text-emerald-600" size={20} /> : null}
              </button>
            </div>

            <label className="mt-4 flex cursor-pointer items-start gap-2.5 text-sm text-gray-600">
              <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-purple-600" />
              <span>I'll collect my order before it expires. If I don't, the amount is refunded to my REC wallet; collected orders can't be refunded.</span>
            </label>
          </div>
        </div>
      )}

      {paying === "payu" && (
        <div className="fixed inset-0 z-[60] flex flex-col items-center justify-center bg-white/95 text-center">
          <Loader2 size={44} className="animate-spin text-purple-600" />
          <p className="mt-4 text-lg font-semibold text-gray-900">Opening secure payment…</p>
          <p className="text-sm text-gray-500">Please don't close this page</p>
        </div>
      )}
    </div>
  )
}

export default CartPage
