'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Users, Server, Shield, BarChart3 } from 'lucide-react'
import Link from 'next/link'

export default function AdminPage() {
  const adminModules = [
    {
      title: 'User Management',
      description: 'Manage system users and permissions',
      icon: Users,
      href: '/admin/users',
      color: 'text-blue-400'
   
 },
    {
      title: 'System Health',
      description: 'Monitor system performance and status',
      icon: Server,
      href: '/admin/system-health',
      color: 'text-green-400'
    },
    {
      title: 'Security Dashboard',
      description: 'View security events and access logs',
      icon: Shield,
      href: '/security-audit',
      color: 'text-red-400'
    },
  
  {
      title: 'Analytics',
      description: 'System usage and performance analytics',
      icon: BarChart3,
      href: '/admin/analytics',
      color: 'text-purple-400'
    }
  ]

  return (
    <div className="space-y-6 p-6">
      <div>
        <h1 className="text-3xl font-bold text-white">Admin Dashboard</h1>
        <p className="text-gray-300 mt-2">System administration and management</p>
      </div>

      <div className="grid 
grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {adminModules.map((module) => {
          const Icon = module.icon
          return (
            <Link key={module.title} href={module.href}>
              <Card className="bg-gray-800 border-gray-700 hover:border-blue-500 transition-shadow">
                <CardHeader className="flex flex-row items-center space-y-0 pb-2">
           
       <Icon className={`h-6 w-6 ${module.color}`} />
                  <CardTitle className="text-lg ml-2 text-white">{module.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-gray-400">{module.description}</p>
                </CardContent>
 
             </Card>
            </Link>
          )
        })}
      </div>
    </div>
  )
}