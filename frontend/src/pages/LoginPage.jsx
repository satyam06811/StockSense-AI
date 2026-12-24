import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { AlertCircle, Boxes, Eye, EyeOff, Lock, Mail } from 'lucide-react';
import AuthBrandPanel from '../components/auth/AuthBrandPanel';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const { addToast } = useToast();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const redirectTo = location.state?.from?.pathname || '/';

  const validate = () => {
    const errors = {};
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      errors.email = 'Email address is required.';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = 'Enter a valid email address.';
    }
    if (!password) {
      errors.password = 'Password is required.';
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setServerError('');
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const response = await login({
        email: email.trim(),
        password,
        rememberMe,
      });
      addToast({
        title: 'Welcome back',
        description: `Signed in as ${response.user.full_name}`,
        variant: 'success',
      });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        'Unable to sign in. Please verify your credentials and API connection.';
      setServerError(detail);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-[#F8FAFC] lg:grid-cols-12">
      <AuthBrandPanel />

      <div className="flex flex-col justify-center px-4 py-10 sm:px-8 lg:col-span-6 xl:col-span-7">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25 }}
          className="mx-auto w-full max-w-md"
        >
          {/* Mobile Brand Header */}
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#6366F1] text-white">
              <Boxes className="h-5 w-5" />
            </div>
            <div>
              <span className="block text-sm font-bold text-[#111827]">
                StockSense AI
              </span>
              <span className="block text-xs text-[#64748B]">
                Smarter Retail Decisions Start Here.
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-7 shadow-card sm:p-8">
            <div className="mb-6">
              <h2 className="text-2xl font-bold tracking-tight text-[#111827]">
                Welcome Back
              </h2>
              <p className="mt-1 text-sm text-[#64748B]">
                Sign in to access your retail intelligence workspace.
              </p>
            </div>

            {serverError && (
              <div
                role="alert"
                className="mb-5 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs text-rose-800"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{serverError}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              <Input
                id="login-email"
                name="email"
                type="email"
                label="Work Email"
                placeholder="you@company.com"
                autoComplete="email"
                icon={Mail}
                required
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (fieldErrors.email) {
                    setFieldErrors((prev) => ({ ...prev, email: '' }));
                  }
                }}
                error={fieldErrors.email}
              />

              <Input
                id="login-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                label="Password"
                placeholder="Enter your password"
                autoComplete="current-password"
                icon={Lock}
                required
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (fieldErrors.password) {
                    setFieldErrors((prev) => ({ ...prev, password: '' }));
                  }
                }}
                error={fieldErrors.password}
                rightElement={
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="rounded p-1 text-[#64748B] hover:bg-slate-100 hover:text-[#111827]"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                }
              />

              <div className="flex items-center justify-between pt-1">
                <label className="flex cursor-pointer items-center gap-2 text-xs text-[#64748B]">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="h-4 w-4 rounded border-[#E2E8F0] text-[#6366F1] focus:ring-[#6366F1]"
                  />
                  <span>Remember me for 7 days</span>
                </label>
              </div>

              <Button
                type="submit"
                variant="primary"
                size="lg"
                loading={isSubmitting}
                className="mt-2 w-full"
              >
                {isSubmitting ? 'Signing In...' : 'Sign In'}
              </Button>
            </form>

            <div className="mt-6 border-t border-slate-100 pt-5 text-center text-xs text-[#64748B]">
              Don&apos;t have a StockSense AI account?{' '}
              <Link
                to="/register"
                className="font-semibold text-[#6366F1] hover:text-indigo-700"
              >
                Create an account
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
