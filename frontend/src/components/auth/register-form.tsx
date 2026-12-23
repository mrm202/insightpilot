// components/auth/register-form.tsx
'use client'

import { useState } from 'react'
import { useAuth } from '@/contexts/auth-context'
import { useRouter } from 'next/navigation'
import { Eye, EyeOff } from 'lucide-react'

export default function RegisterForm() {
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
    full_name: ''
  })
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const { register } = useAuth()
  const router = useRouter()

  const handleSubmit = 
async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const { username, email, password, full_name } = formData
      await register(username, email, password, full_name)
      router.push('/') // Redirect to home, not login
    } catch (error) {
      console.error('Registration failed:', error)
      // TODO: Show error to user
    } finally {
      setLoading(false)
    }
  }

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    })
  }

  return (
   
 <form onSubmit={handleSubmit} className="space-y-6">
      <div>
        <label htmlFor="full_name" className="block text-sm font-medium text-gray-300 mb-2">
          Full Name
        </label>
        <input
          id="full_name"
          name="full_name"
          type="text"
          onChange={handleChange}
          
className="input-field"
        />
      </div>

      <div>
        <label htmlFor="username" className="block text-sm font-medium text-gray-300 mb-2">
          Username
        </label>
        <input
          id="username"
          name="username"
          type="text"
          
onChange={handleChange}
          className="input-field"
          required
        />
      </div>

      <div>
        <label htmlFor="email" className="block text-sm font-medium text-gray-300 mb-2">
          Email
        </label>
        <input
          id="email"
          
name="email"
          type="email"
          onChange={handleChange}
          className="input-field"
          required
        />
      </div>

      <div>
        <label htmlFor="password" className="block text-sm font-medium text-gray-300 mb-2">
          Password
        </label>
        
<div className="relative">
          <input
            id="password"
            name="password"
            type={showPassword ?
'text' : 'password'}
            onChange={handleChange}
            className="input-field pr-10"
            required
          />
          <button
            type="button"
            onClick={() => setShowPassword(!showPassword)}
            className="absolute inset-y-0 right-0 
pr-3 flex items-center"
          >
            {showPassword ?
<EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
          </button>
        </div>
      </div>

      <button
        type="submit"
        disabled={loading}
        className="w-full btn-primary"
      >
        {loading ?
'Creating Account...' : 'Create Account'}
      </button>

      <div className="text-center">
        <a href="/auth/login" className="text-sm font-medium text-[#3A6FC9] hover:text-[#2D5AA3]">
          Already have an account?
Sign In
        </a>
      </div>
    </form>
  )
}