import { Card } from '../../components/ui/card';
import { Button } from '../../components/ui/button';
"use client"

import type React from "react"
import { useEffect, useState } from "react"
import api, { apiErrorMessage } from '../../api';
import { User, Trash2, Shield, Users, Crown, GraduationCap } from "lucide-react"
import toast from "react-hot-toast"

interface UserData {
  id: string
  name: string
  email: string
  role: string
  createdAt: string
  created_at?: string
  roll_no?: string
  rollNo?: string
}

const UsersPage: React.FC = () => {
  const [users, setUsers] = useState<UserData[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<string>("all")

  useEffect(() => {
    fetchUsers()
  }, [])

  const fetchUsers = async () => {
    try {
      const { data } = await api.get("/api/users")
      // Handle paginated response
      const usersData = data.results || data
      setUsers(usersData)
      setLoading(false)
    } catch (error) {
      toast.error(apiErrorMessage(error, "Couldn't load users."))
      setLoading(false)
    }
  }

  const handleDelete = async (id: string) => {
    if (!window.confirm("Are you sure you want to delete this user?")) return

    try {
      await api.delete(`/api/users/${id}/`)
      toast.success("User deleted successfully")
      fetchUsers()
    } catch (error) {
      toast.error(apiErrorMessage(error, "Couldn't delete this user."))
    }
  }

  const getRoleIcon = (role: string) => {
    switch (role) {
      case "admin":
        return <Crown size={14} className="text-amber-500" />
      case "shopAdmin":
        return <Shield size={14} className="text-blue-500" />
      default:
        return <GraduationCap size={14} className="text-emerald-500" />
    }
  }

  const getRoleColor = (role: string) => {
    switch (role) {
      case "admin":
        return "bg-amber-50 text-amber-700 border border-amber-200"
      case "shopAdmin":
        return "bg-blue-50 text-blue-700 border border-blue-200"
      default:
        return "bg-emerald-50 text-emerald-700 border border-emerald-200"
    }
  }

  const filteredUsers = users.filter((user) => {
    if (filter === "all") return true
    return user.role === filter
  })

  const userStats = {
    total: users.length,
    admin: users.filter((u) => u.role === "admin").length,
    shopAdmin: users.filter((u) => u.role === "shopAdmin").length,
    student: users.filter((u) => u.role === "student").length,
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6 fade-in">
      {/* Header */}
      <div>
        <h1 className="page-title">User Management</h1>
        <p className="page-subtitle">Manage all system users and their roles</p>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--blue">
              <Users size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Total Users</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{userStats.total}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--amber">
              <Crown size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Admins</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{userStats.admin}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--violet">
              <Shield size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Shop Admins</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{userStats.shopAdmin}</p>
            </div>
          </div>
        </div>

        <div className="stat-card">
          <div className="flex items-center gap-3">
            <div className="stat-card-icon stat-card-icon--emerald">
              <GraduationCap size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">Students</p>
              <p className="text-xl font-semibold tabular-nums text-foreground mt-0.5">{userStats.student}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-2">
        {[
          { key: "all", label: "All Users", count: userStats.total },
          { key: "admin", label: "Admins", count: userStats.admin },
          { key: "shopAdmin", label: "Shop Admins", count: userStats.shopAdmin },
          { key: "student", label: "Students", count: userStats.student },
        ].map(({ key, label, count }) => (
          <Button variant="ghost"
            key={key}
            onClick={() => setFilter(key)}
            className={`filter-pill ${
              filter === key ? 'filter-pill--active' : 'filter-pill--inactive'
            }`}
          >
            {label} ({count})
          </Button>
        ))}
      </div>

      {/* Mobile Card Layout */}
      <div className="block md:hidden space-y-3">
        {filteredUsers.map((user) => (
          <Card key={user.id} className="min-w-0 p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div className="flex items-center flex-1 min-w-0 gap-3">
                <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10">
                  <User size={16} className="text-primary" />
                </div>
                <div className="min-w-0 flex-1">
                  <h3 className="text-sm font-semibold text-foreground truncate">{user.name}</h3>
                  <p className="text-xs text-muted-foreground truncate">{user.email}</p>
                </div>
              </div>
              <Button variant="ghost"
                onClick={() => handleDelete(user.id)}
                className="p-2 text-destructive hover:bg-destructive/10 rounded-lg transition-colors shrink-0 h-8 w-8"
                disabled={user.role === "admin"}
                title={user.role === "admin" ? "Cannot delete admin user" : "Delete user"}
              >
                <Trash2 size={14} />
              </Button>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-border">
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${getRoleColor(user.role)}`}
              >
                {getRoleIcon(user.role)}
                <span className="capitalize">{user.role}</span>
              </span>
              <div className="text-right">
                {(user.rollNo || user.roll_no) && <p className="text-xs text-muted-foreground">Roll: {user.rollNo || user.roll_no}</p>}
                <p className="text-xs text-muted-foreground">{new Date(user.createdAt || user.created_at || "").toLocaleDateString()}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Desktop Table Layout */}
      <Card className="min-w-0 hidden md:block overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">User</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Email</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Role</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground hidden lg:table-cell">
                  Roll Number
                </th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground hidden xl:table-cell">Joined</th>
                <th className="text-left py-3 px-5 text-xs font-medium uppercase tracking-wider text-muted-foreground">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredUsers.map((user) => (
                <tr key={user.id} className="border-b border-border last:border-b-0 hover:bg-muted/30 transition-colors">
                  <td className="py-3 px-5">
                    <div className="flex items-center gap-3">
                      <div className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10">
                        <User size={14} className="text-primary" />
                      </div>
                      <span className="font-medium text-foreground text-sm truncate">
                        {user.name}
                      </span>
                    </div>
                  </td>
                  <td className="text-muted-foreground py-3 px-5 text-sm max-w-xs truncate">
                    {user.email}
                  </td>
                  <td className="py-3 px-5">
                    <span
                      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${getRoleColor(user.role)}`}
                    >
                      {getRoleIcon(user.role)}
                      <span className="capitalize">{user.role}</span>
                    </span>
                  </td>
                  <td className="text-muted-foreground py-3 px-5 hidden lg:table-cell text-sm">
                    {user.rollNo || user.roll_no || "—"}
                  </td>
                  <td className="text-muted-foreground py-3 px-5 hidden xl:table-cell text-sm">
                    {new Date(user.createdAt || user.created_at || "").toLocaleDateString()}
                  </td>
                  <td className="py-3 px-5">
                    <Button variant="ghost"
                      onClick={() => handleDelete(user.id)}
                      className="p-2 text-destructive hover:bg-destructive/10 rounded-lg transition-colors h-8 w-8"
                      disabled={user.role === "admin"}
                      title={user.role === "admin" ? "Cannot delete admin user" : "Delete user"}
                    >
                      <Trash2 size={14} />
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {filteredUsers.length === 0 && (
        <div className="empty-state">
          <User size={48} className="empty-state-icon" />
          <h3 className="empty-state-title">No Users Found</h3>
          <p className="empty-state-desc">
            {filter === "all" ? "No users in the system yet." : `No ${filter} users found.`}
          </p>
        </div>
      )}
    </div>
  )
}

export default UsersPage
