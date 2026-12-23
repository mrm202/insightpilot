import { apiClient } from './client'

export interface User {
  username: string
  email: string
  full_name?: string
  role: string
  is_active: boolean
}

export interface LoginRequest {
  username: string
  password: string
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: User
}

export const authAPI = {
  async login(username: string, password: string): Promise<LoginResponse> {
    const formData = new FormData()
    formData.append('username', username)
    formData.append('password', password)

    const response = await apiClient.post('/auth/token', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  async register(userData: RegisterRequest): Promise<void> {
    await apiClient.post('/auth/register', null, {
      params: {
        email: userData.email,
        password: userData.password,
        full_name: userData.full_name
      }
    })
  },

  async getCurrentUser(): Promise<User> {
    const response = await apiClient.get('/auth/me')
    return response.data
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await apiClient.post('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword
    })
  }
}