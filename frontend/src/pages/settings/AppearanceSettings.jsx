import { useState, useEffect } from 'react';
import { useTheme } from '../../context/ThemeContext';
import { useNotification } from '../../context/NotificationContext';
import Button from '../../components/common/Button';
import { Sun, Moon, Laptop, Check, RotateCcw } from 'lucide-react';

export default function AppearanceSettings() {
  const { theme, setTheme, resolvedTheme } = useTheme();
  const { addToast } = useNotification();

  const [stagedTheme, setStagedTheme] = useState(theme);
  const [isSaved, setIsSaved] = useState(false);

  useEffect(() => {
    setStagedTheme(theme);
  }, [theme]);

  const themes = [
    {
      id: 'light',
      label: 'Light',
      badge: 'Default',
      description: 'Crisp white cards, neutral grey surfaces, and high-contrast black controls.',
      icon: Sun,
    },
    {
      id: 'dark',
      label: 'Dark',
      badge: 'Night',
      description: 'Deep monochrome dark surfaces optimized for low-light driving.',
      icon: Moon,
    },
    {
      id: 'system',
      label: 'System',
      badge: 'Auto',
      description: 'Matches your operating system light or dark appearance automatically.',
      icon: Laptop,
    },
  ];

  const handleSelect = (selectedId) => {
    setStagedTheme(selectedId);
    setTheme(selectedId);
    setIsSaved(false);
  };

  const handleApplySave = () => {
    setTheme(stagedTheme);
    localStorage.setItem('parkit_theme', stagedTheme);
    setIsSaved(true);
    addToast(`${stagedTheme.charAt(0).toUpperCase() + stagedTheme.slice(1)} theme saved.`, 'success');
    setTimeout(() => setIsSaved(false), 3000);
  };

  const handleCancelReset = () => {
    const saved = localStorage.getItem('parkit_theme') || 'light';
    setStagedTheme(saved);
    setTheme(saved);
    addToast('Reverted to saved theme', 'info');
  };

  const hasUnsavedChanges = stagedTheme !== (localStorage.getItem('parkit_theme') || 'light');

  return (
    <div className="space-y-5 animate-fade-in">
      <div>
        <h3 className="text-base font-bold text-[#172B46]">Appearance</h3>
        <p className="text-xs text-[#71717A] mt-0.5">
          Choose your preferred interface theme. Changes preview immediately.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
        {themes.map((t) => {
          const Icon = t.icon;
          const isSelected = stagedTheme === t.id;
          return (
            <div
              key={t.id}
              onClick={() => handleSelect(t.id)}
              className={`p-4 rounded-2xl border text-left flex flex-col justify-between gap-3 transition-all cursor-pointer ${
                isSelected
                  ? 'border-black bg-[#F6F6F6] ring-1 ring-black'
                  : 'border-[#E5E7EB] bg-white hover:border-[#D4D4D8]'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className={`p-2 rounded-xl ${isSelected ? 'bg-[#1769D2] text-white' : 'bg-[#F3F4F6] text-[#172B46]'}`}>
                  <Icon className="w-4 h-4" />
                </div>
                {isSelected && (
                  <span className="p-1 rounded-full bg-[#1769D2] text-white">
                    <Check className="w-3 h-3" />
                  </span>
                )}
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-sm text-[#172B46]">{t.label}</h4>
                  <span className="text-[10px] font-semibold uppercase text-[#71717A]">
                    {t.badge}
                  </span>
                </div>
                <p className="text-[11px] text-[#71717A] mt-1 leading-snug">
                  {t.description}
                </p>
              </div>
            </div>
          );
        })}
      </div>

      <div className="p-3.5 rounded-xl bg-[#F6F6F6] border border-[#E5E7EB] text-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-[#71717A]">
          <span>Active:</span>
          <strong className="text-[#172B46] font-mono uppercase">{resolvedTheme}</strong>
        </div>

        <div className="flex items-center gap-2 self-stretch sm:self-auto">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleCancelReset}
            disabled={!hasUnsavedChanges}
            icon={RotateCcw}
          >
            Reset
          </Button>
          <Button type="button" variant="primary" size="sm" onClick={handleApplySave} icon={Check}>
            Save Theme
          </Button>
        </div>
      </div>

      {isSaved && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold flex items-center gap-2 animate-fade-in">
          <Check className="w-4 h-4 text-emerald-600" />
          <span>Theme saved for future sessions.</span>
        </div>
      )}
    </div>
  );
}
