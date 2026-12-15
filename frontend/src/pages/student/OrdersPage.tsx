"use client"

import type React from "react"
import { useEffect, useState, useCallback, useMemo } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import api from "../../api"
import { Package, AlertCircle, Trash2, ArrowLeft, Clock, CheckCircle, XCircle } from "lucide-react"
import { getMediaUrl } from "../../lib/utils"
// import { toast } from 'sonner'
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card"
import { Badge } from "../../components/ui/badge"
import { Button } from "../../components/ui/button"
import Navbar from "../../components/Navbar"
import { useEventStream } from "../../context/EventStreamContext"
import { useEventStreamSubscription } from "../../hooks/useEventStreamSubscription"
import type { OrderVerificationEvent } from "../../lib/realtime"

interface Order {
  _id: string
  order_id: string
  createdAt: string
  total_price: number
  is_paid: boolean
  is_verified: boolean
  status: "pending" | "completed" | "expired"
  order_items: Array<{
    name: string
    quantity: number
    image: string
    price: number
  }>
  qr_code?: string
  qr_valid_until?: string
  payment_result?: any
  final_validity?: string
  // Optional fields from API we may receive; kept optional to avoid breaking existing UI
  id?: string
  shop?: { id?: string; _id?: string; name?: string } | string
}

const OrdersPage: React.FC = () => {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const paymentQuery = searchParams.get('payment')
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [billHtml, setBillHtml] = useState<string | null>(null)
  const [billOpen, setBillOpen] = useState<boolean>(false)
  const { register } = useEventStream()

  const fetchOrders = useCallback(async () => {
    try {
      setLoading(true)
      const { data } = await api.get("/api/orders/myorders")
      setOrders(data.results || data)
      setError(null)
    } catch (err) {
      setError("Failed to load orders")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchOrders()
  }, [fetchOrders])

  const orderShopIds = useMemo(() => {
    const uniqueShopIds = new Set<string>()
    orders.forEach((order) => {
      const shopId = typeof order.shop === "string" ? order.shop : (order.shop?.id || (order.shop as any)?._id)
      if (shopId) uniqueShopIds.add(String(shopId))
    })
    return Array.from(uniqueShopIds)
  }, [orders])

  useEventStreamSubscription(register, {
    shopIds: orderShopIds,
    events: {
      order_verification: (payload) => {
        const data = payload as OrderVerificationEvent
        const incomingDbId = (data.order_data?.id || data.order_data?._id || data.order_id)?.toString?.()
        const incomingCode = (data.order_data?.order_id || data.order_id)?.toString?.()

        setOrders((prev) =>
          prev.map((order) => {
            const ordDbId = (order.id || order._id || "").toString()
            const ordCode = (order.order_id || "").toString()
            const dbIdMatch = incomingDbId && ordDbId && String(ordDbId) === String(incomingDbId)
            const codeMatch = incomingCode && ordCode && String(ordCode) === String(incomingCode)

            if (dbIdMatch || codeMatch) {
              return {
                ...order,
                is_verified: Boolean(data.order_data?.is_verified ?? true),
                status: (data.order_data?.status || "completed") as Order["status"],
              }
            }
            return order
          }),
        )
      },
    },
    polling: {
      enabled: true,
      intervalMs: 12000,
      fetcher: fetchOrders,
    },
  })

  const handleDelete = async (order_id: string) => {
    if (!window.confirm("Are you sure you want to delete this order?")) {
      return
    }
    try {
      await api.delete(`/api/orders/${order_id}/`)
      // toast removed
      setOrders(orders.filter((order) => order._id !== order_id))
    } catch (error: any) {
      // toast removed
    }
  }

  const handleCancelPending = async (order: any) => {
    if (!window.confirm("Are you sure you want to cancel this pending order?")) {
      return
    }
    const orderIdToDel = order._id || order.id;
    try {
      // For pending Razorpay orders, use the cancel endpoint if order ID exists
      if (order.payment_result?.method === 'razorpay' && order.payment_result?.razorpay_order_id) {
        await api.post('/api/orders/cancel-razorpay/', {
          razorpay_order_id: order.payment_result.razorpay_order_id
        });
      } else {
        // For PayU and other orders, delete the unpaid pending order
        await api.delete(`/api/orders/${orderIdToDel}/`);
      }
      setOrders((prev) => prev.filter((o) => (o._id || o.id) !== orderIdToDel))
    } catch (error: any) {
      // ignore or alert
    }
  }

  const getStatusBadge = (status: string, isVerified: boolean, isPaid?: boolean) => {
    switch (status) {
      case "completed":
        return (
          <Badge className="bg-green-600 hover:bg-green-700 text-white">
            <CheckCircle size={12} className="mr-1" />
            Completed
          </Badge>
        )
      case "expired":
        return (
          <Badge variant="destructive">
            <XCircle size={12} className="mr-1" />
            Expired
          </Badge>
        )
      default:
        if (isPaid && !isVerified) {
          return (
            <Badge className="bg-yellow-500 hover:bg-yellow-600 text-white">
              <Clock size={12} className="mr-1" />
              Awaiting Verification
            </Badge>
          )
        }
        return (
          <Badge className="bg-yellow-500 hover:bg-yellow-600 text-white">
            <Clock size={12} className="mr-1" />
            Pending
          </Badge>
        )
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="pt-20 md:pt-32">
          <div className="max-w-7xl mx-auto px-4 py-8">
            <div className="flex items-center justify-center h-64">
              <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-purple-600"></div>
            </div>
          </div>
        </div>
      </div>
    )
  }

  if (error) {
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

  if (orders.length === 0) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="pt-20 md:pt-32">
          <div className="max-w-7xl mx-auto px-4 py-8">
            <div className="flex items-center mb-8">
              <button
                onClick={() => navigate(-1)}
                className="flex items-center text-purple-600 hover:text-purple-700 transition-colors mr-4"
              >
                <ArrowLeft size={20} className="mr-2" />
                <span className="font-medium">Back</span>
              </button>
              <h1 className="text-2xl sm:text-3xl font-bold text-gray-900">My Orders</h1>
            </div>

            <div className="text-center py-20">
              <Card className="max-w-md mx-auto">
                <CardContent className="p-12 text-center">
                  <div className="w-24 h-24 mx-auto bg-purple-100 rounded-full flex items-center justify-center mb-6">
                    <Package size={48} className="text-purple-600" />
                  </div>
                  <h2 className="text-2xl font-bold text-gray-900 mb-4">No Orders Found</h2>
                  <p className="text-gray-600 mb-8">
                    You haven't placed any orders yet. Start shopping to see your orders here!
                  </p>
                  <Link to="/">
                    <Button className="bg-purple-600 hover:bg-purple-700 text-white px-8 py-3">
                      <Package size={20} className="mr-2" />
                      Start Shopping
                    </Button>
                  </Link>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />

      <div className="pt-20 md:pt-32">
        <div className="max-w-7xl mx-auto px-4 py-8">
          {/* Header */}
          <div className="flex flex-col-reverse items-start gap-2 sm:flex-row sm:items-center sm:justify-between mb-6">
            <button onClick={() => navigate('/')} className="flex items-center text-purple-600 hover:text-purple-700 transition-colors">
              <ArrowLeft size={20} className="mr-2" />
              <span className="font-medium">Back to Home</span>
            </button>
            <div>
              <h1 className="text-3xl font-bold text-gray-900">My Orders</h1>
              <p className="text-gray-600 mt-1">
                {orders.length} order{orders.length !== 1 ? "s" : ""} found
              </p>
            </div>
          </div>

          {/* Payment query notification banners */}
          {paymentQuery === 'cancelled' && (
            <div className="mb-6 bg-yellow-50 border-l-4 border-yellow-500 text-yellow-900 p-4 rounded shadow-sm flex items-center">
              <AlertCircle className="text-yellow-600 mr-3 flex-shrink-0" size={24} />
              <div>
                <p className="font-bold text-yellow-800">Payment Cancelled</p>
                <p className="text-sm text-yellow-700">Your PayU payment was cancelled. Any pending order can be checked or cancelled below.</p>
              </div>
            </div>
          )}
          {paymentQuery === 'failed' && (
            <div className="mb-6 bg-red-50 border-l-4 border-red-500 text-red-900 p-4 rounded shadow-sm flex items-center">
              <AlertCircle className="text-red-600 mr-3 flex-shrink-0" size={24} />
              <div>
                <p className="font-bold text-red-800">Payment Incomplete or Failed</p>
                <p className="text-sm text-red-700">If your money was debited, open your order details to verify payment status with PayU.</p>
              </div>
            </div>
          )}

          {/* Orders Grid */}
          <div className="space-y-6">
            {orders.map((order) => (
              <Card key={order._id} className="overflow-hidden hover:shadow-lg transition-shadow duration-300">
                <CardHeader className="bg-purple-600 text-white">
                  <div className="flex flex-col gap-3 sm:flex-row sm:justify-between sm:items-start">
                    <div className="min-w-0">
                      <CardTitle className="text-white text-lg sm:text-xl md:text-2xl font-extrabold tracking-wide break-words">Order #{order.order_id}</CardTitle>
                      <p className="text-white/80 text-sm">
                        {new Date(order.createdAt).toLocaleDateString("en-IN", {
                          year: "numeric",
                          month: "long",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </p>
                      {order.final_validity && (
                        <p className="text-white/80 text-sm flex items-center mt-1">
                          <Clock size={14} className="mr-1" />
                          Valid till: {new Date(order.final_validity).toLocaleDateString("en-IN", {
                            year: "numeric",
                            month: "long",
                            day: "numeric",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center justify-between gap-3 sm:block sm:text-right">
                      <p className="text-white font-bold text-xl">₹{order.total_price}</p>
                      <div className="flex flex-wrap gap-2 sm:mt-2 sm:justify-end">
                        {getStatusBadge(order.status, order.is_verified, order.is_paid)}
                        {order.is_verified && (
                          <Badge className="bg-green-600 hover:bg-green-700 text-white">
                            <CheckCircle size={12} className="mr-1" />
                            Verified
                          </Badge>
                        )}
                      </div>
                    </div>
                  </div>
                </CardHeader>

                <CardContent className="p-6">
                  {/* Pending Payment Warning */}
                  {!order.is_paid && order.status === "pending" && (
                    <div className="bg-orange-50 border-l-4 border-orange-500 text-orange-800 p-3 rounded mb-4 text-sm">
                      <div className="flex items-start justify-between">
                        <div className="flex items-start">
                          <AlertCircle className="mr-2 mt-0.5 flex-shrink-0 text-orange-600" size={16} />
                          <div>
                            <strong className="font-semibold text-orange-900">
                              {order.payment_result?.method === 'payu' ? 'PayU Payment Pending' : 'Payment Pending'}
                            </strong>
                            <p className="mt-0.5 text-orange-800">
                              {order.payment_result?.method === 'payu'
                                ? 'Payment is awaiting confirmation. Click "View Order Details" to sync and verify PayU status.'
                                : 'This order is awaiting payment. Cancel it if payment was not completed.'}
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Order Items */}
                  <div className="space-y-4 mb-6">
                    <h3 className="font-semibold text-gray-900 mb-3">Order Items</h3>
                    {order.order_items.map((item, index) => (
                      <div key={index} className="flex items-center p-3 bg-gray-50 rounded-lg">
                        <div className="relative w-12 h-12 rounded-lg overflow-hidden flex-shrink-0">
                          <img
                            src={item.image ? getMediaUrl(item.image) : "https://images.pexels.com/photos/264636/pexels-photo-264636.jpeg"}
                            alt={item.name}
                            className="w-full h-full object-cover"
                          />
                        </div>
                        <div className="ml-4 flex-1">
                          <h4 className="font-medium text-gray-900">{item.name}</h4>
                          <p className="text-sm text-gray-600">
                            {item.quantity} x ₹{item.price} = ₹{item.quantity * item.price}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* QR removed: show simple confirmation after payment */}
                  {order.is_paid && !order.is_verified && order.status !== "expired" && (
                    <div className="mt-4 p-4 bg-gray-50 rounded-lg border">
                      <h4 className="font-semibold text-gray-900 mb-1">Order Placed</h4>
                      <p className="text-sm text-gray-700">Present your order ID at the counter for fulfillment.</p>
                    </div>
                  )}

                    {/* Action Buttons */}
                  <div className="flex flex-wrap gap-2 sm:gap-3 mt-6">
                    {/* View Order Details Button - Always visible */}
                    <Link to={`/order/${order._id}`} className="flex-1 min-w-[11rem]">
                      <Button
                        variant="outline"
                        className="w-full border-purple-600 text-purple-600 hover:bg-purple-50 bg-transparent"
                      >
                        <Package size={16} className="mr-2" />
                        View Order Details
                      </Button>
                    </Link>

                    {/* Bill button - available when paid */}
                    {order.is_paid && (
                      <Button
                        onClick={async () => {
                          try {
                            const tz = Intl.DateTimeFormat().resolvedOptions().timeZone
                            const { data } = await api.get(`/api/orders/${order._id}/bill/`, { params: { tz }, headers: { 'X-Timezone': tz } })
                            setBillHtml(data.html || '')
                            setBillOpen(true)
                          } catch {}
                        }}
                        className="bg-purple-600 hover:bg-purple-700 text-white"
                      >
                        Bill
                      </Button>
                    )}

                    {/* Conditional buttons based on order status */}
                    {order.status === "completed" && order.is_verified && (
                      <div className="flex gap-2">
                        <Button
                          variant="outline"
                          className="border-green-600 text-green-600 hover:bg-green-50 bg-transparent"
                          disabled
                        >
                          <CheckCircle size={16} className="mr-2" />
                          Order Completed
                        </Button>
                      </div>
                    )}

                    {!order.is_paid && order.status === "pending" && (
                      <Button
                        onClick={() => handleCancelPending(order)}
                        variant="outline"
                        className="border-orange-200 text-orange-600 hover:bg-orange-50 bg-transparent"
                      >
                        <Trash2 size={16} className="mr-2" />
                        Cancel Order
                      </Button>
                    )}

                    {order.status === "expired" && !order.is_paid && (
                      <Button
                        onClick={() => handleDelete(order._id)}
                        variant="outline"
                        className="border-red-200 text-red-600 hover:bg-red-50 bg-transparent"
                      >
                        <Trash2 size={16} className="mr-2" />
                        Delete Order
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Quick Actions */}
          <Card className="mt-8">
            <CardContent className="p-6">
              <div className="flex flex-col sm:flex-row gap-4 items-center justify-between">
                <div>
                  <h3 className="font-semibold text-gray-900 mb-1">Need something else?</h3>
                  <p className="text-gray-600 text-sm">Continue shopping or check your profile</p>
                </div>
                <div className="flex gap-3">
                  <Link to="/">
                    <Button className="bg-purple-600 hover:bg-purple-700 text-white">
                      <Package size={16} className="mr-2" />
                      Continue Shopping
                    </Button>
                  </Link>
                  <Link to="/profile">
                    <Button
                      variant="outline"
                      className="border-purple-600 text-purple-600 hover:bg-purple-50 bg-transparent"
                    >
                      View Profile
                    </Button>
                  </Link>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
        {billOpen && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
            <div className="bg-white w-[95vw] max-w-3xl max-h-[85vh] rounded-lg shadow-lg overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 border-b">
                <h3 className="font-semibold text-gray-900">Bill</h3>
                <button onClick={() => setBillOpen(false)} className="text-gray-600 hover:text-gray-900">Close</button>
              </div>
              <div className="overflow-auto" style={{maxHeight: '70vh'}}>
                <div dangerouslySetInnerHTML={{ __html: billHtml || '' }} />
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default OrdersPage

// Inline Bill Modal
// Rendered at bottom of page via state billOpen/billHtml
// Keeping simple to avoid extra dependencies
/**
 * Below modal markup injected by state above
 */
