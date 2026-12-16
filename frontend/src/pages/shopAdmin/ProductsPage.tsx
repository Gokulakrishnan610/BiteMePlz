import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
"use client"

import type React from "react"
import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import api, { apiErrorMessage } from '../../api';
import { ChefHat, Package, Plus, Edit, Trash2 } from "lucide-react"
import { useAuth } from "../../context/AuthContext"
import { useAdminShop } from "../../context/AdminShopContext"
import { toast } from "sonner"
import Loader from "../../components/Loader"
import type { Product } from "../../types"

const ProductsPage: React.FC = () => {
  const { user } = useAuth()
  const { selectedShop } = useAdminShop()
  const [products, setProducts] = useState<Product[]>([])
  const [loading, setLoading] = useState(true)
  const [disabledCategories, setDisabledCategories] = useState<string[]>([])
  const [savingCategories, setSavingCategories] = useState(false)

  // Determine the effective shop ID
  const effectiveShopId = user?.role === "admin" && selectedShop ? selectedShop.id : user?.shop

  // Safe date formatter
  const formatDate = (dateString: string | undefined | null): string => {
    if (!dateString) return "N/A"
    const date = new Date(dateString)
    if (isNaN(date.getTime())) return "N/A"
    return date.toLocaleDateString()
  }

  useEffect(() => {
    const fetchProducts = async () => {
      try {
        if (!effectiveShopId) {
          setLoading(false)
          return
        }

        // Fetch all products with pagination handling
        let allProducts: Product[] = []
        let nextUrl: string | null = `/api/products/?shop=${effectiveShopId}`

        while (nextUrl) {
          const { data } = await api.get(nextUrl)
          const pageProducts = data.results || []
          allProducts = [...allProducts, ...pageProducts]

          // Check if there's a next page and handle URL properly
          if (data.next) {
            // Extract just the path and query parameters from the next URL
            const nextUrlObj: URL = new URL(data.next)
            nextUrl = nextUrlObj.pathname + nextUrlObj.search
          } else {
            nextUrl = null
          }
        }

        // Handle paginated response and add backward compatibility for stock_mode
        setProducts(
          allProducts.map((product: Product) => ({
            ...product,
            stock_mode: product.stock_mode || "stock", // Default to 'stock' for backward compatibility
          })),
        )
        setLoading(false)
      } catch (error: any) {
        toast.error(apiErrorMessage(error, "Couldn't load products."))
        setLoading(false)
      }
    }

    fetchProducts()
  }, [effectiveShopId])

  useEffect(() => {
    const fetchDisabled = async () => {
      try {
        if (!effectiveShopId) return
        const { data } = await api.get(`/api/shops/${effectiveShopId}/`)
        setDisabledCategories(data.disabled_categories || [])
      } catch {}
    }
    fetchDisabled()
  }, [effectiveShopId])

  const toggleCategory = (cat: string) => {
    setDisabledCategories((prev) => (prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]))
  }

  const saveCategories = async () => {
    try {
      if (!effectiveShopId) return
      setSavingCategories(true)
      await api.put(`/api/shops/${effectiveShopId}/`, {
        disabled_categories: disabledCategories,
        shop_admin_id: (user as any)?._id || (user as any)?.id,
      })
      toast.success("Category visibility updated")
    } catch {
      toast.error("Failed to update categories")
    } finally {
      setSavingCategories(false)
    }
  }

  const toggleAvailability = async (p: Product, next: boolean) => {
    try {
      const productId = p.id || p._id
      const response = await api.put(`/api/products/${productId}/`, {
        is_available: next,
        shop_id: effectiveShopId,
      })

      setProducts((prev) =>
        prev.map((x) => {
          const xId = x.id || x._id
          const pId = p.id || p._id
          if (xId === pId) {
            return { ...x, is_available: next }
          }
          return x
        }),
      )
      toast.success(`Product ${next ? "enabled" : "disabled"}`)
    } catch (e: any) {
      toast.error(e?.response?.data?.error || e?.response?.data?.message || "Failed to update product")
    }
  }

  const handleDelete = async (id: string) => {
    if (!window.confirm("Are you sure you want to delete this product?")) return

    try {
      await api.delete(`/api/products/${id}/`)
      toast.success("Product deleted successfully")
      setProducts((prev) => prev.filter((p) => (p.id || p._id) !== id))
    } catch (error: any) {
      toast.error("Failed to delete product")
    }
  }

  if (loading) {
    return <Loader />
  }

  return (
    <div className="space-y-6 fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-4">
        <div>
          <h1 className="page-title">Products</h1>
          <p className="page-subtitle">Manage your shop inventory</p>
        </div>
        <Link
          to={
            user?.role === "admin" && selectedShop
              ? "/backoffice/shop-admin/products/create"
              : "/shopadmin/products/create"
          }
          className="btn-primary inline-flex items-center justify-center gap-2 shrink-0"
        >
          <Plus size={16} />
          <span>Add Product</span>
        </Link>
      </div>

      {/* Category Controls */}
      <Card className="min-w-0 p-5">
        <h2 className="text-sm font-semibold text-foreground mb-1.5">Category Controls</h2>
        <p className="text-xs text-muted-foreground mb-4">
          Enable/disable entire categories. Disabled categories will be hidden from customers.
        </p>
        <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-2">
          {["breakfast", "lunch", "food", "beverages", "snacks", "stationery", "electronics", "others"].map((cat) => (
            <Button variant="ghost"
              key={cat}
              onClick={() => toggleCategory(cat)}
              className={`px-3 py-2 rounded-lg border text-xs font-medium transition-colors capitalize ${
                disabledCategories.includes(cat)
                  ? "bg-red-50 text-red-700 border-red-200 hover:bg-red-100"
                  : "bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100"
              }`}
            >
              {cat}
            </Button>
          ))}
        </div>
        <div className="mt-4">
          <Button variant="default"
            onClick={saveCategories}
            disabled={savingCategories}
            size="sm"
            className="w-full sm:w-auto"
          >
            {savingCategories ? "Saving..." : "Save Changes"}
          </Button>
        </div>
      </Card>

      {/* Products */}
      <Card className="min-w-0 overflow-hidden">
        {/* Desktop Table View */}
        <div className="hidden lg:block overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Product</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Price</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Stock</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Status</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Created</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Actions</th>
              </tr>
            </thead>
            <tbody>
              {products.map((product) => (
                <tr key={product.id || product._id} className="border-b border-border last:border-b-0 hover:bg-muted/30 transition-colors">
                  <td className="py-3 px-5">
                    <div className="flex items-center gap-3">
                      <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-blue-50">
                        <Package size={14} className="text-blue-600" />
                      </div>
                      <span className="font-medium text-foreground text-sm">{product.name}</span>{(product as any).made_to_order && <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 align-middle"><ChefHat size={11} />Made to order</span>}
                    </div>
                  </td>
                  <td className="py-3 px-5 font-semibold text-foreground text-sm tabular-nums">₹{product.price}</td>
                  <td className="py-3 px-5">
                    <span
                      className={`text-sm font-medium ${
                        product.stock_mode === "live_stock"
                          ? "text-blue-600"
                          : product.stock === 0
                            ? "text-red-600"
                            : "text-emerald-600"
                      }`}
                    >
                      {product.stock_mode === "live_stock" ? "Livestock" : product.stock}
                    </span>
                  </td>
                  <td className="py-3 px-5">
                    <span
                      className={`badge text-[10px] ${
                        product.is_available ? "badge-success" : "badge-error"
                      }`}
                    >
                      {product.is_available ? "Available" : "Unavailable"}
                    </span>
                  </td>
                  <td className="py-3 px-5 text-muted-foreground text-sm">{formatDate(product.createdAt)}</td>
                  <td className="py-3 px-5">
                    <div className="flex items-center gap-1">
                      <Button variant="ghost"
                        onClick={() => toggleAvailability(product, !product.is_available)}
                        className={`h-7 px-2.5 rounded-md text-xs font-medium transition-colors ${
                          product.is_available
                            ? "text-red-600 bg-red-50 hover:bg-red-100"
                            : "text-emerald-600 bg-emerald-50 hover:bg-emerald-100"
                        }`}
                      >
                        {product.is_available ? "Disable" : "Enable"}
                      </Button>
                      <Link
                        to={
                          user?.role === "admin" && selectedShop
                            ? `/backoffice/shop-admin/products/edit/${product.id || product._id}`
                            : `/shopadmin/products/edit/${product.id || product._id}`
                        }
                        className="p-1.5 text-foreground hover:bg-muted rounded-md transition-colors"
                      >
                        <Edit size={14} />
                      </Link>
                      <Button variant="ghost"
                        onClick={() => handleDelete(product.id || product._id)}
                        className="p-1.5 text-red-600 hover:bg-red-50 rounded-md transition-colors h-7 w-7"
                      >
                        <Trash2 size={14} />
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Mobile Card View */}
        <div className="lg:hidden divide-y divide-border">
          {products.map((product) => (
            <div key={product.id || product._id} className="p-4 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3 flex-1 min-w-0">
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-blue-50">
                    <Package size={16} className="text-blue-600" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h3 className="text-sm font-semibold text-foreground truncate">{product.name}{(product as any).made_to_order && <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 align-middle"><ChefHat size={11} />Made to order</span>}</h3>
                    <p className="text-base font-bold text-foreground mt-0.5 tabular-nums">₹{product.price}</p>
                  </div>
                </div>
                <span
                  className={`badge text-[10px] shrink-0 ${
                    product.is_available ? "badge-success" : "badge-error"
                  }`}
                >
                  {product.is_available ? "Available" : "Unavailable"}
                </span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <div>
                  <span className="text-muted-foreground">Stock: </span>
                  <span
                    className={`font-medium ${
                      product.stock_mode === "live_stock"
                        ? "text-blue-600"
                        : product.stock === 0
                          ? "text-red-600"
                          : "text-emerald-600"
                    }`}
                  >
                    {product.stock_mode === "live_stock" ? "Livestock" : product.stock}
                  </span>
                </div>
                <span className="text-muted-foreground">{formatDate(product.createdAt)}</span>
              </div>

              <div className="flex gap-2 pt-2 border-t border-border">
                <Button variant="ghost"
                  onClick={() => toggleAvailability(product, !product.is_available)}
                  className={`flex-1 h-8 rounded-md text-xs font-medium transition-colors ${
                    product.is_available
                      ? "text-red-600 bg-red-50 hover:bg-red-100"
                      : "text-emerald-600 bg-emerald-50 hover:bg-emerald-100"
                  }`}
                >
                  {product.is_available ? "Disable" : "Enable"}
                </Button>
                <Link
                  to={
                    user?.role === "admin" && selectedShop
                      ? `/backoffice/shop-admin/products/edit/${product.id || product._id}`
                      : `/shopadmin/products/edit/${product.id || product._id}`
                  }
                  className="flex items-center gap-1.5 px-3 h-8 text-xs font-medium text-foreground bg-muted hover:bg-muted/80 rounded-md transition-colors"
                >
                  <Edit size={13} />
                  Edit
                </Link>
                <Button variant="ghost"
                  onClick={() => handleDelete(product.id || product._id)}
                  className="flex items-center gap-1.5 px-3 h-8 text-xs font-medium text-red-600 bg-red-50 hover:bg-red-100 rounded-md transition-colors"
                >
                  <Trash2 size={13} />
                  Delete
                </Button>
              </div>
            </div>
          ))}
        </div>

        {products.length === 0 && (
          <div className="empty-state">
            <Package size={48} className="empty-state-icon" />
            <h3 className="empty-state-title">No Products Yet</h3>
            <p className="empty-state-desc mb-6">
              Start building your inventory by adding your first product.
            </p>
            <Link
              to={
                user?.role === "admin" && selectedShop
                  ? "/backoffice/shop-admin/products/create"
                  : "/shopadmin/products/create"
              }
              className="btn-primary inline-flex items-center gap-2"
            >
              <Plus size={16} />
              Add Your First Product
            </Link>
          </div>
        )}
      </Card>
    </div>
  )
}

export default ProductsPage;