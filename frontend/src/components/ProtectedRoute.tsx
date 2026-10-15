import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredRole?: string;
  allowSubAdmin?: boolean;
}

function loginPathForRole(requiredRole?: string): string {
  if (requiredRole === 'admin') return '/backoffice/login';
  if (requiredRole === 'shopAdmin') return '/shopadmin/login';
  return '/login';
}

const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  requiredRole,
  allowSubAdmin = true,
}) => {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return null;
  }

  const loginPath = loginPathForRole(requiredRole);

  // Not logged in — send to the correct login page and remember where they were going
  if (!user) {
    return <Navigate to={loginPath} replace state={{ from: location }} />;
  }

  // Disallow sub-admins when requested for shopAdmin routes
  if (requiredRole === 'shopAdmin' && allowSubAdmin === false && (user as any).is_sub_admin) {
    return <Navigate to="/shopadmin/products" replace />;
  }

  // Check role if required
  if (requiredRole && user.role !== requiredRole) {
    switch (user.role) {
      case 'admin':
        return <Navigate to="/backoffice" replace />;
      case 'shopAdmin':
        return <Navigate to="/shopadmin" replace />;
      default:
        // Student/staff cannot access admin portals — send to the right login page
        return <Navigate to={loginPath} replace state={{ from: location, wrongRole: true }} />;
    }
  }

  return <>{children}</>;
};

export default ProtectedRoute;
