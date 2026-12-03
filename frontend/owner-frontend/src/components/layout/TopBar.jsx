import React, { useState, useRef, useEffect } from 'react';
import { Bell, Moon, Sun, ChevronDown } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

export default function TopBar({ pageTitle, onJumpToReview }) {
  const {
    owner,
    facilities,
    activeFacility,
    activeFacilityId,
    setActiveFacilityId,
    stats,
    wsStatus,
    notifications,
    markNotificationsRead,
    darkMode,
    setDarkMode,
  } = useOwner();

  const [bellOpen, setBellOpen] = useState(false);
  const bellRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (bellRef.current && !bellRef.current.contains(e.target)) {
        setBellOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const unreadCount = notifications.filter((n) => !n.read).length;
  const hasReviewAlert = stats.needsReview > 0 || unreadCount > 0;
  const initials = (owner?.name || 'O')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <header className="h-16 bg-white dark:bg-darkCard border-b border-borderLight dark:border-darkBorder px-4 sm:px-6 lg:px-8 flex items-center justify-between sticky top-0 z-20">
      {/* Left: Page title & facility name */}
      <div className="flex items-center gap-3 min-w-0">
        <h1 className="font-heading font-extrabold text-[22px] sm:text-[28px] leading-[34px] text-midnight dark:text-white truncate">
          {pageTitle}
        </h1>
        <span className="text-textFaint dark:text-darkTextFaint text-lg select-none">·</span>

        {facilities.length > 1 ? (
          <div className="relative flex items-center">
            <select
              aria-label="Select parking facility"
              value={activeFacilityId}
              onChange={(e) => setActiveFacilityId(e.target.value)}
              className="appearance-none bg-soft dark:bg-darkSoft text-midnight dark:text-white text-sm font-semibold pl-3 pr-8 py-1.5 rounded-full border border-borderLight dark:border-darkBorder cursor-pointer"
            >
              {facilities.map((f) => {
                const fid = f.id || f.lot_id;
                return (
                  <option key={fid} value={fid}>
                    {f.name}
                  </option>
                );
              })}
            </select>
            <ChevronDown className="h-4 w-4 text-textSoft pointer-events-none absolute right-2.5" />
          </div>
        ) : (
          <span className="text-sm sm:text-base font-medium text-textSoft dark:text-darkTextSoft truncate">
            {activeFacility?.name || 'Parking Facility'}
          </span>
        )}
      </div>

      {/* Right: Live pill, notification bell, theme toggle, owner avatar */}
      <div className="flex items-center gap-2 sm:gap-3 shrink-0">
        {/* Live pill */}
        <div
          className={`hidden sm:inline-flex items-center gap-1.5 px-3 h-7 rounded-full text-xs font-semibold ${
            wsStatus === 'connected'
              ? 'bg-success-fill text-success dark:bg-success/20'
              : 'bg-warning-fill text-warning dark:bg-warning/20'
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full ${
              wsStatus === 'connected' ? 'bg-success animate-pulse' : 'bg-warning'
            }`}
          />
          <span>{wsStatus === 'connected' ? 'Live' : 'Reconnecting'}</span>
        </div>

        {/* Notification Bell */}
        <div className="relative" ref={bellRef}>
          <button
            type="button"
            onClick={() => {
              setBellOpen((o) => !o);
              if (!bellOpen) markNotificationsRead();
            }}
            aria-label="Notifications"
            className="relative h-10 w-10 rounded-full flex items-center justify-center text-midnight dark:text-white hover:bg-mist dark:hover:bg-darkSoft transition-colors duration-150"
          >
            <Bell className="h-5 w-5" strokeWidth={2} />
            {hasReviewAlert && (
              <span
                aria-label="Action needed"
                className="absolute top-2 right-2 h-2.5 w-2.5 rounded-full bg-warning ring-2 ring-white dark:ring-darkCard"
              />
            )}
          </button>

          {bellOpen && (
            <div className="absolute right-0 mt-2 w-80 bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card shadow-panel p-4 z-50">
              <div className="flex items-center justify-between mb-3">
                <span className="font-heading font-semibold text-sm text-midnight dark:text-white">
                  Notifications
                </span>
                {stats.needsReview > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setBellOpen(false);
                      onJumpToReview?.();
                    }}
                    className="text-xs font-semibold text-signal hover:underline"
                  >
                    {stats.needsReview} awaiting review
                  </button>
                )}
              </div>
              {notifications.length === 0 ? (
                <p className="text-xs text-textSoft dark:text-darkTextSoft py-4 text-center">
                  No new alerts right now.
                </p>
              ) : (
                <ul className="space-y-2 max-h-64 overflow-y-auto">
                  {notifications.slice(0, 8).map((n) => (
                    <li
                      key={n.id}
                      className="p-2.5 rounded-lg bg-paper dark:bg-darkSoft border border-borderLight/60 dark:border-darkBorder text-xs"
                    >
                      <p className="font-semibold text-midnight dark:text-white">{n.title}</p>
                      <p className="text-textSoft dark:text-darkTextSoft mt-0.5">{n.detail}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* Light / Dark Mode Toggle */}
        <button
          type="button"
          onClick={() => setDarkMode((d) => !d)}
          aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
          className="h-10 w-10 rounded-full flex items-center justify-center text-textSoft dark:text-darkTextSoft hover:bg-mist dark:hover:bg-darkSoft transition-colors duration-150"
        >
          {darkMode ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </button>

        {/* Owner Avatar */}
        <div
          title={owner?.name || 'Owner'}
          className="h-9 w-9 rounded-full bg-navy text-white font-heading font-bold text-xs flex items-center justify-center shrink-0"
        >
          {initials}
        </div>
      </div>
    </header>
  );
}
