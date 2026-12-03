import { useState, useRef, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Bell, Check, Trash2, Camera, AlertCircle } from 'lucide-react';
import { useNotification } from '../../context/NotificationContext';

export default function NotificationBell() {
  const { notifications, unreadCount, markAllAsRead, clearNotifications } = useNotification();
  const [isOpen, setIsOpen] = useState(false);
  const triggerRef = useRef(null);
  const dropdownRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (
        triggerRef.current?.contains(e.target) ||
        dropdownRef.current?.contains(e.target)
      ) {
        return;
      }
      setIsOpen(false);
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [isOpen]);

  return (
    <div className="relative" ref={triggerRef}>
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="relative p-2 rounded-full text-[#172B46] bg-[#EAF3FF] hover:bg-[#D6E6FF] transition-colors cursor-pointer"
        aria-label="View notifications"
      >
        <Bell className="w-4 h-4" />
        {unreadCount > 0 && (
          <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-[#1769D2] text-white text-[10px] font-bold flex items-center justify-center">
            {unreadCount}
          </span>
        )}
      </button>

      {isOpen &&
        createPortal(
          <div
            ref={dropdownRef}
            className="fixed top-16 right-4 w-[calc(100vw-2rem)] max-w-sm rounded-3xl bg-white border border-[#D6E6FF] shadow-2xl p-4 z-[85] text-[#172B46] animate-scale-in"
          >
            <div className="flex items-center justify-between pb-3 border-b border-[#D6E6FF] mb-3">
              <div className="flex items-center gap-2">
                <h4 className="font-bold text-sm text-[#172B46]">Notifications</h4>
                {unreadCount > 0 && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#1769D2] text-white">
                    {unreadCount} new
                  </span>
                )}
              </div>
            <div className="flex items-center gap-1">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={markAllAsRead}
                  className="p-1.5 rounded-lg text-xs text-[#71717A] hover:text-[#172B46] hover:bg-[#F3F4F6] cursor-pointer"
                  title="Mark all as read"
                >
                  <Check className="w-3.5 h-3.5" />
                </button>
              )}
              {notifications.length > 0 && (
                <button
                  type="button"
                  onClick={clearNotifications}
                  className="p-1.5 rounded-lg text-xs text-red-600 hover:bg-red-50 cursor-pointer"
                  title="Clear all"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          <div className="space-y-2 max-h-72 overflow-y-auto">
            {notifications.length === 0 ? (
              <p className="text-xs text-[#71717A] text-center py-6">
                No notifications right now.
              </p>
            ) : (
              notifications.map((n) => (
                <div
                  key={n.id}
                  className={`p-3 rounded-xl border text-xs transition-colors flex items-start gap-2.5 ${
                    n.read
                      ? 'bg-white border-[#E5E7EB] text-[#71717A]'
                      : 'bg-[#F6F6F6] border-[#D4D4D8] text-[#172B46]'
                  }`}
                >
                  <div className="mt-0.5">
                    {n.type === 'warning' ? (
                      <AlertCircle className="w-4 h-4 text-yellow-600" />
                    ) : (
                      <Camera className="w-4 h-4 text-[#172B46]" />
                    )}
                  </div>
                  <div className="flex-1">
                    <p className="font-semibold text-[#172B46]">{n.title}</p>
                    <p className="text-[11px] text-[#52525B] mt-0.5">{n.message}</p>
                    <span className="text-[10px] text-[#71717A] mt-1 block">
                      {n.time}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
          </div>,
          document.body
        )}
    </div>
  );
}
