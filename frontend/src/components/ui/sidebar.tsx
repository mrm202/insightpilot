'use client'

import React from 'react'
import {
	Home, Settings, ChevronRight, ChevronLeft, LogOut, LayoutDashboard,
	FileText, MessageSquare, Database, MoreVertical, User, CreditCard, Bell,
	Subtitles
} from 'lucide-react'
import Link from 'next/link'
import { usePathname, useRouter } from 'next/navigation'

import { useAuth } from '@/contexts/auth-context';
import logoImage from '@/assets/logo.png';
import titleImage from '@/assets/title.png';
import { useState } from 'react';
import Image from "next/image";

import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuGroup,
	DropdownMenuItem,
	DropdownMenuLabel,
	DropdownMenuSeparator,
	DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

// const moreItems = [
//   { title: 'PDPL Compliance', href: '/pdpl-compliance', icon: Shield },
//   { title: 'Security Audit', href: '/security-audit', icon: Lock },
//   { title: 'Ethical AI', href: '/ethical-ai', icon: Brain },
//   { title: 'Admin', href: '/admin', icon: Shield },
// ]

interface MenuItem {
	title: string
	href: string
	icon: React.ComponentType<{ className?: string }>
	subtitle: string
}

interface SidebarProps {
	mainMenuItems: MenuItem[]
}

