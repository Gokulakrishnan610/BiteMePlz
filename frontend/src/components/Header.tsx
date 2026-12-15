import { Button } from './ui/button';
import { Card } from './ui/card';
    "use client"

    import { useState } from "react"
    import { Link, useNavigate } from "react-router-dom"
    import { MenuIcon, X, Store } from "lucide-react"
    import { useAuth } from "../context/AuthContext"

    // Navbar Components
interface HoveredLinkProps {
  children: React.ReactNode;
  href: string;
  [key: string]: unknown;
}

const HoveredLink = ({ children, href, ...rest }: HoveredLinkProps) => {
    return (
        <Link
        {...rest}
        to={href}
        className="text-neutral-700 dark:text-neutral-200 hover:text-zinc-600 dark:hover:text-zinc-400 transition-colors duration-200"
        >
        {children}
        </Link>
    )
    }



    interface NavbarProps {
    className?: string
    }

    export default function Navbar({ className }: NavbarProps) {
    const [active, setActive] = useState<string | null>(null)
    const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false)
    const { logout } = useAuth()
    const navigate = useNavigate()

    const handleLogout = () => {
        logout()
        navigate("/login")
    }

    return (
        <>
        {/* Desktop Navbar */}
        <div
            className={`fixed top-4 sm:top-6 md:top-8 lg:top-8 xl:top-10 inset-x-0 max-w-xs sm:max-w-sm md:max-w-2xl lg:max-w-6xl xl:max-w-7xl mx-auto z-50 px-4 sm:px-6 md:px-8 lg:px-12 xl:px-16 hidden md:block ${className || ""}`}
            onMouseLeave={() => setActive(null)}
        >
            <div className="relative rounded-full border border-gray-200 dark:border-white/[0.2] bg-white/90 dark:bg-black/90 backdrop-blur-md shadow-sm hover:shadow-sm transition-all duration-300 flex items-center justify-between px-4 sm:px-6 lg:px-8 xl:px-10 py-1.5 sm:py-2 lg:py-2 xl:py-2.5">
            {/* Logo Section */}
            <div className="flex items-center flex-shrink-0">
                <Link to="/" className="flex items-center space-x-1.5 group py-1">
                  <span className="text-xl sm:text-2xl font-semibold tracking-tight text-gray-900 dark:text-white group-hover:text-zinc-600 dark:group-hover:text-zinc-400 transition-colors">
                    KIOSK
                  </span>
                  <span className="w-1.5 h-1.5 rounded-full bg-zinc-600"></span>
                </Link>
            </div>

            {/* Left spacer for balance */}
            <div className="w-14 sm:w-16 md:w-18 lg:w-16 xl:w-18 flex-shrink-0"></div>

            {/* Account Dropdown - Right Side */}
            <div className="flex items-center">
                <div onMouseEnter={() => setActive("Account")} className="relative">
                <p className="cursor-pointer text-black hover:text-zinc-600 dark:text-white dark:hover:text-zinc-400 transition-colors duration-200 text-sm sm:text-base lg:text-base font-medium">
                    Settings
                </p>
                {active === "Account" && (
                    <div className="absolute top-[calc(100%_+_1.2rem)] right-0 pt-4 animate-in fade-in-0 slide-in-from-top-2 duration-200">
                    <Card className="bg-white dark:bg-black backdrop-blur-sm rounded-lg overflow-hidden border border-gray-200 dark:border-white/[0.2] shadow-sm min-w-[200px] lg:min-w-[250px] xl:min-w-[280px]">
                        <div className="p-4 lg:p-5">
                        <div className="flex flex-col space-y-3 lg:space-y-4 text-sm lg:text-base">
                            <HoveredLink href="/profile">My Profile</HoveredLink>
                            <HoveredLink href="/orders">My Orders</HoveredLink>
                            <HoveredLink href="/cart">Shopping Cart</HoveredLink>
                            <Button variant="default"
                            onClick={handleLogout}
                            className="text-left text-red-600 hover:text-zinc-600 dark:text-red-400 dark:hover:text-zinc-400 transition-all duration-200 text-sm px-2 py-1 -mx-2 -my-1 rounded hover:bg-zinc-50 dark:hover:bg-zinc-900/20 hover:translate-x-1"
                            >
                            Logout
                            </Button>
                        </div>
                        </div>
                    </Card>
                    </div>
                )}
                </div>
            </div>
            </div>
        </div>

        {/* Mobile Navbar */}
        <div className="fixed top-4 left-4 right-4 z-50 md:hidden">
            <div className="relative bg-white/90 dark:bg-black/90 backdrop-blur-md rounded-full border border-gray-200 dark:border-white/[0.2] shadow-sm px-4 py-3 flex items-center justify-between">
            {/* Mobile Logo */}
            <Link to="/" className="flex items-center space-x-1.5 py-1">
                <span className="text-lg font-semibold tracking-tight text-gray-900 dark:text-white">
                  KIOSK
                </span>
                <span className="w-1.5 h-1.5 rounded-full bg-zinc-600"></span>
            </Link>

            {/* Mobile Menu Button */}
            <Button variant="ghost"
                onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
                className="p-2 rounded-full hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors duration-200"
            >
                {isMobileMenuOpen ? (
                <X size={20} className="text-gray-700 dark:text-gray-300" />
                ) : (
                <MenuIcon size={20} className="text-gray-700 dark:text-gray-300" />
                )}
            </Button>
            </div>

            {/* Mobile Menu Dropdown */}
            {isMobileMenuOpen && (
            <>
              {/* Backdrop */}
              <div className="fixed inset-0 bg-black/20 z-30" onClick={() => setIsMobileMenuOpen(false)} />
              <div className="absolute top-full left-0 right-0 mt-4 bg-white/95 dark:bg-black/95 backdrop-blur-md rounded-lg border border-gray-200 dark:border-white/[0.2] shadow-sm p-4 max-h-[70vh] overflow-y-auto animate-in fade-in-0 slide-in-from-top-2 duration-300 z-40">
                <div className="space-y-6">
                {/* Account Section */}
                <div>
                    <h3 className="font-semibold text-zinc-600 mb-3 text-base">Settings</h3>
                    <div className="space-y-2 pl-4">
                    <div className="py-2">
                        <HoveredLink href="/profile">My Profile</HoveredLink>
                    </div>
                    <div className="py-2">
                        <HoveredLink href="/orders">My Orders</HoveredLink>
                    </div>
                    <div className="py-2">
                        <HoveredLink href="/cart">Shopping Cart</HoveredLink>
                    </div>

                    <div className="py-2 border-t border-gray-200 dark:border-gray-700 pt-4 mt-4">
                        <Button variant="default"
                        onClick={handleLogout}
                        className="text-left text-red-600 hover:text-zinc-600 dark:text-red-400 dark:hover:text-zinc-400 transition-all duration-200 text-sm w-full px-2 py-1 -mx-2 -my-1 rounded hover:bg-zinc-50 dark:hover:bg-zinc-900/20 hover:translate-x-1"
                        >
                        Logout
                        </Button>
                    </div>
                    </div>
                </div>
                </div>
            </div>
            </>
            )}
        </div>
        </>
    )
    }
