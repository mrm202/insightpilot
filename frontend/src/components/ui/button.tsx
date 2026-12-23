// components/ui/button.tsx
import { cn } from '@/lib/utils'
import { forwardRef } from 'react'

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link' | 'success'
  size?: 'default' | 'sm' | 'lg' | 'icon'
  asChild?: boolean
}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'default', size = 'default', asChild = false, ...props }, ref) => {
    const baseClasses = "inline-flex items-center justify-center rounded-md text-sm font-medium ring-offset-background transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#3A6FC9] focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50"
    
    const variantClasses = {
      default: "bg-gradient-to-r from-[#3A6FC9] to-[#4D72AF] text-white hover:opacity-90",
      destructive: "bg-red-500 text-white hover:bg-red-600",
      outline: "border border-gray-600 bg-[#010102] hover:bg-gray-800 text-white",
      secondary: "bg-gray-700 text-white hover:bg-gray-600",
      ghost: "hover:bg-gray-700 text-gray-300",
      link: "text-[#3A6FC9] underline-offset-4 hover:underline",
      success: "bg-gradient-to-r from-[#45C467] to-[#5DAC45] text-white hover:opacity-90"
    }
    
    const sizeClasses = {
      default: "h-10 px-4 py-2",
      sm: "h-9 rounded-md px-3",
      lg: "h-11 rounded-md px-8",
      icon: "h-10 w-10"
    }

    return (
      <button
        className={cn(baseClasses, variantClasses[variant], sizeClasses[size], className)}
        ref={ref}
        {...props}
      />
    )
  }
)

Button.displayName = 'Button'

export { Button }