export default function Sidebar({ mainMenuItems }: SidebarProps) {

	const pathname = usePathname()
	const router = useRouter()
	const { user, logout } = useAuth();
	const [isMinimized, setIsMinimized] = useState(false)

	const isActive = (href: string) => {
		if (href === '/') {
			return pathname === '/'
		}
		return pathname.startsWith(href)
	}

	const handleMenuClick = (href: string) => {
		router.push(href)
	}

	return (
		<div
			className={`bg-gradient-to-b from-[#063232] to-[#0a4a4a] text-white flex flex-col transition-all duration-300 ${isMinimized ? 'w-20' : 'w-64'
				}`}
			style={{ '--sidebar-width': isMinimized ? '80px' : '280px' } as React.CSSProperties}
		>
			{/* Logo */}
			<Link href="/">
				<div className="px-6 h-20  flex items-center justify-between">
					{isMinimized
						? <Image src={logoImage} alt="Neural Ledger Logo" width={32} height={32} />
						: (
							<div className="w-full flex items-center gap-2">
								<Image src={logoImage} alt="Neural Ledger Logo" width={32} height={32} />
								<Image src={titleImage} alt="Neural Ledger" width={120} height={36} className="w-full h-auto" />
							</div>
						)
					}
				</div>
			</Link>

			{/* Toggle Button */}
			<div className="px-4 py-3">
				<button
					onClick={() => setIsMinimized(!isMinimized)}
					className="w-full flex items-center justify-center p-2 rounded-lg text-white font-medium hover:bg-white/10 transition-colors"
				>
					{isMinimized ? (
						<ChevronRight className="w-5 h-5" />
					) : (
						<>
							<ChevronLeft className="w-5 h-5 mr-2" />
							{!isMinimized && <span>Collapse</span>}
						</>
					)}
				</button>
			</div>

			{/* Menu Items */}
			<nav className="flex-1 p-4 space-y-1">
				{mainMenuItems.map((item) => {
					const Icon = item.icon;
					const active = isActive(item.href)

					return (
						<div key={item.title} className="relative group">
							<button
								onClick={() => handleMenuClick(item.href)}
								className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-colors ${active
									? 'bg-[#5b9fe3] text-white'
									: 'text-white/80 hover:bg-[#6abb49] hover:text-white'
									} ${isMinimized ? 'justify-center' : ''}`}
							>
								<Icon className="w-5 h-5 flex-shrink-0" />
								{!isMinimized && <span className='font-medium'>{item.title}</span>}
							</button>

							{/* Tooltip for minimized state */}
							{isMinimized && (
								<div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 px-3 py-2 bg-gray-900 text-white text-sm rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity whitespace-nowrap z-50">
									{item.title}
									<div className="absolute right-full top-1/2 -translate-y-1/2 border-4 border-transparent border-r-gray-900"></div>
								</div>
							)}
						</div>
					);
				})}
			</nav>

			{/* User Profile */}
			<div className="p-4 border-t border-white/10">
				{!isMinimized ? (
					<div className="flex items-center gap-2">
						<div className="w-10 h-10 bg-gradient-to-br from-[#5b9fe3] to-[#6abb49] rounded-full flex items-center justify-center text-white font-bold flex-shrink-0">
							{user?.full_name
								? user.full_name
									.split(' ')
									.map((n) => n[0])
									.join('')
								: 'U'
							}
						</div>
						<div className="flex-1 min-w-0">
							<p className="text-white truncate font-medium text-[16px]">{user?.full_name}</p>
							<p className="text-white/60 text-[14px] font-semibold truncate">Demo</p>
						</div>
						<DropdownMenu>
							<DropdownMenuTrigger asChild>
								<button
									className="p-2 text-white/60 hover:text-[#6abb49] hover:bg-white/10 rounded-lg transition-all"
									title="User Menu"
								>
									<MoreVertical className="w-5 h-5" />
								</button>
							</DropdownMenuTrigger>
							<DropdownMenuContent
								align="end"
								side="right"
								className="w-56 bg-[#063232] border-white/10 text-white"
							>
								<DropdownMenuLabel className="text-white/60">Settings</DropdownMenuLabel>
								<DropdownMenuGroup>
									<DropdownMenuItem className="focus:bg-white/10 focus:text-white cursor-pointer">
										<User className="mr-2 h-4 w-4" />
										<span>Account</span>
									</DropdownMenuItem>
									<DropdownMenuItem className="focus:bg-white/10 focus:text-white cursor-pointer">
										<CreditCard className="mr-2 h-4 w-4" />
										<span>Billing</span>
									</DropdownMenuItem>
									<DropdownMenuItem className="focus:bg-white/10 focus:text-white cursor-pointer">
										<Bell className="mr-2 h-4 w-4" />
										<span>Notifications</span>
									</DropdownMenuItem>
								</DropdownMenuGroup>
								<DropdownMenuSeparator className="bg-white/10" />
								<DropdownMenuItem
									onClick={logout}
									className="focus:bg-white/10 focus:text-[#6abb49] cursor-pointer"
								>
									<LogOut className="mr-2 h-4 w-4" />
									<span>Logout</span>
								</DropdownMenuItem>
							</DropdownMenuContent>
						</DropdownMenu>
					</div>
				) : (
					<div className="space-y-3">
						<div className="relative group">
							<div className="w-10 h-10 bg-gradient-to-br from-[#5b9fe3] to-[#6abb49] rounded-full flex items-center justify-center text-white font-bold mx-auto">
								{user?.full_name
									? user.full_name
										.split(' ')
										.map((n) => n[0])
										.join('')
									: 'U'
								}
							</div>
							{/* Tooltip for user profile */}
							<div className="absolute left-full ml-2 bottom-0 px-3 py-2 bg-gray-900 text-white text-sm rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity whitespace-nowrap z-50">
								<p>{user?.full_name}</p>
								<p className="text-white/60">Demo</p>
								<div className="absolute right-full top-1/2 -translate-y-1/2 border-4 border-transparent border-r-gray-900"></div>
							</div>
						</div>
						{/* <div className="relative group">
							<button
								onClick={logout}
								className="w-10 h-10 mx-auto flex items-center justify-center text-white/60 hover:text-[#6abb49] hover:bg-white/10 rounded-lg transition-all"
							>
								<LogOut className="w-5 h-5" />
							</button> */}
						{/* Tooltip for logout */}
						{/* <div className="absolute left-full ml-2 bottom-0 px-3 py-2 bg-gray-900 text-white text-sm rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity whitespace-nowrap z-50">
								Logout
								<div className="absolute right-full top-1/2 -translate-y-1/2 border-4 border-transparent border-r-gray-900"></div>
							</div>
						</div> */}
						<div className="relative group">
							<DropdownMenu>
								<DropdownMenuTrigger asChild>
									<button
										className="w-10 h-10 mx-auto flex items-center justify-center text-white/60 hover:text-[#6abb49] hover:bg-white/10 rounded-lg transition-all"
									>
										<MoreVertical className="w-5 h-5" />
									</button>
								</DropdownMenuTrigger>
								<DropdownMenuContent
									align="end"
									side="right"
									className="w-56 bg-[#063232] border-white/10 text-white"
								>
									<DropdownMenuLabel className="text-white/60">Settings</DropdownMenuLabel>
									<DropdownMenuGroup>
										<DropdownMenuItem className="focus:bg-white/10 focus:text-white cursor-pointer">
											<User className="mr-2 h-4 w-4" />
											<span>Account</span>
										</DropdownMenuItem>
										<DropdownMenuItem className="focus:bg-white/10 focus:text-white cursor-pointer">
											<CreditCard className="mr-2 h-4 w-4" />
											<span>Billing</span>
										</DropdownMenuItem>
										<DropdownMenuItem className="focus:bg-white/10 focus:text-white cursor-pointer">
											<Bell className="mr-2 h-4 w-4" />
											<span>Notifications</span>
										</DropdownMenuItem>
									</DropdownMenuGroup>
									<DropdownMenuSeparator className="bg-white/10" />
									<DropdownMenuItem
										onClick={logout}
										className="focus:bg-white/10 focus:text-[#6abb49] cursor-pointer"
									>
										<LogOut className="mr-2 h-4 w-4" />
										<span>Logout</span>
									</DropdownMenuItem>
								</DropdownMenuContent>
							</DropdownMenu>
							{/* Tooltip for menu */}
							<div className="absolute left-full ml-2 bottom-0 px-3 py-2 bg-gray-900 text-white text-sm rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity whitespace-nowrap z-50">
								User Menu
								<div className="absolute right-full top-1/2 -translate-y-1/2 border-4 border-transparent border-r-gray-900"></div>
							</div>
						</div>
					</div>
				)}
			</div>
		</div>
	)
}