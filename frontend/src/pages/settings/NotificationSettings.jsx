import { useState } from 'react';
import { useNotification } from '../../context/NotificationContext';
import Button from '../../components/common/Button';
import { Check, BellRing } from 'lucide-react';

const NOTIF_SETTINGS_KEY = 'parkit_notification_settings';

const DEFAULT_SETTINGS = {
  parkingUpdates: true,
  cameraAlerts: true,
  paymentReceipts: true,
  staleDataWarnings: true,
};

export default function NotificationSettings() {
  const { addToast, permission, requestBrowserPermission } = useNotification();

  const [settings, setSettings] = useState(() => {
    try {
      const saved = localStorage.getItem(NOTIF_SETTINGS_KEY);
      return saved ? { ...DEFAULT_SETTINGS, ...JSON.parse(saved) } : DEFAULT_SETTINGS;
    } catch {
      return DEFAULT_SETTINGS;
    }
  });

  const [savedNotice, setSavedNotice] = useState(false);

  const toggle = (key) => {
    setSettings((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      localStorage.setItem(NOTIF_SETTINGS_KEY, JSON.stringify(next));
      return next;
    });
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 3000);
    addToast('Notification preferences updated', 'info');
  };

  const handleSaveAll = () => {
    localStorage.setItem(NOTIF_SETTINGS_KEY, JSON.stringify(settings));
    setSavedNotice(true);
    addToast('Notification preferences saved', 'success');
    setTimeout(() => setSavedNotice(false), 3000);
  };

  const items = [
    {
      key: 'parkingUpdates',
      title: 'Parking Availability Updates',
      desc: 'Alerts when nearby spots in Mysore change to Available.',
    },
    {
      key: 'cameraAlerts',
      title: 'Camera & Vision Alerts',
      desc: 'Notify when an overhead camera detects an occupancy change.',
    },
    {
      key: 'paymentReceipts',
      title: 'Payment & Receipt Confirmations',
      desc: 'Instant confirmation on completed INR checkouts.',
    },
    {
      key: 'staleDataWarnings',
      title: 'Stale Feed Warnings',
      desc: 'Warn when camera feeds have not refreshed for >90 seconds.',
    },
  ];

  return (
    <div className="space-y-4 animate-fade-in">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-bold text-[#172B46]">Notification Preferences</h3>
          <p className="text-xs text-[#71717A] mt-0.5">
            Choose which alerts appear in your notification feed.
          </p>
        </div>

        <Button type="button" variant="primary" size="sm" onClick={handleSaveAll} icon={Check}>
          Save
        </Button>
      </div>

      {savedNotice && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold flex items-center gap-2">
          <Check className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>Preferences saved.</span>
        </div>
      )}

      {/* Browser / OS Notification Permission (Explicit User Action Only) */}
      <div className="p-4 rounded-xl bg-white border border-[#E5E7EB] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h5 className="font-semibold text-xs text-[#172B46] flex items-center gap-1.5">
            <BellRing className="w-4 h-4" />
            <span>Device Notification Alerts</span>
          </h5>
          <p className="text-[11px] text-[#71717A] mt-0.5">
            Receive booking confirmation, payment result, and 10-minute expiry alerts while PRAKit is running.
            Status:{' '}
            <strong className="text-[#172B46]">
              {permission === 'granted'
                ? 'Enabled'
                : permission === 'denied'
                ? 'Blocked in browser settings'
                : permission === 'unsupported'
                ? 'Unsupported in this browser'
                : 'Not enabled'}
            </strong>
          </p>
        </div>
        {permission === 'default' && (
          <Button type="button" variant="primary" size="sm" onClick={requestBrowserPermission}>
            Enable Browser Notifications
          </Button>
        )}
      </div>

      <div className="space-y-2.5">
        {items.map((it) => (
          <div
            key={it.key}
            className="p-4 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] flex items-center justify-between gap-4"
          >
            <div>
              <h5 className="font-semibold text-xs text-[#172B46]">{it.title}</h5>
              <p className="text-[11px] text-[#71717A] mt-0.5">{it.desc}</p>
            </div>

            <label className="relative inline-flex items-center cursor-pointer shrink-0">
              <input
                type="checkbox"
                checked={settings[it.key]}
                onChange={() => toggle(it.key)}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-zinc-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[#1769D2]" />
            </label>
          </div>
        ))}
      </div>
    </div>
  );
}
