// lib/api/client.ts
import axios, { AxiosInstance, AxiosResponse, AxiosError } from 'axios'

class APIClient {
  private client: AxiosInstance
  private uploadClient: AxiosInstance

  constructor() {
    const baseURL = process.env.NEXT_PUBLIC_API_URL;

    console.log('Initializing API client with base URL:', baseURL)

    // Main API client for regular requests
    this.client = axios.create({
      baseURL,
      timeout: 60000, // 60 seconds
      headers: {
        'Content-Type': 'application/json',
      },
    })

    // Upload client for file uploads (no timeout for large files)
    this.uploadClient = axios.create({
      baseURL,
      timeout: 300000, // 5 minutes for uploads
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })

    this.setupInterceptors()
  }

  private setupInterceptors() {
    // Request interceptor for both clients
    const requestInterceptor = (config: any) => {
      const token = localStorage.getItem('access_token')
      // console.log(`Making ${config.method?.toUpperCase()} request to:`, config.url)
      
      if (token) {
        config.headers.Authorization = `Bearer ${token}`
        // console.log('Request includes auth token')
      } else {
        // console.log('Request made without auth token - this might fail')
      }
      
      return config
    }

    // Response interceptor for both clients
    const responseInterceptor = (response: AxiosResponse) => {
      // console.log(`Response received from ${response.config.url}:`, response.status)
      return response
    }

    // Error interceptor for both clients
    const errorInterceptor = (error: AxiosError) => {
      console.error('API Request failed:', {
        url: error.config?.url,
        method: error.config?.method,
        status: error.response?.status,
        data: error.response?.data,
        message: error.message
      })

      if (error.response?.status === 401) {
        console.log('Authentication failed, clearing token')
        localStorage.removeItem('access_token')
        // Don't redirect here to avoid conflicts with React component lifecycle
      }

      return Promise.reject(error)
    }

    // Apply interceptors to both clients
    this.client.interceptors.request.use(requestInterceptor)
    this.client.interceptors.response.use(responseInterceptor, errorInterceptor)

    this.uploadClient.interceptors.request.use(requestInterceptor)
    this.uploadClient.interceptors.response.use(responseInterceptor, errorInterceptor)
  }

  public getClient(): AxiosInstance {
    return this.client
  }

  public getUploadClient(): AxiosInstance {
    return this.uploadClient
  }
}

// Create singleton instance
const apiClientInstance = new APIClient()

// Export clients for direct use
export const apiClient = apiClientInstance.getClient()
export const uploadClient = apiClientInstance.getUploadClient()

export default apiClientInstance