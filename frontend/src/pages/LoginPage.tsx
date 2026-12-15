import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Card } from '../components/ui/card';
import React, { useState, useEffect } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { LogIn, Eye, EyeOff, Mail, Lock, AlertCircle, Store } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useSiteConfig } from '../context/SiteConfigContext';
import api from '../api';
import { toast } from 'sonner';
import LoadingScreen from '../components/LoadingScreen';

const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [showPostLoginAnimation, setShowPostLoginAnimation] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const { login, logout, user } = useAuth();
  const { config, loading: configLoading } = useSiteConfig();

  const getExpectedRole = () => {
    if (location.pathname.startsWith('/backoffice/login')) return 'admin';
    if (location.pathname.startsWith('/shopadmin/login')) return 'shopAdmin';
    return 'customer'; // Both student and staff use this login
  };

  const getPostLoginPath = (role: string) => {
    const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname;
    if (role === 'admin') {
      if (from && from.startsWith('/backoffice') && !from.includes('/login')) {
        return from;
      }
      return '/backoffice';
    }
    if (role === 'shopAdmin') {
      if (from && from.startsWith('/shopadmin') && !from.includes('/login')) {
        return from;
      }
      return '/shopadmin';
    }
    return '/';
  };

  useEffect(() => {
    // Let the post-login REC animation finish before redirecting
    if (showPostLoginAnimation) return;

    const expectedRole = getExpectedRole();
    if (!user) return;

    if (expectedRole === 'admin' && user.role === 'admin') {
      navigate(getPostLoginPath('admin'), { replace: true });
      return;
    }

    if (expectedRole === 'shopAdmin' && user.role === 'shopAdmin') {
      navigate(getPostLoginPath('shopAdmin'), { replace: true });
      return;
    }

    if (expectedRole !== 'customer' && user.role !== expectedRole) {
      logout();
      if ((location.state as { wrongRole?: boolean } | null)?.wrongRole) {
        toast.error('Please sign in with an authorized admin account.');
      }
    }
  }, [user, location.pathname, location.state, showPostLoginAnimation]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    // Check if login is enabled
    if (config && !config.login_enabled) {
      toast.error('Login is currently disabled. Please try again later.');
      return;
    }

    setLoading(true);

    try {
      await login(email, password);
      // Enforce role restriction based on path
      const expectedRole = getExpectedRole();
      const user = JSON.parse(localStorage.getItem('user') || '{}');
      
      // For customer login (student/staff), allow both roles
      if (expectedRole === 'customer') {
        if (user.role !== 'student' && user.role !== 'staff') {
          setLoading(false);
          toast.error('You are not authorized to login here.');
          return;
        }
      } else {
        // For admin/shopAdmin, enforce exact role match
        if (!user.role || user.role !== expectedRole) {
          setLoading(false);
          toast.error('You are not authorized to login here.');
          return;
        }
      }
      
      setShowPostLoginAnimation(true);
      setLoading(false);
    } catch (err: any) {
      const message = err?.message || 'Invalid email or password';
      // If account not verified, try resending OTP by email to help the user
      if (message.toLowerCase().includes('verify')) {
        try {
          await api.post('/api/users/resend-otp-by-email/', { email });
          toast.success('Verification OTP sent to your email. Please check your inbox.');
        } catch (e: any) {
          // Fall back to showing the original message
        }
      }
      toast.error(message);
      setLoading(false);
    }
  };

  const handleAnimationComplete = () => {
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    navigate(getPostLoginPath(user.role));
  };

  const togglePasswordVisibility = () => {
    setShowPassword(!showPassword);
  };

  if (showPostLoginAnimation) {
    return <LoadingScreen onComplete={handleAnimationComplete} />;
  }

  if (configLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-zinc-600"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background flex items-center justify-center px-4">
      <div className="w-full max-w-md">
        {/* Login Form */}
        <Card className="bg-white rounded-lg shadow-sm p-8 border border-zinc-100">
          <div className="text-center mb-8">
            <Link to="/" className="inline-flex items-center space-x-1.5 mb-4 group">
              <span className="text-3xl font-semibold tracking-tight text-gray-900 group-hover:text-zinc-600 transition-colors">
                KIOSK
              </span>
              <span className="w-2 h-2 rounded-full bg-zinc-600"></span>
            </Link>
            <h1 className="text-2xl font-bold tracking-tight text-gray-900">Welcome back</h1>
            <p className="text-sm text-gray-500 mt-1">Sign in to your account</p>
          </div>

          {config && !config.login_enabled && (
            <div className="mb-6 p-4 bg-yellow-50 border border-yellow-200 rounded-lg flex items-start gap-3">
              <AlertCircle className="text-yellow-600 flex-shrink-0 mt-0.5" size={20} />
              <div>
                <p className="text-sm font-medium text-yellow-800">Login Temporarily Disabled</p>
                <p className="text-xs text-yellow-700 mt-1">
                  Login functionality is currently disabled. Please try again later or contact support.
                </p>
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-6">
            <div className="space-y-2">
              <label htmlFor="email" className="block text-sm font-medium text-gray-700">
                <Mail size={16} className="inline mr-2" />
                Email Address
              </label>
              <Input
                type="email"
                id="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-zinc-500 focus:border-zinc-500 transition-colors bg-white text-black placeholder-gray-400"
                placeholder="Enter your email"
                style={{ color: 'black' }}
                required
              />
            </div>

            <div className="space-y-2">
              <label htmlFor="password" className="block text-sm font-medium text-gray-700">
                <Lock size={16} className="inline mr-2" />
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  id="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-4 py-3 pr-12 border border-gray-300 rounded-lg focus:ring-2 focus:ring-zinc-500 focus:border-zinc-500 transition-colors"
                  placeholder="Enter your password"
                  required
                />
                <Button variant="ghost"
                  type="button"
                  onClick={togglePasswordVisibility}
                  className="absolute inset-y-0 right-0 flex items-center pr-3 text-gray-400 hover:text-zinc-600 transition-colors"
                >
                  {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
                </Button>
              </div>
            </div>

            <Button variant="default"
              type="submit"
              disabled={loading || Boolean(config && !config.login_enabled)}
              className="w-full bg-primary text-primary-foreground font-semibold py-3 px-4 rounded-lg transition-all duration-200 transform  disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? (
                <span className="flex items-center justify-center">
                  <span className="animate-spin rounded-full h-5 w-5 border-t-2 border-b-2 border-white mr-2"></span>
                  Signing in...
                </span>
              ) : (
                <>
                  <LogIn size={20} className="inline mr-2" />
                  Sign In
                </>
              )}
            </Button>

            <div className="text-center space-y-4">
              <Link 
                to="/forgot-password" 
                className="text-zinc-600 hover:text-zinc-700 transition-colors block"
              >
                Forgot your password?
              </Link>
              {getExpectedRole() === 'customer' && (
                <div className="border-t border-gray-200 pt-4">
                  <p className="text-gray-600">
                    Don't have an account?{' '}
                    <Link 
                      to="/register" 
                      className="text-zinc-600 hover:text-zinc-700 font-medium transition-colors"
                    >
                      Register here
                    </Link>
                  </p>
                </div>
              )}
            </div>
          </form>
        </Card>

        {/* Footer */}
        <div className="text-center mt-8">
          <p className="text-gray-500 text-sm">
            © {new Date().getFullYear()} Campus Kiosk. All rights reserved.
          </p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;