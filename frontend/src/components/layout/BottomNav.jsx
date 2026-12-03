import { NavLink } from 'react-router-dom';
import { Home, Map, QrCode, Ticket, User } from 'lucide-react';

export default function BottomNav() {
  const navItems = [
    { to: '/home', label: 'Home', icon: Home },
    { to: '/explore', label: 'Map', icon: Map },
    { to: '/scan', label: 'Scan', icon: QrCode, prominent: true },
    { to: '/parking-history', label: 'Bookings', icon: Ticket },
    { to: '/profile', label: 'Profile', icon: User },
  ];

  return (
    <nav
      aria-label="Primary Bottom Navigation"
      className="fixed bottom-0 inset-x-0 z-30 bg-white/95 backdrop-blur-md border-t border-[#D6E6FF] px-3 py-2 md:hidden"
    >
      <div className="max-w-lg mx-auto grid grid-cols-5 items-center gap-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          if (item.prominent) {
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center py-1.5 px-2 rounded-full transition-all shadow-sm ${
                    isActive
                      ? 'bg-[#1456A0] text-white'
                      : 'bg-[#1769D2] text-white hover:bg-[#1456A0]'
                  }`
                }
              >
                <Icon className="w-5 h-5 stroke-[2.25]" />
                <span className="text-[10px] font-bold mt-0.5 leading-none">{item.label}</span>
              </NavLink>
            );
          }

          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center py-1.5 px-1.5 rounded-2xl transition-colors ${
                  isActive
                    ? 'text-[#1769D2] bg-[#EAF3FF] font-extrabold'
                    : 'text-[#526580] hover:text-[#172B46] font-semibold'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span className="text-[10px] mt-0.5 leading-none">{item.label}</span>
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}
