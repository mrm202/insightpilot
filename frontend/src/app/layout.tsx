import './globals.css'
import { AuthProvider } from '@/contexts/auth-context'
import { NotificationProvider } from '@/contexts/notification-context'
import { ThemeProvider } from '@/contexts/theme-context'
import MainLayout from '@/components/ui/main-layout'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'Neural Ledger',
  description: 'AI-Powered Financial Intelligence Platform for Multinational Companies',
  icons: {
    icon: '/favicon.ico',
  },
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {

  return (
    <html lang="en">
      <body className="antialiased">
        <ThemeProvider>
          <NotificationProvider>
            <AuthProvider>
              <MainLayout>
                {children}
              </MainLayout>
            </AuthProvider>
          </NotificationProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}