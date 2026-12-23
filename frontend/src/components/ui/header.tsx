'use client'

// import Link from 'next/link'
// import { useAuth } from '@/contexts/auth-context'
import { Button } from './button';
import { usePathname } from 'next/navigation';
// import { LogOut, Menu, Moon, Sun } from 'lucide-react'
// import { useTheme } from '@/contexts/theme-context'

import { Moon, Sun, Type, Info, Bell } from 'lucide-react';
import { useState, useEffect } from 'react';

interface MenuItem {
	title: string
	href: string
	icon: React.ComponentType<{ className?: string }>
	subtitle: string
}

interface HeaderProps {
	mainMenuItems: MenuItem[]
}

export default function Header({ mainMenuItems }: HeaderProps) {
	// const { user, logout } = useAuth()
	// const { theme, toggleTheme } = useTheme()

	const [isDarkMode, setIsDarkMode] = useState(false);
	const [fontSize, setFontSize] = useState('medium');
	const [headerTitle, setHeaderTitle] = useState('Home');
	const [headerSubtitle, setHeaderSubtitle] = useState('Welcome back! Here\'s your overview');

	const pathname = usePathname();

	const getMenuDetails = (path: string) => {
		const matchedItem = mainMenuItems.find(item => {
			if (item.href === '/') {
				return path === '/';
			}
			return path.startsWith(item.href);
		});
		// console.log(mainMenuItems, path, matchedItem);
		if (matchedItem) {
			return {
				title: matchedItem.title,
				subtitle: matchedItem.subtitle
			};
		}
		// Default case
		return {
			title: 'Page',
			subtitle: 'This section is under development'
		};
	};

	useEffect(() => {
		// console.log(pathname)
		const { title, subtitle } = getMenuDetails(pathname);
		// console.log(title);
		setHeaderTitle(title);
		setHeaderSubtitle(subtitle);
	}, [pathname]);

	const toggleTheme = () => {
		setIsDarkMode(!isDarkMode);
		// Theme toggle logic would go here
	};

	const toggleFontSize = () => {
		const sizes = ['small', 'medium', 'large'];
		const currentIndex = sizes.indexOf(fontSize);
		const nextIndex = (currentIndex + 1) % sizes.length;
		setFontSize(sizes[nextIndex]);
		// Font size change logic would go here
	};

	const openUserGuide = () => {
		// User guide logic would go here
		console.log('Opening user guide...');
	};

	const openNotifications = () => {
		// Notifications logic would go here
		console.log('Opening notifications...');
	};

	return (
		<header className="bg-gray-150 border-b border-gray-200 px-8 min-h-20 flex items-center justify-between">
			<div>
				<h1 className="text-gray-700 text-2xl font-semibold">{headerTitle}</h1>
				<p className="text-gray-600 font-semibold mt-1">{headerSubtitle}</p>
			</div>
			<div className="flex items-center gap-2">
				<Button
					variant="ghost"
					size="sm"
					className="h-9 w-9 p-0 hover:bg-gray-100"
					onClick={toggleTheme}
					title="Toggle theme"
				>
					{isDarkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
				</Button>
				<Button
					variant="ghost"
					size="sm"
					className="h-9 w-9 p-0 hover:bg-gray-100"
					onClick={toggleFontSize}
					title="Change font size"
				>
					<Type className="w-4 h-4" />
				</Button>
				<Button
					variant="ghost"
					size="sm"
					className="h-9 w-9 p-0 hover:bg-gray-100"
					onClick={openUserGuide}
					title="User guide"
				>
					<Info className="w-4 h-4" />
				</Button>
				<Button
					variant="ghost"
					size="sm"
					className="h-9 w-9 p-0 hover:bg-gray-100 relative"
					onClick={openNotifications}
					title="Notifications"
				>
					<Bell className="w-4 h-4" />
				</Button>
			</div>
		</header>
	)
}