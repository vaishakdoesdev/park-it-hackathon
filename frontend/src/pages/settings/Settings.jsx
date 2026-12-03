import { useState } from 'react';
import AppearanceSettings from './AppearanceSettings';
import NotificationSettings from './NotificationSettings';
import PrivacySettings from './PrivacySettings';
import { useAuth, FIVE_DEMO_DRIVERS } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import { Palette, Bell, Shield, Info, Database, RotateCcw, CheckCircle2, Download, WifiOff } from 'lucide-react';
import { APP_NAME, APP_TAGLINE, APP_IDENTIFIER } from '../../utils/constants';
import Button from '../../components/common/Button';

export default function Settings() {
  const { isSampleMode, sampleProfile, loadSampleProfile, resetSampleMode } = useAuth();
  const { isInstalled, canInstall, promptInstall, isOnline } = usePwa();
  const [activeTab, setActiveTab] = useState('appearance');
  const [selectedDemoId, setSelectedDemoId] = useState(FIVE_DEMO_DRIVERS[0].id);
  const [sampleLoadedNotice, setSampleLoadedNotice] = useState(false);

  const tabs = [
    { id: 'appearance', label: 'Appearance', icon: Palette },
    { id: 'notifications', label: 'Notifications', icon: Bell },
    { id: 'privacy', label: 'Security & Privacy', icon: Shield },
    { id: 'sample', label: 'Sample Data', icon: Database },
    { id: 'info', label: 'About PARKit', icon: Info },
  ];

  const handleConfirmSampleData = () => {
    loadSampleProfile(selectedDemoId);
    setSampleLoadedNotice(true);
    setTimeout(() => setSampleLoadedNotice(false), 3000);
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-fade-in">
      <div>
        <h2 className="text-2xl font-extrabold text-[#172B46]">Settings</h2>
        <p className="text-xs text-[#71717A] mt-0.5">
          Manage theme, notifications, privacy, and prototype testing profiles.
        </p>
      </div>

      <div className="flex flex-col md:flex-row gap-6 items-start">
        <div className="w-full md:w-56 shrink-0 bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-2 space-y-1">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold transition-all cursor-pointer text-left ${
                  isActive
                    ? 'bg-[#1769D2] text-white'
                    : 'text-[#52525B] hover:text-[#172B46] hover:bg-[#F3F4F6]'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div className="flex-1 w-full bg-white rounded-2xl border border-[#E5E7EB] shadow-xs p-6">
          {activeTab === 'appearance' && <AppearanceSettings />}
          {activeTab === 'notifications' && <NotificationSettings />}
          {activeTab === 'privacy' && <PrivacySettings />}

          {activeTab === 'sample' && (
            <div className="space-y-5 text-xs">
              <div>
                <h3 className="text-base font-bold text-[#172B46]">
                  Sample Data &amp; Testing Profiles
                </h3>
                <p className="text-[#71717A] mt-0.5">
                  Load one of five Mysore demo driver profiles to preview hubs, sessions, and receipts.
                </p>
              </div>

              {isSampleMode ? (
                <div className="p-4 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                    <div>
                      <strong className="text-[#172B46] block">Sample Mode Active</strong>
                      <span className="text-[#71717A] text-[11px]">
                        {sampleProfile?.name} ({sampleProfile?.location?.locality || 'Mysore'})
                      </span>
                    </div>
                  </div>
                  <Button variant="outline" size="sm" icon={RotateCcw} onClick={resetSampleMode}>
                    Reset
                  </Button>
                </div>
              ) : (
                <div className="p-3.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] text-[#52525B] flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>Clean mode active (no sample data loaded).</span>
                </div>
              )}

              {sampleLoadedNotice && (
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>Sample profile loaded!</span>
                </div>
              )}

              <div className="space-y-2.5">
                <label className="block font-semibold text-[#172B46] text-xs">
                  Choose a Demo Driver Profile
                </label>
                <div className="grid grid-cols-1 gap-2">
                  {FIVE_DEMO_DRIVERS.map((d) => {
                    const isSelected = selectedDemoId === d.id;
                    return (
                      <div
                        key={d.id}
                        onClick={() => setSelectedDemoId(d.id)}
                        className={`p-3.5 rounded-xl border transition-all cursor-pointer flex items-center justify-between ${
                          isSelected
                            ? 'border-black bg-[#F6F6F6] ring-1 ring-black'
                            : 'border-[#E5E7EB] hover:border-[#D4D4D8] bg-white'
                        }`}
                      >
                        <div className="flex items-center gap-3">
                          <img
                            src={d.avatar}
                            alt={d.name}
                            className="w-10 h-10 rounded-full object-cover border border-[#E5E7EB]"
                          />
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-sm text-[#172B46]">{d.name}</span>
                              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white text-[#52525B] border border-[#E5E7EB]">
                                {d.location?.locality || 'Mysore'}
                              </span>
                            </div>
                            <span className="text-xs text-[#71717A] block mt-0.5">
                              {d.email}
                            </span>
                          </div>
                        </div>

                        <input
                          type="radio"
                          name="selectedDemo"
                          checked={isSelected}
                          onChange={() => setSelectedDemoId(d.id)}
                          className="w-4 h-4 accent-black"
                        />
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="pt-2 flex items-center justify-between border-t border-[#E5E7EB]">
                {isSampleMode && (
                  <button
                    type="button"
                    onClick={resetSampleMode}
                    className="text-xs font-semibold text-red-600 hover:underline cursor-pointer"
                  >
                    Restore Clean Mode
                  </button>
                )}
                <div className="ml-auto">
                  <Button variant="primary" size="md" onClick={handleConfirmSampleData}>
                    Load Selected Profile
                  </Button>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'info' && (
            <div className="space-y-4 text-xs">
              <div>
                <h3 className="text-base font-bold text-[#172B46]">About PARKit</h3>
                <p className="text-[#71717A] mt-0.5">Platform specifications &amp; architecture.</p>
              </div>

              <div className="p-4 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] space-y-2.5">
                <div className="flex justify-between">
                  <span className="text-[#71717A]">Application</span>
                  <strong className="text-[#172B46]">{APP_NAME}</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#71717A]">Tagline</span>
                  <strong className="text-[#172B46]">{APP_TAGLINE}</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#71717A]">Identifier</span>
                  <strong className="font-mono text-[#172B46]">{APP_IDENTIFIER}</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#71717A]">Operating City</span>
                  <strong className="text-[#172B46]">Mysore (Mysuru), Karnataka</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#71717A]">Currency</span>
                  <strong className="text-[#172B46]">Indian Rupee (INR – ₹)</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#71717A]">Connection Status</span>
                  <strong className="text-[#172B46] inline-flex items-center gap-1">
                    {!isOnline && <WifiOff className="w-3 h-3 text-amber-600" />}
                    {isOnline ? 'Online' : 'Offline (Saved history viewable)'}
                  </strong>
                </div>
              </div>

              <div className="p-4 rounded-xl bg-white border border-[#E5E7EB] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h4 className="font-bold text-[#172B46]">Install {APP_NAME} PWA</h4>
                  <p className="text-[#71717A] mt-0.5">
                    {isInstalled
                      ? `${APP_NAME} is running as an installed app.`
                      : 'Install on your device for home-screen access and offline viewing of saved bookings.'}
                  </p>
                </div>
                {!isInstalled && (
                  <Button type="button" variant="primary" size="sm" icon={Download} onClick={promptInstall}>
                    {canInstall ? 'Install App' : 'Install Guide'}
                  </Button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
