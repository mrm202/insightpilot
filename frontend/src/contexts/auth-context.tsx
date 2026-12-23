'use client'

import React, { createContext, useContext, useEffect, useState } from 'react'
import { authAPI } from '@/lib/api/auth'

interface User {
  id: string
  username: string
  email: string
  role: 'admin' | 'user'
  full_name?: string
  is_active: boolean
  created_at: string
}

interface AuthContextType {
  user: User | null
  isAuthenticated: boolean
  loading: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  register: (username: string, email: string, password: string, full_name?: string) => Promise<void>
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
  checkAuth: () => Promise<boolean>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    checkAuth()
  }, [])

  const checkAuth = async (): Promise<boolean> => {
    try {
      const token = localStorage.getItem('access_token')
      // console.log('Auth check - Token exists:', !!token)
      
      if (token) {
        const userData: any = await authAPI.getCurrentUser()
        // console.log('Auth check - User data:', userData)
        
        // Transform backend user to frontend user format
        const transformedUser: User = {
          id: userData.id?.toString() || '1',
          username: userData.username,
          email: userData.email,
          role: userData.role as 'admin' | 'user',
          full_name: userData.full_name,
          is_active: userData.is_active !== false,
          created_at: userData.created_at || new Date().toISOString()
        }
        
        setUser(transformedUser)
        return true
      } else {
        console.log('Auth check - No token found')
        setUser(null)
        return false
      }
    } catch (error) {
      console.error('Auth check failed:', error)
      // Clear invalid token
      localStorage.removeItem('access_token')
      setUser(null)
      return false
    } finally {
      setLoading(false)
    }
  }

  const login = async (username: string, password: string) => {
    try {
      console.log('Attempting login for user:', username)
      const response = await authAPI.login(username, password)
      console.log('Login successful, token received')
      
      localStorage.setItem('access_token', response.access_token)
      
      // Get user data after login
      const userData: any = await authAPI.getCurrentUser()
      
      // Transform backend user to frontend user format
      const transformedUser: User = {
        id: userData.id?.toString() || '1',
        username: userData.username,
        email: userData.email,
        role: userData.role as 'admin' | 'user',
        full_name: userData.full_name,
        is_active: userData.is_active !== false,
        created_at: userData.created_at || new Date().toISOString()
      }
      
      setUser(transformedUser)
      
      console.log('User data set, login complete')
    } catch (error) {
      console.error('Login failed:', error)
      // Clear any potentially invalid token
      localStorage.removeItem('access_token')
      setUser(null)
      throw error
    }
  }

  const register = async (email: string, password: string, full_name?: string) => {
  try {
    await authAPI.register({ email, password, full_name })
    // After registration, automatically log the user in with email
    await login(email, password)
  } catch (error) {
    console.error('Registration failed:', error)
    throw error
  }
}

  const changePassword = async (currentPassword: string, newPassword: string) => {
    try {
      await authAPI.changePassword(currentPassword, newPassword)
    } catch (error) {
      console.error('Password change failed:', error)
      throw error
    }
  }

  const logout = () => {
    console.log('Logging out user')
    localStorage.removeItem('access_token')
    setUser(null)
    // Redirect to login page
    if (typeof window !== 'undefined') {
      window.location.href = '/auth/login'
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        loading,
        login,
        logout,
        register,
        changePassword,
        checkAuth,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}