'use client'

// import Header from '@/components/ui/header';
import Sidebar from '@/components/ui/sidebar';
import { usePathname } from 'next/navigation';
import {
    Home, Settings, LayoutDashboard, FileText, MessageSquare, Database
} from 'lucide-react';

export default function MainLayout({ children }: { children: React.ReactNode }) {

    const pathname = usePathname();
    const isAuthPage = pathname.startsWith('/auth');

    const mainMenuItems = [
        { title: 'Home', href: '/', icon: Home, subtitle: "Welcome back! Here's your overview" },
        { title: 'Ask Neo', href: '/ask-neo', icon: MessageSquare, subtitle: 'Your AI-powered financial assistant' },
        { title: 'Dashboard', href: '/dashboards', icon: LayoutDashboard, subtitle: 'Manage and view your data' },
        { title: 'Reports', href: '/reports', icon: FileText, subtitle: 'Generate and analyze reports' },
        { title: 'Data Explorer', href: '/core-data', icon: Database, subtitle: "Connect data sources and explore your data" },
        { title: 'Settings', href: '/settings', icon: Settings, subtitle: "Configure your preferences" },
    ]

    return (
        <>
            {isAuthPage
                ? <main className="flex-1 overflow-auto">{children}</main>
                : (
                    <div className="flex h-screen">
                        <Sidebar mainMenuItems={mainMenuItems} />
                        <div className="flex-1 flex flex-col overflow-auto">
                            {/* <Header mainMenuItems={mainMenuItems} /> */}
                            <main>
                                {children}
                            </main>
                        </div>
                    </div>
                )
            }
        </>
    )
}