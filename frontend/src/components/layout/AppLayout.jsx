import { useState, useEffect } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import Topbar from './Topbar';
import BottomNav from './BottomNav';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import { useNotification } from '../../context/NotificationContext';
import { sessionService } from '../../services/sessionService';
import { RotateCcw, WifiOff } from 'lucide-react';

export default function AppLayout({ children }) {
  const { isSampleMode, sampleProfile, resetSampleMode, isAuthenticated } = useAuth();
  const { isOnline } = usePwa();
  const { scheduleExpiryReminder } = useNotification();
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [desktopCollapsed, setDesktopCollapsed] = useState(false);

  useEffect(() => {
    if (!isAuthenticated) return;
    sessionService
      .getUserSessions()
      .then((res) => {
        (res?.data || []).forEach((s) => {
          if (s.status === 'ACTIVE' && s.endTime) {
            scheduleExpiryReminder(s);
          }
        });
      })
      .catch(() => {});
  }, [isAuthenticated, isSampleMode, scheduleExpiryReminder]);

  return (
    <div className="flex min-h-screen bg-[#F5F9FF] text-[#172B46] transition-colors">
      <Sidebar
        isOpen={mobileSidebarOpen}
        onClose={() => setMobileSidebarOpen(false)}
        isCollapsed={desktopCollapsed}
        onToggleCollapse={() => setDesktopCollapsed(!desktopCollapsed)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        {!isOnline && (
          <div className="bg-amber-500 text-white px-4 py-1.5 flex items-center justify-center gap-2 text-xs font-medium">
            <WifiOff className="w-3.5 h-3.5 shrink-0" />
            <span>
              You are offline. Saved bookings and history are viewable; booking, payment, and live availability need internet.
            </span>
          </div>
        )}

        {isSampleMode && (
          <div className="bg-[#EAF3FF] border-b border-[#D6E6FF] text-[#172B46] px-4 py-1.5 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 truncate">
              <span className="w-2 h-2 rounded-full bg-[#1769D2] shrink-0" />
              <span className="truncate text-[#526580]">
                Demo Mode: <strong className="text-[#172B46]">{sampleProfile?.name}</strong>
              </span>
            </div>
            <button
              type="button"
              onClick={resetSampleMode}
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#1769D2] hover:underline cursor-pointer shrink-0 ml-3"
              title="Reset to clean mode"
            >
              <RotateCcw className="w-3 h-3" />
              <span>Reset Clean Mode</span>
            </button>
          </div>
        )}

        <Topbar onToggleSidebar={() => setMobileSidebarOpen(!mobileSidebarOpen)} />

        <main className="flex-1 flex flex-col px-4 sm:px-6 lg:px-8 py-4 sm:py-6 pb-24 md:pb-6 max-w-7xl w-full mx-auto">
          {children || <Outlet />}
        </main>

        <BottomNav />
      </div>
    </div>
  );
}
