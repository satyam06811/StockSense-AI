import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  ArrowLeft,
  Boxes,
  Building2,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  Lock,
  Mail,
  RefreshCw,
  ShieldCheck,
  User,
} from 'lucide-react';
import AuthBrandPanel from '../components/auth/AuthBrandPanel';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  sendRegistrationOtp,
  verifyRegistrationOtp,
} from '../services/authService';

const OTP_LENGTH = 6;

function extractErrorMessage(err, fallback) {
  const detail = err?.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg).join(' ');
  }
  return detail || fallback;
}

function formatSeconds(totalSeconds) {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuth();
  const { addToast } = useToast();

  // Steps: 'form' | 'otp' | 'success'
  const [step, setStep] = useState('form');
  const [form, setForm] = useState({
    fullName: '',
    email: '',
    businessName: '',
    password: '',
    confirmPassword: '',
    acceptTerms: false,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [infoMessage, setInfoMessage] = useState('');
  const [isSendingOtp, setIsSendingOtp] = useState(false);
  const [isVerifyingOtp, setIsVerifyingOtp] = useState(false);

  const [otpDigits, setOtpDigits] = useState(Array(OTP_LENGTH).fill(''));
  const [resendCooldown, setResendCooldown] = useState(0);
  const [expirySeconds, setExpirySeconds] = useState(0);
  const otpInputRefs = useRef([]);

  useEffect(() => {
    if (resendCooldown <= 0) return undefined;
    const timer = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  useEffect(() => {
    if (step !== 'otp' || expirySeconds <= 0) return undefined;
    const timer = setInterval(() => {
      setExpirySeconds((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [step, expirySeconds]);

  useEffect(() => {
    if (step === 'otp') {
      otpInputRefs.current[0]?.focus();
    }
  }, [step]);

  const updateField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    if (fieldErrors[field]) {
      setFieldErrors((prev) => ({ ...prev, [field]: '' }));
    }
  };

  const validate = () => {
    const errors = {};
    if (form.fullName.trim().length < 2) {
      errors.fullName = 'Full name must be at least 2 characters.';
    }
    const trimmedEmail = form.email.trim();
    if (!trimmedEmail) {
      errors.email = 'Gmail address is required.';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = 'Enter a valid email address.';
    }
    if (form.businessName.trim().length < 2) {
      errors.businessName = 'Business name must be at least 2 characters.';
    }
    if (form.password.length < 8) {
      errors.password = 'Password must be at least 8 characters.';
    } else if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) {
      errors.password = 'Include at least one letter and one number.';
    }
    if (form.confirmPassword !== form.password) {
      errors.confirmPassword = 'Passwords do not match.';
    }
    if (!form.acceptTerms) {
      errors.acceptTerms = 'Please accept the Terms and Conditions.';
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const requestOtp = async () => {
    setServerError('');
    setInfoMessage('');
    setIsSendingOtp(true);
    try {
      const data = await sendRegistrationOtp({
        full_name: form.fullName.trim(),
        email: form.email.trim(),
        business_name: form.businessName.trim(),
        business_type: 'Retail',
        password: form.password,
        accept_terms: form.acceptTerms,
      });
      setOtpDigits(Array(OTP_LENGTH).fill(''));
      setResendCooldown(data.resend_cooldown_seconds || 60);
      setExpirySeconds(data.expires_in_seconds || 300);
      setInfoMessage(
        data.message || 'Verification code sent to your email.'
      );
      setStep('otp');
      addToast({
        title: 'Verification code sent',
        description: `Check ${data.email} for your 6-digit OTP.`,
        variant: 'info',
      });
    } catch (err) {
      setServerError(
        extractErrorMessage(
          err,
          'Unable to send verification OTP. Please check your inputs and try again.'
        )
      );
    } finally {
      setIsSendingOtp(false);
    }
  };

  const handleFormSubmit = async (event) => {
    event.preventDefault();
    setServerError('');
    if (!validate()) return;
    await requestOtp();
  };

  const handleOtpChange = (index, rawValue) => {
    const cleaned = rawValue.replace(/\D/g, '');
    if (!cleaned) {
      const next = [...otpDigits];
      next[index] = '';
      setOtpDigits(next);
      return;
    }

    if (cleaned.length > 1) {
      const pasted = cleaned.slice(0, OTP_LENGTH).split('');
      const next = Array(OTP_LENGTH).fill('');
      pasted.forEach((char, idx) => {
        next[idx] = char;
      });
      setOtpDigits(next);
      const focusIdx = Math.min(pasted.length, OTP_LENGTH - 1);
      otpInputRefs.current[focusIdx]?.focus();
      return;
    }

    const next = [...otpDigits];
    next[index] = cleaned;
    setOtpDigits(next);
    if (index < OTP_LENGTH - 1) {
      otpInputRefs.current[index + 1]?.focus();
    }
  };

  const handleOtpKeyDown = (index, event) => {
    if (event.key === 'Backspace') {
      if (otpDigits[index]) {
        const next = [...otpDigits];
        next[index] = '';
        setOtpDigits(next);
      } else if (index > 0) {
        otpInputRefs.current[index - 1]?.focus();
      }
    } else if (event.key === 'ArrowLeft' && index > 0) {
      otpInputRefs.current[index - 1]?.focus();
    } else if (event.key === 'ArrowRight' && index < OTP_LENGTH - 1) {
      otpInputRefs.current[index + 1]?.focus();
    }
  };

  const handleOtpPaste = (event) => {
    const pastedText = event.clipboardData?.getData('text') || '';
    const digits = pastedText.replace(/\D/g, '').slice(0, OTP_LENGTH);
    if (!digits) return;
    event.preventDefault();
    const next = Array(OTP_LENGTH).fill('');
    digits.split('').forEach((char, idx) => {
      next[idx] = char;
    });
    setOtpDigits(next);
    const focusIdx = Math.min(digits.length, OTP_LENGTH - 1);
    otpInputRefs.current[focusIdx]?.focus();
  };

  const handleVerifyOtpSubmit = async (event) => {
    event.preventDefault();
    setServerError('');

    const otpCode = otpDigits.join('');
    if (otpCode.length !== OTP_LENGTH) {
      setServerError('Please enter all 6 digits of your verification code.');
      return;
    }

    if (expirySeconds === 0) {
      setServerError('OTP expired. Request a new code.');
      return;
    }

    setIsVerifyingOtp(true);
    try {
      const verifyData = await verifyRegistrationOtp({
        email: form.email.trim(),
        otp: otpCode,
      });

      const regData = await register({
        email: verifyData.email,
        verificationToken: verifyData.verification_token,
      });

      setStep('success');
      addToast({
        title: 'Account created',
        description: `Email verified. Welcome to ${
          regData.user.businesses?.[0]?.business_name || 'StockSense AI'
        }.`,
        variant: 'success',
      });
      setTimeout(() => {
        navigate('/', { replace: true });
      }, 1200);
    } catch (err) {
      setServerError(
        extractErrorMessage(err, 'Invalid OTP. Please try again.')
      );
    } finally {
      setIsVerifyingOtp(false);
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
          className="mx-auto w-full max-w-lg"
        >
          <div className="mb-6 flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#6366F1] text-white">
              <Boxes className="h-5 w-5" />
            </div>
            <div>
              <span className="block text-sm font-bold text-[#111827]">
                StockSense AI
              </span>
              <span className="block text-xs text-[#64748B]">
                Create your retail workspace
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-7 shadow-card sm:p-8">
            {step === 'form' && (
              <>
                <div className="mb-6">
                  <h2 className="text-2xl font-bold tracking-tight text-[#111827]">
                    Create Your Account
                  </h2>
                  <p className="mt-1 text-sm text-[#64748B]">
                    Verify your Gmail address to set up your retail workspace.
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

                <form
                  onSubmit={handleFormSubmit}
                  noValidate
                  className="space-y-4"
                >
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Input
                      id="reg-full-name"
                      name="fullName"
                      label="Full Name"
                      placeholder="Alex Morgan"
                      autoComplete="name"
                      icon={User}
                      required
                      value={form.fullName}
                      onChange={(e) => updateField('fullName', e.target.value)}
                      error={fieldErrors.fullName}
                    />

                    <Input
                      id="reg-business-name"
                      name="businessName"
                      label="Business Name"
                      placeholder="Northstar Retail Co."
                      icon={Building2}
                      required
                      value={form.businessName}
                      onChange={(e) =>
                        updateField('businessName', e.target.value)
                      }
                      error={fieldErrors.businessName}
                    />
                  </div>

                  <Input
                    id="reg-email"
                    name="email"
                    type="email"
                    label="Gmail Address"
                    placeholder="alex.morgan@gmail.com"
                    autoComplete="email"
                    icon={Mail}
                    required
                    value={form.email}
                    onChange={(e) => updateField('email', e.target.value)}
                    error={fieldErrors.email}
                  />

                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Input
                      id="reg-password"
                      name="password"
                      type={showPassword ? 'text' : 'password'}
                      label="Password"
                      placeholder="Min. 8 chars"
                      autoComplete="new-password"
                      icon={Lock}
                      hint="At least 8 characters, 1 letter, 1 number"
                      required
                      value={form.password}
                      onChange={(e) => updateField('password', e.target.value)}
                      error={fieldErrors.password}
                      rightElement={
                        <button
                          type="button"
                          onClick={() => setShowPassword((prev) => !prev)}
                          className="rounded p-1 text-[#64748B] hover:bg-slate-100 hover:text-[#111827]"
                          aria-label={
                            showPassword ? 'Hide password' : 'Show password'
                          }
                        >
                          {showPassword ? (
                            <EyeOff className="h-4 w-4" />
                          ) : (
                            <Eye className="h-4 w-4" />
                          )}
                        </button>
                      }
                    />

                    <Input
                      id="reg-confirm-password"
                      name="confirmPassword"
                      type={showConfirmPassword ? 'text' : 'password'}
                      label="Confirm Password"
                      placeholder="Repeat password"
                      autoComplete="new-password"
                      icon={Lock}
                      required
                      value={form.confirmPassword}
                      onChange={(e) =>
                        updateField('confirmPassword', e.target.value)
                      }
                      error={fieldErrors.confirmPassword}
                      rightElement={
                        <button
                          type="button"
                          onClick={() =>
                            setShowConfirmPassword((prev) => !prev)
                          }
                          className="rounded p-1 text-[#64748B] hover:bg-slate-100 hover:text-[#111827]"
                          aria-label={
                            showConfirmPassword
                              ? 'Hide confirm password'
                              : 'Show confirm password'
                          }
                        >
                          {showConfirmPassword ? (
                            <EyeOff className="h-4 w-4" />
                          ) : (
                            <Eye className="h-4 w-4" />
                          )}
                        </button>
                      }
                    />
                  </div>

                  <div className="pt-1">
                    <label className="flex cursor-pointer items-start gap-2.5 text-xs text-[#64748B]">
                      <input
                        type="checkbox"
                        checked={form.acceptTerms}
                        onChange={(e) =>
                          updateField('acceptTerms', e.target.checked)
                        }
                        className="mt-0.5 h-4 w-4 rounded border-[#E2E8F0] text-[#6366F1] focus:ring-[#6366F1]"
                      />
                      <span>
                        I accept the{' '}
                        <span className="font-medium text-[#111827]">
                          Terms and Conditions
                        </span>{' '}
                        and workspace data isolation policy.
                      </span>
                    </label>
                    {fieldErrors.acceptTerms && (
                      <p className="mt-1 text-xs font-medium text-rose-600">
                        {fieldErrors.acceptTerms}
                      </p>
                    )}
                  </div>

                  <Button
                    type="submit"
                    variant="primary"
                    size="lg"
                    loading={isSendingOtp}
                    className="mt-2 w-full"
                  >
                    {isSendingOtp
                      ? 'Sending Verification OTP...'
                      : 'Send Verification OTP'}
                  </Button>
                </form>
              </>
            )}

            {step === 'otp' && (
              <div>
                <button
                  type="button"
                  onClick={() => {
                    setStep('form');
                    setServerError('');
                    setInfoMessage('');
                  }}
                  className="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-[#64748B] hover:text-[#111827]"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  <span>Change email address</span>
                </button>

                <div className="mb-6">
                  <div className="mb-3 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-[#6366F1]">
                    <ShieldCheck className="h-5 w-5" />
                  </div>
                  <h2 className="text-2xl font-bold tracking-tight text-[#111827]">
                    Verify Your Email
                  </h2>
                  <p className="mt-1 text-sm text-[#64748B]">
                    Enter the 6-digit verification code sent to{' '}
                    <span className="font-semibold text-[#111827]">
                      {form.email.trim()}
                    </span>
                    .
                  </p>
                </div>

                {infoMessage && (
                  <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-indigo-200 bg-indigo-50/70 px-3.5 py-2.5 text-xs text-indigo-900">
                    <Mail className="mt-0.5 h-4 w-4 shrink-0 text-[#6366F1]" />
                    <div>
                      <p className="font-medium">{infoMessage}</p>
                      <p className="mt-0.5 text-indigo-700">
                        OTP expires in 5 minutes.
                      </p>
                    </div>
                  </div>
                )}

                {serverError && (
                  <div
                    role="alert"
                    className="mb-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs text-rose-800"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                    <span>{serverError}</span>
                  </div>
                )}

                <form onSubmit={handleVerifyOtpSubmit} className="space-y-5">
                  <div>
                    <label className="mb-2 block text-xs font-medium text-[#111827]">
                      6-Digit Verification Code
                    </label>
                    <div
                      className="grid grid-cols-6 gap-2 sm:gap-3"
                      onPaste={handleOtpPaste}
                    >
                      {otpDigits.map((digit, idx) => (
                        <input
                          key={idx}
                          ref={(el) => {
                            otpInputRefs.current[idx] = el;
                          }}
                          type="text"
                          inputMode="numeric"
                          autoComplete={idx === 0 ? 'one-time-code' : 'off'}
                          maxLength={1}
                          value={digit}
                          onChange={(e) => handleOtpChange(idx, e.target.value)}
                          onKeyDown={(e) => handleOtpKeyDown(idx, e)}
                          aria-label={`OTP digit ${idx + 1}`}
                          className="h-12 w-full rounded-xl border border-[#E2E8F0] bg-white text-center text-lg font-bold text-[#111827] shadow-sm transition-colors focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20 sm:h-14 sm:text-xl"
                        />
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#64748B]">
                    <span className="inline-flex items-center gap-1.5">
                      <Clock className="h-3.5 w-3.5" />
                      {expirySeconds > 0 ? (
                        <span>
                          Expires in{' '}
                          <strong className="text-[#111827]">
                            {formatSeconds(expirySeconds)}
                          </strong>
                        </span>
                      ) : (
                        <span className="font-medium text-rose-600">
                          OTP expired. Request a new code.
                        </span>
                      )}
                    </span>

                    <button
                      type="button"
                      disabled={resendCooldown > 0 || isSendingOtp}
                      onClick={requestOtp}
                      className="inline-flex items-center gap-1.5 font-semibold text-[#6366F1] hover:text-indigo-700 disabled:cursor-not-allowed disabled:text-slate-400"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${
                          isSendingOtp ? 'animate-spin' : ''
                        }`}
                      />
                      {resendCooldown > 0
                        ? `Resend OTP in ${resendCooldown}s`
                        : isSendingOtp
                          ? 'Resending...'
                          : 'Resend OTP'}
                    </button>
                  </div>

                  <Button
                    type="submit"
                    variant="primary"
                    size="lg"
                    loading={isVerifyingOtp}
                    className="w-full"
                  >
                    {isVerifyingOtp
                      ? 'Verifying & Creating Account...'
                      : 'Verify OTP & Create Account'}
                  </Button>
                </form>
              </div>
            )}

            {step === 'success' && (
              <div className="py-6 text-center">
                <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
                  <CheckCircle2 className="h-7 w-7" />
                </div>
                <h2 className="text-xl font-bold text-[#111827]">
                  Account Verified &amp; Created
                </h2>
                <p className="mt-2 text-sm text-[#64748B]">
                  Your email has been verified and your StockSense AI workspace
                  is ready. Redirecting to your dashboard...
                </p>
                <Button
                  type="button"
                  variant="primary"
                  size="md"
                  className="mt-6"
                  onClick={() => navigate('/', { replace: true })}
                >
                  Go to Dashboard
                </Button>
              </div>
            )}

            <div className="mt-6 border-t border-slate-100 pt-5 text-center text-xs text-[#64748B]">
              Already have an account?{' '}
              <Link
                to="/login"
                className="font-semibold text-[#6366F1] hover:text-indigo-700"
              >
                Sign in
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
