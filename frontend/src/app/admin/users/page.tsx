// app/admin/users/page.tsx
'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import LoadingSpinner from '@/components/ui/loading-spinner'
import { User, Trash2, Edit, Plus } from 'lucide-react'

// Placeholder data
const users = [
  { id: 1, username: 'admin', email: 'admin@company.com', role: 'admin', is_active: true, created_at: '2024-01-15' },
  { id: 2, username: 'john_doe', email: 'john@company.com', role: 'user', is_active: 
true, created_at: '2024-02-01' },
  { id: 3, username: 'jane_smith', email: 'jane@company.com', role: 'analyst', is_active: false, created_at: '2024-03-10' }
]

export default function UsersPage() {
  const [filteredUsers, setFilteredUsers] = useState(users)
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    setFilteredUsers(users.filter(user => 
      user.username.toLowerCase().includes(search.toLowerCase()) ||
user.email.toLowerCase().includes(search.toLowerCase())
    ))
  }, [search])

  const handleDelete = (id: number) => {
    if (confirm('Are you sure you want to delete this user?')) {
      setFilteredUsers(prev => prev.filter(user => user.id !== id))
    }
  }

  return (
    <div className="space-y-6 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-white">User Management</h1>
        <div className="flex items-center space-x-2">
          <Input
    
        placeholder="Search users..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-64 bg-dark border-gray-600 text-white"
          />
          <Button>
            <Plus className="h-4 w-4 mr-2" />
            Add User
    
      </Button>
        </div>
      </div>

      <Card className="bg-gray-800 border-gray-700 text-white">
        <CardHeader>
          <CardTitle className="text-white">Active Users ({filteredUsers.length})</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
  
              <TableHead>Username</TableHead>
                <TableHead>Email</TableHead>
                <TableHead>Role</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Created</TableHead>
                <TableHead>Actions</TableHead>
      
        </TableRow>
            </TableHeader>
            <TableBody>
              {filteredUsers.map(user => (
                <TableRow key={user.id}>
                  <TableCell className="font-medium">{user.username}</TableCell>
                
  <TableCell>{user.email}</TableCell>
                  <TableCell>
                    <Badge variant={user.role === 'admin' ?
'default' : 'outline'}>
                      {user.role}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    
<Badge variant={user.is_active ? 'default' : 'destructive'}>
                      {user.is_active ?
'Active' : 'Inactive'}
                    </Badge>
                  </TableCell>
                  <TableCell>{user.created_at}</TableCell>
                  <TableCell className="flex space-x-2">
                    <Button variant="ghost" 
size="sm">
                      <Edit className="h-4 w-4" />
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => handleDelete(user.id)}>
                      <Trash2 className="h-4 w-4" />
     
               </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          {filteredUsers.length === 0 && (
 
           <div className="text-center py-8 text-gray-400">
              No users found matching your search.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}