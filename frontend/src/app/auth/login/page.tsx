'use client'

import React, { useState } from 'react'
import Image from 'next/image'
import { useAuth } from '@/contexts/auth-context'
import { useRouter } from 'next/navigation'
import { Button } from '@/components/ui/home-button';
import { LogIn, UserPlus, TrendingUp, Brain, Database, Zap, Shield, BarChart3, Eye, EyeOff } from 'lucide-react';
import logoImage from '@/assets/logo.png'

export default function LoginPage() {

  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const [isLogin, setIsLogin] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [formData, setFormData] = useState({
    email: '',
    fullName: '',
    company: '',
    password: '',
    confirmPassword: ''
  });

  const { login, register } = useAuth()
  const router = useRouter()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      if (isLogin) {
        // Login flow
        await login(formData.email, formData.password);
        router.push('/');
      } else {
        // Signup flow - validation
        if (!formData.email || !formData.fullName || !formData.password) {
          setError('Please fill in all required fields');
          setLoading(false);
          return;
        }
        if (formData.password !== formData.confirmPassword) {
          setError('Passwords do not match');
          setLoading(false);
          return;
        }

        // Call register function
        await register(
          formData.email,
          formData.password,
          formData.fullName
        );
        router.push('/');
      }
    } catch (err: any) {
      console.error(isLogin ? 'Login error:' : 'Registration error:', err);
      setError(
        err.response?.data?.detail ||
        err.message ||
        (isLogin ? 'Login failed. Please check your credentials.' : 'Registration failed. Please try again.')
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#063232] via-[#0a4a4a] to-[#2d5a7b] flex">
      {/* Left Side - Content */}
      <div className="flex-1 flex items-center justify-center p-12">
        <div className="max-w-2xl">
          {/* Logo and Brand */}
          <div className="flex items-center gap-3 mb-12">
            <Image src={logoImage} alt="Neural Ledger Logo" width={50} height={50} />
            <div>
              <h1 className="text-white text-5xl">Neural Ledger</h1>
              <p className="text-green-300">AI powered Decision-Making Platform</p>
            </div>
          </div>

          {/* Main Heading */}
          <div className="mb-12">
            <h2 className="text-white text-6xl mb-6 leading-tight">
              Smarter CFO Decisions
              <span className="block bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] bg-clip-text text-transparent">
                Powered by AI
              </span>
            </h2>
            <p className="text-gray-300 text-xl leading-relaxed">
              Our mission is to augment CFOs and Finance teams in the MENA region
              and beyond with the most advanced Financial Decision-Making Platform powered by AI Agents.
            </p>
          </div>

          {/* Feature Boxes */}
          <div className="grid grid-cols-2 gap-6">
            <div className="bg-gradient-to-br from-[#5b9fe3] to-[#4a8ed2] p-6 rounded-2xl transform hover:scale-105 transition-all">
              <div className="w-14 h-14 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center mb-4">
                <Brain className="w-8 h-8 text-white" />
              </div>
              <h3 className="text-white text-2xl mb-2">Agentic AI Engine</h3>
              <p className="text-blue-100">
                LLMs and LRMs ingest, clean, and visualize your data, then guide decisions with assisted deep-dives and simulations.
              </p>
            </div>

            <div className="bg-gradient-to-br from-[#6abb49] to-[#5aa939] p-6 rounded-2xl transform hover:scale-105 transition-all">
              <div className="w-14 h-14 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center mb-4">
                <TrendingUp className="w-8 h-8 text-white" />
              </div>
              <h3 className="text-white text-2xl mb-2">Finance-friendly UX</h3>
              <p className="text-green-100">
                Built for accountants. No IT or data science needed, it feels as familiar as Excel.
              </p>
            </div>

            <div className="bg-gradient-to-br from-[#063232] to-[#0a4a4a] p-6 rounded-2xl border-2 border-[#5b9fe3]/30 transform hover:scale-105 transition-all">
              <div className="w-14 h-14 bg-[#5b9fe3]/20 backdrop-blur-sm rounded-xl flex items-center justify-center mb-4">
                <BarChart3 className="w-8 h-8 text-[#5b9fe3]" />
              </div>
              <h3 className="text-white text-2xl mb-2">Enterprise Data Hub</h3>
              <p className="text-gray-300">
                Connect ERP, CRM, HRM, and files in one place for a single source of truth across the finance stack.
              </p>
            </div>

            <div className="bg-gradient-to-br from-purple-600 to-purple-800 p-6 rounded-2xl transform hover:scale-105 transition-all">
              <div className="w-14 h-14 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center mb-4">
                <Database className="w-8 h-8 text-white" />
              </div>
              <h3 className="text-white text-2xl mb-2">Secure and Auditable</h3>
              <p className="text-purple-100">
                SOC 2–ready controls, privacy by design, full audit trails, and permissioning that protects sensitive enterprise data.
              </p>
            </div>
          </div>

          {/* Additional Features */}
          <div className="mt-8 flex items-center justify-between gap-8 text-gray-300">
            <div className="flex items-center gap-2">
              <Shield className="w-5 h-5 text-[#6abb49]" />
              <span>Bank-level Security</span>
            </div>
            <div className="flex items-center gap-2">
              <Zap className="w-5 h-5 text-[#5b9fe3]" />
              <span>Lightning Fast</span>
            </div>
            <div className="flex items-center gap-2">
              <Brain className="w-5 h-5 text-purple-400" />
              <span>Neo AI Assistant</span>
            </div>
          </div>
        </div>
      </div>

      {/* Right Side - Login/Signup Panel */}
      <form className="w-[480px] bg-white flex items-center justify-center p-12">
        <div className="w-full max-w-md">
          {/* Toggle Tabs */}
          {/* <div className="flex bg-gray-100 rounded-xl p-1 mb-8">
            <button
              onClick={() => {setIsLogin(true); setError('');}}
              className={`flex-1 py-3 px-4 rounded-lg transition-all ${isLogin
                ? 'bg-white shadow-sm text-gray-900'
                : 'text-gray-600 hover:text-gray-900'
                }`}
            >
              <LogIn className="w-4 h-4 inline mr-2" />
              Login
            </button>
            <button
              onClick={() => {setIsLogin(false); setError('');}}
              className={`flex-1 py-3 px-4 rounded-lg transition-all ${!isLogin
                ? 'bg-white shadow-sm text-gray-900'
                : 'text-gray-600 hover:text-gray-900'
                }`}
            >
              <UserPlus className="w-4 h-4 inline mr-2" />
              Sign Up
            </button>
          </div> */}

          {/* Welcome Message */}
          <div className="mb-8 text-center">
            <h3 className="text-gray-900 text-3xl mb-2">
              {isLogin ? 'Welcome Back!' : 'Get Started'}
            </h3>
            <p className="text-gray-600">
              {isLogin
                ? 'Sign in to access your dashboard'
                : 'Create your account to begin'}
            </p>
          </div>

          {/* Error Message */}
          {error && (
            <div className="bg-red-50 border border-red-200 text-red-600 px-4 py-3 rounded-xl text-sm">
              {error}
            </div>
          )}

          {/* Form */}
          <div className="space-y-5">
            {/* Login: Email field */}
            {isLogin && (
              <div>
                <label className="block text-gray-700 mb-2">Email</label>
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="you@company.com"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent"
                  required
                />
              </div>
            )}

            {/* Signup: Email (required) */}
            {!isLogin && (
              <div>
                <label className="block text-gray-700 mb-2">Email *</label>
                <input
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="you@company.com"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent"
                  required
                />
              </div>
            )}

            {/* Signup: Full Name (required) */}
            {!isLogin && (
              <div>
                <label className="block text-gray-700 mb-2">Full Name *</label>
                <input
                  type="text"
                  value={formData.fullName}
                  onChange={(e) => setFormData({ ...formData, fullName: e.target.value })}
                  placeholder="John Doe"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent"
                  required
                />
              </div>
            )}

            {/* Signup: Company Name (optional) */}
            {!isLogin && (
              <div>
                <label className="block text-gray-700 mb-2">Company Name (optional)</label>
                <input
                  type="text"
                  value={formData.company}
                  onChange={(e) => setFormData({ ...formData, company: e.target.value })}
                  placeholder="Your Company"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent"
                />
              </div>
            )}

            {/* Password field */}
            <div>
              <label className="block text-gray-700 mb-2">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={formData.password}
                  onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                  placeholder="••••••••"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent"
                  required
                  autoComplete={isLogin ? "current-password" : "new-password"}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                >
                  {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                </button>
              </div>
            </div>

            {/* Signup: Confirm Password */}
            {!isLogin && (
              <div>
                <label className="block text-gray-700 mb-2">Confirm Password</label>
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={formData.confirmPassword}
                  onChange={(e) => setFormData({ ...formData, confirmPassword: e.target.value })}
                  placeholder="••••••••"
                  className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#5b9fe3] focus:border-transparent"
                  required
                  autoComplete={"new-password"}
                />
              </div>
            )}

            {/* Login: Remember me & Forgot password */}
            {isLogin && (
              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2">
                  <input type="checkbox" className="w-4 h-4 text-[#5b9fe3] rounded" />
                  <span className="text-gray-600">Remember me</span>
                </label>
                <a href="#" className="text-[#5b9fe3] hover:text-[#4a8ed2]">
                  Forgot password?
                </a>
              </div>
            )}

            {/* Submit Button */}
            <Button
              onClick={handleSubmit}
              className="w-full py-6 bg-gradient-to-r from-[#5b9fe3] to-[#6abb49] hover:shadow-xl transition-all text-lg text-white"
              disabled={loading}
            >
              {isLogin
                ? (loading ? 'Signing in...' : 'Sign In')
                : (loading ? 'Creating Account...' : 'Create Account')
              }
            </Button>

            {/* Terms & Privacy Policy */}
            {!isLogin && (
              <p className="text-gray-500 text-center text-sm">
                By signing up, you agree to our{' '}
                <a href="#" className="text-[#5b9fe3] hover:underline">Terms</a>
                {' '}and{' '}
                <a href="#" className="text-[#5b9fe3] hover:underline">Privacy Policy</a>
              </p>
            )}
          </div>

          {/* Social Login Options */}
          {/* <div className="mt-8">
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-gray-300"></div>
              </div>
              <div className="relative flex justify-center">
                <span className="px-4 bg-white text-gray-500">Or continue with</span>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 mt-6">
              <button
                className="flex items-center justify-center gap-2 px-4 py-3 border border-gray-300 rounded-xl hover:bg-gray-50 transition-colors"
                disabled={loading}
              >
                <svg className="w-5 h-5" viewBox="0 0 24 24">
                  <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                  <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                  <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                  <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                </svg>
                Google
              </button>
              <button
                className="flex items-center justify-center gap-2 px-4 py-3 border border-gray-300 rounded-xl hover:bg-gray-50 transition-colors"
                disabled={loading}
              >
                <svg className="w-5 h-5" fill="#1877F2" viewBox="0 0 24 24">
                  <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" />
                </svg>
                Facebook
              </button>
            </div>
          </div> */}

        </div>
      </form>
    </div>
  );
}