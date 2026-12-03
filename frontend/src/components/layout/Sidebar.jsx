import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Compass,
  QrCode,
  Clock,
  CreditCard,
  Settings,
  HelpCircle,
  LogOut,
  X,
  ChevronLeft,
  ChevronRight,
  MapPin,
  Download,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import { LOGO_PATH } from '../../utils/constants';

export default function Sidebar({
  isOpen,
  onClose,
  isCollapsed,
  onToggleCollapse,
}) {
  const { currentLocation, logout } = useAuth();
  const { isInstalled, canInstall, promptInstall } = usePwa();

  const sidebarLinks = [
    { to: '/home', label: 'Home', icon: LayoutDashboard },
    { to: '/explore', label: 'Explore Parking', icon: Compass },
    { to: '/scan', label: 'Scan Location QR', icon: QrCode },
    { to: '/parking-history', label: 'My Orders & History', icon: Clock },
    { to: '/payments', label: 'Payments', icon: CreditCard },
    { to: '/settings', label: 'Settings', icon: Settings },
    { to: '/support', label: 'Help & Support', icon: HelpCircle },
  ];

  return (
    <>
      {isOpen && (
        <div
          className="fixed inset-0 z-[90] bg-[#172B46]/40 backdrop-blur-xs md:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed md:sticky top-0 inset-y-0 left-0 ${
          isOpen ? 'z-[100]' : 'z-30'
        } bg-white border-r border-[#D6E6FF] text-[#172B46] flex flex-col justify-between transition-all duration-200 ${
          isCollapsed ? 'md:w-[76px]' : 'md:w-64'
        } ${
          isOpen ? 'translate-x-0 w-72 shadow-2xl' : '-translate-x-full md:translate-x-0'
        }`}
      >
        <div>
          {/* Header */}
          <div className="h-16 px-4 border-b border-[#D6E6FF] flex items-center justify-between">
            <div className="flex items-center gap-3 overflow-hidden">
              <div className="w-9 h-9 flex items-center justify-center rounded-xl bg-[#EAF3FF] border border-[#D6E6FF] p-1 overflow-hidden shrink-0">
                <img
                  src={LOGO_PATH}
                  alt="PRAKit Logo"
                  className="w-full h-full object-contain"
                />
              </div>
              {!isCollapsed && (
                <div className="truncate">
                  <h1 className="text-base font-extrabold tracking-tight text-[#172B46] leading-none truncate">
                    PRAKit
                  </h1>
                  <p className="text-[10px] text-[#526580] font-medium mt-1 truncate">
                    Driver App
                  </p>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={onClose}
              className="md:hidden p-1.5 rounded-full text-[#71717A] hover:text-[#09090B] hover:bg-[#F3F4F6] cursor-pointer"
              aria-label="Close sidebar"
            >
              <X className="w-5 h-5" />
            </button>

            <button
              type="button"
              onClick={onToggleCollapse}
              className="hidden md:flex p-1.5 rounded-lg text-[#71717A] hover:text-[#09090B] hover:bg-[#F3F4F6] cursor-pointer"
              title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
            </button>
          </div>

          {/* Operating City Chip */}
          {!isCollapsed && (
            <div className="mx-3 mt-3 px-3 py-2.5 rounded-xl bg-[#EAF3FF] border border-[#D6E6FF] flex items-center gap-2.5 text-xs">
              <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0" />
              <div className="truncate">
                <span className="text-[10px] text-[#526580] font-medium block leading-none">
                  Operating Area
                </span>
                <span className="font-semibold text-[#172B46] truncate text-xs block mt-0.5">
                  {currentLocation?.locality ? `${currentLocation.locality}, ` : ''}
                  {currentLocation?.district || 'Mysore (Mysuru)'}
                </span>
              </div>
            </div>
          )}

          {/* Navigation Links */}
          <nav className="p-3 space-y-1 overflow-y-auto">
            {sidebarLinks.map((link) => {
              const Icon = link.icon;
              return (
                <NavLink
                  key={link.to}
                  to={link.to}
                  onClick={() => onClose && onClose()}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium transition-all ${
                      isActive
                        ? 'bg-[#1769D2] text-white font-semibold shadow-xs'
                        : 'text-[#526580] hover:text-[#172B46] hover:bg-[#EAF3FF]'
                    } ${isCollapsed ? 'justify-center px-2' : ''}`
                  }
                  title={isCollapsed ? link.label : undefined}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  {!isCollapsed && <span className="truncate">{link.label}</span>}
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* Footer Install & Logout */}
        <div className="p-3 border-t border-[#D6E6FF] space-y-1.5">
          {!isInstalled && (
            <button
              type="button"
              onClick={() => {
                if (onClose) onClose();
                promptInstall();
              }}
              className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold text-[#172B46] bg-[#EAF3FF] hover:bg-[#D6E6FF] transition-colors cursor-pointer ${
                isCollapsed ? 'justify-center px-2' : ''
              }`}
              title={canInstall ? 'Install PRAKit App' : 'How to Install PRAKit App'}
            >
              <Download className="w-4 h-4 shrink-0" />
              {!isCollapsed && <span>{canInstall ? 'Install App' : 'Install Instructions'}</span>}
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              if (onClose) onClose();
              logout();
            }}
            className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold text-red-600 hover:bg-red-50 transition-colors cursor-pointer ${
              isCollapsed ? 'justify-center px-2' : ''
            }`}
            title="Log Out"
          >
            <LogOut className="w-4 h-4 shrink-0" />
            {!isCollapsed && <span>Log out</span>}
          </button>
        </div>
      </aside>
    </>
  );
}
