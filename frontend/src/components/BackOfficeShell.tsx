import { useState, type ReactNode } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { ChevronRight, LogOut, Menu, X, type LucideIcon } from 'lucide-react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Sheet, SheetContent, SheetTitle, SheetDescription, SheetClose } from './ui/sheet';
import { cn } from '../lib/utils';

export interface NavigationItem { label: string; to: string; icon: LucideIcon; exact?: boolean }
interface Props {
  title: string;
  name?: string;
  groups: { label: string; items: NavigationItem[] }[];
  selector?: ReactNode;
  action?: ReactNode;
  onLogout: () => void;
}

export default function BackOfficeShell({ title, name, groups, selector, action, onLogout }: Props) {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const active = (item: NavigationItem) => item.exact ? pathname.replace(/\/$/, '') === item.to : pathname === item.to || pathname.startsWith(item.to + '/');
  const current = groups.flatMap(group => group.items).find(active)?.label || 'Workspace';

  const navigation = (
    <div className="flex h-full min-h-0 flex-col bg-card">
      {/* Brand */}
      <Link to="/" className="flex h-[60px] shrink-0 items-center gap-3 border-b border-border px-5">
        <img
          src="https://students.rajalakshmi.org/images/rec_logo.png"
          alt="REC KIOSK Logo"
          className="h-8 w-auto object-contain"
        />
        <div className="flex flex-col">
          <span className="text-sm font-semibold tracking-tight text-foreground">REC Kiosk</span>
          <span className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider">Back Office</span>
        </div>
      </Link>

      {/* Workspace selector */}
      {selector && <div className="border-b border-border p-4">{selector}</div>}

      {/* Navigation */}
      <nav aria-label={title + ' navigation'} className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
        {groups.map(group => (
          <div key={group.label}>
            <p className="mb-2 px-3 text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map(item => (
                <Button
                  key={item.to}
                  asChild
                  variant="ghost"
                  className={cn(
                    'h-9 w-full justify-start gap-3 rounded-lg px-3 text-sm font-normal text-muted-foreground transition-all duration-150',
                    active(item) && 'bg-primary/5 font-medium text-primary'
                  )}
                >
                  <Link
                    to={item.to}
                    aria-current={active(item) ? 'page' : undefined}
                    onClick={() => setOpen(false)}
                  >
                    <item.icon size={16} className={cn('shrink-0', active(item) ? 'text-primary' : 'text-muted-foreground')} />
                    {item.label}
                  </Link>
                </Button>
              ))}
            </div>
          </div>
        ))}
      </nav>

      {/* User section */}
      <div className="space-y-3 border-t border-border p-4">
        <div className="flex items-center gap-3 px-1">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm font-semibold text-primary">
            {(name || 'A').slice(0, 1).toUpperCase()}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-foreground">{name || 'Administrator'}</p>
            <p className="text-xs text-muted-foreground">{title}</p>
          </div>
        </div>
        <Button
          variant="outline"
          size="sm"
          className="w-full justify-start gap-2 rounded-lg text-muted-foreground hover:text-foreground"
          onClick={onLogout}
        >
          <LogOut size={14} />
          Sign out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="backoffice min-h-screen bg-muted/40">
      {/* Skip link */}
      <a
        href="#workspace-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:rounded-md focus:bg-background focus:p-3"
      >
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[260px] border-r border-border bg-card lg:block">
        {navigation}
      </aside>

      {/* Mobile sidebar */}
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" className="h-dvh max-h-none w-[280px] p-0">
          <SheetTitle className="sr-only">{title} navigation</SheetTitle>
          <SheetDescription className="sr-only">Choose a page in your workspace.</SheetDescription>
          <SheetClose asChild>
            <Button variant="ghost" size="icon" aria-label="Close navigation" className="absolute right-2 top-3 z-10">
              <X size={16} />
            </Button>
          </SheetClose>
          {navigation}
        </SheetContent>
      </Sheet>

      {/* Main content */}
      <div className="min-w-0 lg:pl-[260px]">
        {/* Top header bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-border bg-card/95 backdrop-blur-sm px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden shrink-0 h-8 w-8"
              aria-label="Open navigation"
              onClick={() => setOpen(true)}
            >
              <Menu size={18} />
            </Button>
            <span className="hidden text-sm text-muted-foreground sm:inline">{title}</span>
            <ChevronRight className="hidden size-3.5 text-muted-foreground/60 sm:block" />
            <span className="truncate text-sm font-medium text-foreground">{current}</span>
          </div>
          <div className="flex items-center gap-2">
            {action || (
              <Badge variant="outline" className="shrink-0 font-normal text-xs text-muted-foreground">
                Workspace
              </Badge>
            )}
          </div>
        </header>

        {/* Page content */}
        <main id="workspace-content" className="mx-auto w-full max-w-[1400px] min-w-0 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
