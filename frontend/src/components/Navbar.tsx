import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Menu, Store, X, ShoppingBag, UserRound, Receipt, LayoutDashboard } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button } from './ui/button';
import { Sheet, SheetContent, SheetTitle, SheetDescription, SheetClose } from './ui/sheet';
import { cn } from '../lib/utils';

export default function Navbar({ className }: { className?: string }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const links = [
    { to: '/', label: 'Browse shops', icon: Store },
    { to: '/orders', label: 'My orders', icon: Receipt },
    { to: '/cart', label: 'Cart', icon: ShoppingBag },
    { to: '/profile', label: user?.role === 'parent' ? 'Parent dashboard' : 'Profile', icon: UserRound },
    ...(user && ['admin', 'shopAdmin'].includes(user.role) ? [{ to: user.role === 'admin' ? '/backoffice' : '/shopadmin', label: 'Dashboard', icon: LayoutDashboard }] : []),
  ];
  const navigation = links.map(item => <Button key={item.to} asChild variant="ghost" className="justify-start text-muted-foreground"><NavLink end={item.to === '/'} to={item.to} onClick={() => setOpen(false)} className={({ isActive }) => isActive ? 'bg-secondary text-foreground' : ''}><item.icon />{item.label}</NavLink></Button>);
  return <header className={cn('navbar fixed inset-x-0 top-0 z-40 border-b bg-background', className)}>
    <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
      <Link to="/" className="flex items-center gap-2.5 text-base font-semibold tracking-tight"><span className="flex size-8 items-center justify-center rounded-md bg-primary text-primary-foreground"><Store size={17} /></span>Campus Kiosk</Link>
      <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">{navigation}</nav>
      <Button variant="outline" size="icon" className="md:hidden" aria-label="Open navigation" onClick={() => setOpen(true)}><Menu /></Button>
    </div>
    <Sheet open={open} onOpenChange={setOpen}><SheetContent className="h-dvh max-h-none w-80">
      <SheetTitle>Campus Kiosk</SheetTitle><SheetDescription>Shop, track orders, and manage your account.</SheetDescription>
      <SheetClose asChild><Button variant="ghost" size="icon" className="absolute right-3 top-3" aria-label="Close navigation"><X /></Button></SheetClose>
      <nav aria-label="Mobile navigation" className="mt-6 flex flex-col gap-2">{navigation}</nav>
    </SheetContent></Sheet>
  </header>;
}
