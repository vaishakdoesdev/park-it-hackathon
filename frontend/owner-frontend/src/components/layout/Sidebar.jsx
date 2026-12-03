import React from 'react';
import { Home, MapPin, ReceiptText, LogOut } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

const NAV_ITEMS = [
  { id: 'home', label: 'Home', icon: Home },
  { id: 'locations', label: 'Location Details', icon: MapPin },
  { id: 'history', label: 'Transaction History', icon: ReceiptText },
];

export default function Sidebar({ activePage, onNavigate }) {
  const { owner, logout, wsStatus } = useOwner();
  const isLive = wsStatus === 'connected';

  return (
    <>
      {/* Desktop & Tablet Fixed Left Sidebar */}
      <aside
        aria-label="Primary navigation"
        className="hidden md:flex md:flex-col md:w-20 lg:w-[240px] shrink-0 bg-navy text-white h-screen sticky top-0 select-none z-30"
      >
        {/* Top Brand Logo */}
        <div className="h-16 px-4 lg:px-6 flex items-center gap-3 border-b border-white/10">
          <div className="h-10 w-10 rounded-lg bg-paper flex items-center justify-center shrink-0 overflow-hidden">
            <img
              src="/parkit-logo.jpg"
              alt="PARKit logo"
              className="h-full w-full object-contain scale-[1.12]"
            />
          </div>
          <div className="hidden lg:block leading-tight">
            <span className="font-heading font-extrabold text-lg tracking-tight text-white">
              PARKit
            </span>
            <span className="block text-[11px] font-medium text-sky/80">
              Owner Portal
            </span>
          </div>
        </div>

        {/* Navigation Links (Home & Transaction History only) */}
        <nav className="flex-1 px-3 py-5 space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                aria-current={active ? 'page' : undefined}
                className={`w-full flex items-center justify-center lg:justify-start gap-3 px-3 lg:px-4 h-11 rounded-full text-[14px] font-medium transition-colors duration-150 ${
                  active
                    ? 'bg-sky text-navy font-semibold'
                    : 'text-white/85 hover:bg-white/10 hover:text-white'
                }`}
              >
                <Icon className="h-5 w-5 shrink-0" strokeWidth={2} />
                <span className="hidden lg:inline truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Bottom Live System Pill + Owner Profile + Log out */}
        <div className="px-3 lg:px-4 py-4 border-t border-white/10 space-y-3">
          <div
            className="flex items-center justify-center lg:justify-start gap-2 px-3 py-1.5 rounded-full bg-white/10 text-xs font-medium"
            title={isLive ? 'Live updates connected' : 'Reconnecting to live updates'}
          >
            <span
              className={`h-2 w-2 rounded-full shrink-0 ${
                isLive ? 'bg-success animate-pulse' : 'bg-warning'
              }`}
            />
            <span className="hidden lg:inline text-white/90">
              {isLive ? 'Live system' : 'Reconnecting'}
            </span>
          </div>

          <div className="hidden lg:block px-1">
            <p className="text-sm font-semibold text-white truncate">
              {owner?.name || 'Facility Owner'}
            </p>
            <p className="text-xs text-white/60 truncate">{owner?.email || ''}</p>
          </div>

          <button
            type="button"
            onClick={logout}
            className="w-full flex items-center justify-center lg:justify-start gap-2.5 px-3 py-2 rounded-button text-xs font-medium text-white/80 hover:text-white hover:bg-white/10 transition-colors duration-150"
          >
            <LogOut className="h-4 w-4 shrink-0" strokeWidth={2} />
            <span className="hidden lg:inline">Log out</span>
          </button>
        </div>
      </aside>

      {/* Mobile Top Menu (Fallback for < 768px) */}
      <div className="md:hidden bg-navy text-white px-4 py-2.5 flex items-center justify-between sticky top-0 z-30">
        <div className="flex items-center gap-2">
          <div className="h-7 w-7 rounded-md bg-paper flex items-center justify-center overflow-hidden">
            <img
              src="/parkit-logo.jpg"
              alt="PARKit"
              className="h-full w-full object-contain scale-[1.12]"
            />
          </div>
          <span className="font-heading font-extrabold text-base">PARKit</span>
        </div>
        <div className="flex items-center gap-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold ${
                  active ? 'bg-sky text-navy' : 'text-white/85 hover:bg-white/10'
                }`}
              >
                <Icon className="h-4 w-4" strokeWidth={2} />
                <span>{item.id === 'home' ? 'Home' : item.id === 'locations' ? 'Locations' : 'History'}</span>
              </button>
            );
          })}
          <button
            type="button"
            onClick={logout}
            aria-label="Log out"
            className="p-2 rounded-full text-white/80 hover:bg-white/10"
          >
            <LogOut className="h-4 w-4" strokeWidth={2} />
          </button>
        </div>
      </div>
    </>
  );
}
