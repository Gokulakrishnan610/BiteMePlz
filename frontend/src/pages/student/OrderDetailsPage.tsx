
import React, { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import api from '../../api';
import { ArrowLeft, AlertCircle, Trash2, Wallet, CheckCircle, RefreshCw } from 'lucide-react';
import { getMediaUrl } from '../../lib/utils';
// import { toast } from 'sonner';
import { useWallet } from '../../context/WalletContext';
import { Card, CardContent, CardHeader, CardTitle } from '../../components/ui/card';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import Navbar from '../../components/Navbar';
import OrderProgress from '../../components/OrderProgress';
import OrderSuccess from '../../components/OrderSuccess';
import PaperBillCard from '../../components/PaperBillCard';
import type { OrderStage } from '../../lib/orderStages';
import { useEventStream } from '../../context/EventStreamContext';
import { useEventStreamSubscription } from '../../hooks/useEventStreamSubscription';
import type { OrderVerificationEvent } from '../../lib/realtime';

interface OrderItem {
  name: string;
  quantity: number;
  image: string;
  price: number;
}

interface Order {
  _id: string;
  id?: string;
  createdAt: string;
  created_at?: string;
  order_id?: string;
  total_price: number;
  is_paid: boolean;
  is_verified: boolean;
  order_items: OrderItem[];
  qr_code: string;
  qr_valid_until: string;
  balance_amount: number;
  final_validity: string;
  status: 'pending' | 'completed' | 'expired';
  flow_stages?: OrderStage[];
  flow_stage?: string;
  flow_history?: { key: string; at: string }[];
  payment_result?: {
    razorpay_payment_id?: string;
    razorpay_order_id?: string;
    txnid?: string;
    mihpayid?: string;
    method?: string;
    status: string;
  };
  expires_at?: string;
  shop?: { name?: string };
  bill_printed_at?: string | null;
  bill_station_name?: string;
}

// All requests should go through the shared axios client `api` which is preconfigured

// (removed unused parseLocalDateTime helper)

const OrderDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const paymentQuery = searchParams.get('payment');
  // Coming back from PayU with a successful payment: celebrate once (per order, per device)
  const [celebrate, setCelebrate] = useState(false);
  const celebratedKey = `rf-celebrated-${id}`;
  const navigate = useNavigate();
  const { balance, refreshBalance } = useWallet();
  const [order, setOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [reconciling, setReconciling] = useState(false);
  const reconciledOnce = useRef(false);
  const [billHtml, setBillHtml] = useState<string | null>(null);
  const [billOpen, setBillOpen] = useState<boolean>(false);
  const { register } = useEventStream();

  const fetchOrder = useCallback(async () => {
    if (!id) return;
    try {
      const { data } = await api.get(`/api/orders/${id}/`);
      const normalized: Order = {
        ...data,
        _id: (data._id || data.id)?.toString?.() || '',
        createdAt: data.createdAt || data.created_at || data.created_at?.toString?.() || '',
      };
      setOrder(normalized);
      setError(null);

      try {
        await api.get(`/api/orders/${id}/group_details/`);
      } catch {
        // Group details are optional
      }

      const userStr = localStorage.getItem('user');
      if (userStr) {
        const user = JSON.parse(userStr);
        if (['student', 'staff'].includes(user.role) && normalized.order_id) {
          import('../../utils/studentLogger').then(({ logViewOrder }) => {
            logViewOrder(normalized._id, normalized.order_id!, normalized.shop?.name);
          });
        }
      }
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch order details');
    } finally {
      setLoading(false);
    }
  }, [id]);

  const handleReconcile = useCallback(async () => {
    if (!id || reconciling) return;
    try {
      setReconciling(true);
      const { data } = await api.post(`/api/orders/${id}/reconcile-payu/`);
      if (data?.order) {
        const normalized: Order = {
          ...data.order,
          _id: (data.order._id || data.order.id)?.toString?.() || '',
          createdAt: data.order.createdAt || data.order.created_at || data.order.created_at?.toString?.() || '',
        };
        setOrder(normalized);
      } else {
        await fetchOrder();
      }
      refreshBalance();
    } catch {
      await fetchOrder();
    } finally {
      setReconciling(false);
    }
  }, [id, reconciling, fetchOrder, refreshBalance]);

  const shopId = (order?.shop as any)?.id || (order?.shop as any)?._id;

  useEventStreamSubscription(register, {
    shopIds: shopId ? [String(shopId)] : [],
    events: {
      order_verification: (payload) => {
        const data = payload as OrderVerificationEvent;
        const currentOrderId = (order?._id || (order as any)?.id)?.toString?.();
        const incomingDbId = (data.order_data?.id || data.order_data?._id || data.order_id)?.toString?.();
        const incomingCode = (data.order_data?.order_id || data.order_id)?.toString?.();
        const currentCode = (order?.order_id || '')?.toString?.();
        const dbIdMatch = incomingDbId && currentOrderId && String(incomingDbId) === String(currentOrderId);
        const codeMatch = incomingCode && currentCode && String(incomingCode) === String(currentCode);

        if (dbIdMatch || codeMatch) {
          setOrder((prev) => {
            if (!prev) return prev;
            return {
              ...prev,
              is_verified: Boolean(data.order_data?.is_verified ?? true),
              status: (data.order_data?.status || 'completed') as Order['status'],
            };
          });
        }
      },
    },
    polling: {
      enabled: true,
      intervalMs: 10000,
      fetcher: fetchOrder,
    },
  });

  // Made-to-order: the shop changed this order's status step -> reload it right away
  useEventStreamSubscription(register, {
    events: {
      order_update: (payload) => {
        const data = payload as { id?: string; order_id?: string };
        const mine = String(order?._id || (order as any)?.id || '');
        if ((data.id && String(data.id) === mine) || (data.order_id && data.order_id === order?.order_id)) {
          fetchOrder();
        }
      },
    },
  });

  useEffect(() => {
    fetchOrder();
  }, [fetchOrder]);

  // If user returned with ?payment=success and order is not marked paid yet, reconcile with PayU
  useEffect(() => {
    if (order && !order.is_paid && paymentQuery === 'success' && !reconciledOnce.current) {
      reconciledOnce.current = true;
      handleReconcile();
    }
  }, [order, paymentQuery, handleReconcile]);

  useEffect(() => {
    if (order?.is_paid && paymentQuery === 'success' && !sessionStorage.getItem(celebratedKey)) {
      sessionStorage.setItem(celebratedKey, '1');
      setCelebrate(true);
    }
  }, [order?.is_paid, paymentQuery, celebratedKey]);

  useEffect(() => {
    // QR removed: no expiry tracking
    // setIsQRExpired(false);
  }, [order]);

  useEffect(() => {
    if (order?.status === 'expired' && order.is_paid && !order.is_verified) {
      // toast removed
      refreshBalance();
    }
  }, [order, refreshBalance]);

  const handleDelete = async () => {
    if (!order || !window.confirm('Are you sure you want to delete this order?')) {
      return;
    }
    try {
      setDeleting(true);
      await api.delete(`/api/orders/${(order._id || order.id)}/`);
      // toast removed
      navigate('/orders', { replace: true });
    } catch (error: any) {
      // toast removed
      setDeleting(false);
    }
  };

  const handleCancelPending = async () => {
    if (!order || !window.confirm('Are you sure you want to cancel this pending order? This action cannot be undone.')) {
      return;
    }
    try {
      setDeleting(true);
      // For pending Razorpay orders, use the cancel endpoint
      if (order.payment_result?.method === 'razorpay' && order.payment_result?.razorpay_order_id) {
        await api.post('/api/orders/cancel-razorpay/', {
          razorpay_order_id: order.payment_result.razorpay_order_id
        });
      } else {
        // For other pending orders, just delete
        await api.delete(`/api/orders/${(order._id || order.id)}/`);
      }
      // toast removed
      navigate('/orders', { replace: true });
    } catch (error: any) {
      // toast removed
      setDeleting(false);
    }
  };

  // Removed unused formatTime helper

  const formatISTTime = (date: Date | string | null) => {
    if (!date) return 'Not Set';
    const d = new Date(date);
    return d.toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
  };

  // Paid orders are kept as receipts (the server refuses to delete them); only unpaid, finished ones can go
  const canDelete = !order?.is_paid && (order?.is_verified || order?.status === 'expired');
  const isPending = !order?.is_paid && order?.status === 'pending';

  // UPDATED LOADING STATE
  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="pt-32 md:pt-40">
          <div className="max-w-7xl mx-auto px-4 py-8">
            <div className="flex items-center justify-center h-64">
              <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-purple-600"></div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // UPDATED ERROR STATE
  if (error || !order) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <div className="pt-32 md:pt-40">
          <div className="max-w-7xl mx-auto px-4 py-8">
            <div className="flex items-center justify-center h-64">
              <Card className="max-w-md w-full">
                <CardContent className="p-8 text-center">
                  <AlertCircle className="mx-auto text-red-500 mb-4" size={48} />
                  <p className="text-red-600 mb-4 text-lg">{error}</p>
                  <Button onClick={() => navigate('/orders', { replace: true })} className="bg-purple-600 hover:bg-purple-700">Back to Orders</Button>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // COMPLETELY NEW RETURN JSX
  return (
    <div className="min-h-screen bg-gray-50">
      <OrderSuccess open={celebrate} title="Payment successful!" subtitle={order?.shop?.name ? `${order.shop.name} has your order` : 'Your order is confirmed'} saved={Number((order as any)?.discount_amount || 0)} onDone={() => setCelebrate(false)} />
      <Navbar />

      <div className="pt-20 md:pt-24">
        <div className="max-w-7xl mx-auto px-4 py-8">
          {/* Header */}
          <div className="flex flex-wrap justify-between items-center gap-3 mb-6">
            <button onClick={() => navigate('/orders', { replace: true })} className="flex items-center text-purple-600 hover:text-purple-700 transition-colors">
              <ArrowLeft size={20} className="mr-2" />
              <span className="font-medium">Back to Orders</span>
            </button>
            <div className="flex flex-wrap gap-2">
              {isPending && (
                <Button onClick={handleCancelPending} disabled={deleting} variant="destructive" className="flex items-center">
                  <Trash2 size={20} className="mr-2" />
                  {deleting ? 'Cancelling...' : 'Cancel Order'}
                </Button>
              )}
              {canDelete && !isPending && (
                <Button onClick={handleDelete} disabled={deleting} variant="destructive" className="flex items-center">
                  <Trash2 size={20} className="mr-2" />
                  {deleting ? 'Deleting...' : 'Delete Order'}
                </Button>
              )}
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
            </div>
          </div>

          {/* Payment Status Notifications */}
          {paymentQuery === 'success' && (
            <div className="mb-6 bg-green-50 border-l-4 border-green-500 text-green-900 p-4 rounded shadow-sm flex items-center">
              <CheckCircle className="text-green-600 mr-3 flex-shrink-0" size={24} />
              <div>
                <p className="font-bold text-green-800">Payment Completed Successfully</p>
                <p className="text-sm text-green-700">Your PayU payment was processed. Please show your Order ID at the counter for pickup.</p>
              </div>
            </div>
          )}
          {paymentQuery === 'failed' && (
            <div className="mb-6 bg-red-50 border-l-4 border-red-500 text-red-900 p-4 rounded shadow-sm flex items-center justify-between">
              <div className="flex items-center">
                <AlertCircle className="text-red-600 mr-3 flex-shrink-0" size={24} />
                <div>
                  <p className="font-bold text-red-800">Payment Verification Pending or Failed</p>
                  <p className="text-sm text-red-700">If your money was debited from your bank/UPI, click Verify Payment below to sync with PayU.</p>
                </div>
              </div>
              <Button
                onClick={handleReconcile}
                disabled={reconciling}
                variant="outline"
                className="bg-white border-red-300 text-red-800 hover:bg-red-100 flex items-center text-sm font-semibold"
              >
                <RefreshCw size={16} className={`mr-1.5 ${reconciling ? 'animate-spin' : ''}`} />
                {reconciling ? 'Verifying...' : 'Verify Status'}
              </Button>
            </div>
          )}
          {paymentQuery === 'cancelled' && (
            <div className="mb-6 bg-yellow-50 border-l-4 border-yellow-500 text-yellow-900 p-4 rounded shadow-sm flex items-center">
              <AlertCircle className="text-yellow-600 mr-3 flex-shrink-0" size={24} />
              <div>
                <p className="font-bold text-yellow-800">Payment Cancelled</p>
                <p className="text-sm text-yellow-700">Payment was not completed. You can re-try checkout or cancel this order.</p>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {/* Main Content */}
            <div className="lg:col-span-2 space-y-6">
              {/* Order Header */}
              <Card>
                <CardHeader>
                  <div className="flex items-start justify-between">
                    <div>
                      <CardTitle className="text-2xl sm:text-3xl md:text-4xl font-extrabold text-gray-900 tracking-wide mb-4 break-words">
                        {order.order_id ? `Order #${order.order_id}` : `Order #${((order._id || order.id || '').toString()).slice(-8)}`}
                      </CardTitle>
                      {order.shop?.name && (
                        <div className="mb-3 text-sm text-gray-700">
                          <span className="font-semibold">Shop:</span> {order.shop?.name}
                        </div>
                      )}
                      <div className="flex flex-wrap gap-2 mb-4">
                        <Badge
                          variant={order.is_paid ? "default" : "destructive"}
                          className={order.is_paid ? "bg-green-600 hover:bg-green-700" : ""}
                        >
                          {order.is_paid ? 'Paid' : 'Pending'}
                        </Badge>
                        <Badge
                          variant={order.is_verified ? "default" : "secondary"}
                          className={
                            order.is_verified ? "bg-green-600 hover:bg-green-700" : "bg-yellow-500 hover:bg-yellow-600"
                          }
                        >
                          {order.bill_printed_at ? 'Paper bill printed' : order.is_verified ? 'Verified' : 'Not Verified'}
                        </Badge>
                        <Badge
                          variant={
                            order.status === 'completed'
                              ? "default"
                              : order.status === 'expired'
                                ? "destructive"
                                : "secondary"
                          }
                          className={
                            order.status === 'completed'
                              ? "bg-green-600 hover:bg-green-700"
                              : order.status === 'expired'
                                ? ""
                                : "bg-yellow-500 hover:bg-yellow-600"
                          }
                        >
                          {order.status.charAt(0).toUpperCase() + order.status.slice(1)}
                        </Badge>
                      </div>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2 text-sm text-gray-600">
                    <p>Placed on {new Date(order.createdAt || (order as any).created_at).toLocaleString()}</p>
                    {order.payment_result?.method === 'payu' && (
                      <div className="bg-purple-50 p-3 rounded border border-purple-200 mt-2">
                        <p className="font-bold text-purple-900">Payment Gateway: PayU Hosted Checkout</p>
                        {order.payment_result?.txnid && (
                          <p className="text-xs text-purple-800 font-mono mt-1">Txn ID: {order.payment_result.txnid}</p>
                        )}
                        {order.payment_result?.mihpayid && (
                          <p className="text-xs text-purple-800 font-mono mt-0.5">PayU ID: {order.payment_result.mihpayid}</p>
                        )}
                      </div>
                    )}
                    {order.payment_result?.razorpay_payment_id && (
                      <p>Payment ID: {order.payment_result.razorpay_payment_id}</p>
                    )}
                    {order.payment_result?.method === 'balance' && <p>Payment Method: Wallet Balance</p>}
                  </div>
                </CardContent>
              </Card>

              <PaperBillCard
                orderId={String(order.id || order._id)}
                orderNumber={order.order_id}
                canPrint={order.is_paid && order.status === 'pending' && !order.is_verified}
                printedAt={order.bill_printed_at}
                printedAtStation={order.bill_station_name}
                onPrinted={fetchOrder}
              />

              {/* Pending Order Warning */}
              {isPending && (
                <div className="bg-orange-50 border-l-4 border-orange-500 text-orange-800 p-4 rounded shadow-sm">
                  <div className="flex items-start justify-between">
                    <div className="flex items-start">
                      <AlertCircle className="mr-3 mt-0.5 flex-shrink-0 text-orange-600" size={20} />
                      <div>
                        <strong className="font-semibold text-orange-900">Payment Pending</strong>
                        <p className="mt-1 text-sm text-orange-800">
                          This order is awaiting payment. If you already completed payment via UPI or Net Banking, click "Verify PayU Payment" to instantly update the status.
                        </p>
                        {order.payment_result?.method === 'payu' && (
                          <Button
                            onClick={handleReconcile}
                            disabled={reconciling}
                            variant="outline"
                            className="mt-3 bg-white border-orange-300 text-orange-900 hover:bg-orange-100 flex items-center text-xs font-semibold px-3 py-1.5 h-auto"
                          >
                            <RefreshCw size={14} className={`mr-1.5 ${reconciling ? 'animate-spin' : ''}`} />
                            {reconciling ? 'Verifying with PayU...' : 'Verify PayU Payment'}
                          </Button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Order Items (Grouped if multi-order) */}
              {
                <Card>
                  <CardHeader>
                    <CardTitle className="text-xl font-semibold">Order Items</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-4">
                      {order.order_items.map((item, index) => (
                        <div key={index} className="flex items-center p-4 bg-gray-50 rounded-lg">
                          <div className="relative w-16 h-16 rounded-lg overflow-hidden flex-shrink-0">
                            <img
                              src={item.image ? getMediaUrl(item.image) : 'https://images.pexels.com/photos/264636/pexels-photo-264636.jpeg'}
                              alt={item.name}
                              className="w-full h-full object-cover"
                            />
                          </div>
                          <div className="ml-4 flex-1">
                            <h3 className="font-semibold text-gray-900">{item.name}</h3>
                            <p className="text-sm text-gray-600">
                              {item.quantity} x ₹{item.price}
                            </p>
                          </div>
                          <div className="text-right">
                            <p className="font-semibold text-gray-900">₹{item.quantity * item.price}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="mt-6 pt-6 border-t border-gray-200">
                      <div className="flex justify-between items-center">
                        <span className="text-lg font-semibold text-gray-900">Total</span>
                        <span className="text-lg font-bold text-purple-600">₹{order.total_price}</span>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              }
                {order.status === 'expired' && !order.is_verified && (
                  <div className="bg-yellow-100 border-l-4 border-yellow-500 text-yellow-800 p-4 rounded mb-4">
                    <strong>Refund Policy:</strong><br/>
                    <span>
                      <ul className="list-disc pl-5 mt-1">
                        <li>If you paid using <b>wallet balance</b> or <b>PayU</b> and your order expired without being picked up, your amount is refunded automatically to your wallet.</li>
                        <li>If your order was verified and picked up, no refund is processed.</li>
                      </ul>
                    </span>
                  </div>
                )}
            </div>

            {/* Sidebar */}
            {order.is_paid && (
              <div className="lg:col-span-1 space-y-6">
                {order.flow_stages && order.flow_stages.length > 0 && (
                  <OrderProgress
                    stages={order.flow_stages}
                    current={order.flow_stage || ''}
                    pickedUp={order.is_verified}
                    expired={order.status === 'expired'}
                    history={order.flow_history}
                  />
                )}
                {/* Order Status */}
                <Card>
                  <CardHeader>
                    <CardTitle className="text-xl font-semibold">Order Status</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-4">
                      <div className="p-3 bg-gray-50 rounded-lg">
                        <p className="text-sm text-gray-600 mb-1">Items Purchased</p>
                        <div className="space-y-1">
                          {order.order_items.map((it, idx) => (
                            <p key={idx} className="font-medium text-gray-900">
                              {it.name}
                              <span className="text-gray-600"> × {it.quantity}</span>
                            </p>
                          ))}
                        </div>
                      </div>

                      <div className="p-3 bg-gray-50 rounded-lg">
                        <p className="text-sm text-gray-600 mb-1">Amount Paid</p>
                        <p className="font-medium text-gray-900">₹{order.total_price}</p>
                      </div>

                      {/* QR removed */}

                      

                      <div className="p-3 bg-gray-50 rounded-lg">
                        <p className="text-sm text-gray-600 mb-1">Current Wallet Balance</p>
                        <div className="flex items-center">
                          <Wallet size={16} className="mr-2 text-gray-500" />
                          <p className="font-medium text-gray-900">₹{Number(balance || 0).toFixed(2)}</p>
                        </div>
                      </div>

                      <div className="p-3 bg-gray-50 rounded-lg">
                        <p className="text-sm text-gray-600 mb-1">Current Time</p>
                        <p className="font-medium text-gray-900">{formatISTTime(new Date())}</p>
                      </div>

                      <div className="p-3 bg-gray-50 rounded-lg">
                        <p className="text-sm text-gray-600 mb-1">Valid Until</p>
                        <p className="font-medium text-gray-900">{formatISTTime(order.expires_at || order.qr_valid_until || null)}</p>
                      </div>

                      <div className="p-3 bg-gray-50 rounded-lg">
                        <p className="text-sm text-gray-600 mb-1">Final Validity</p>
                        <p className="font-medium text-gray-900">{formatISTTime(order.final_validity || order.shop?.final_validity_time || order.expires_at || null)}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* QR removed: show after-payment instructions */}
                {order.is_paid && !order.is_verified && (
                  <Card>
                    <CardContent className="p-6">
                      <div className="flex items-center mb-2">
                        <AlertCircle className="text-purple-600 mr-2" size={20} />
                        <p className="font-semibold text-gray-900">Order Placed</p>
                      </div>
                      <p className="text-gray-700 text-sm">
                        Present your order ID at the counter for fulfillment. No QR required.
                      </p>
                    </CardContent>
                  </Card>
                )}
              </div>
            )}
          </div>
        </div>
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
  );
};

export default OrderDetailsPage;
