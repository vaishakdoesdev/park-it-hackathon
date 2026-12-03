import { useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import DemoProfileSelectorModal from './DemoProfileSelectorModal';
import { RotateCcw, Users, Sparkles } from 'lucide-react';

export default function DemoDataBar({ className = '' }) {
  const { isSampleMode, sampleProfile, resetSampleMode } = useAuth();
  const [modalOpen, setModalOpen] = useState(false);

  return (
    <>
      {!isSampleMode ? (
        <div
          className={`bg-white border border-[#E5E7EB] rounded-2xl px-4 py-3 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 shadow-xs ${className}`}
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#1769D2] text-white flex items-center justify-center shrink-0">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h4 className="text-xs font-bold text-[#172B46]">
                  Preview PARKit with Mysore sample records
                </h4>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#F3F4F6] text-[#172B46]">
                  5 profiles
                </span>
              </div>
              <p className="text-[11px] text-[#71717A] mt-0.5">
                Load Anusha, Vismaya, Vaishakh, Tarun, or Deepak to explore hubs, sessions, and INR receipts.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#1769D2] hover:bg-[#1456A0] text-white transition-colors cursor-pointer shrink-0"
          >
            <Users className="w-3.5 h-3.5" />
            <span>Load Demo Data</span>
          </button>
        </div>
      ) : (
        <div
          className={`bg-[#1769D2] text-white rounded-2xl px-4 py-3 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 shadow-sm ${className}`}
        >
          <div className="flex items-center gap-3 min-w-0">
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white text-black uppercase tracking-wider shrink-0">
              Demo
            </span>
            <div className="min-w-0">
              <p className="text-xs font-medium text-zinc-200 flex items-center gap-1.5 truncate">
                <span>Active Profile:</span>
                <strong className="text-white font-bold">{sampleProfile?.name}</strong>
                <span className="text-[11px] text-zinc-400 hidden sm:inline">
                  ({sampleProfile?.location?.locality || 'Mysore'})
                </span>
              </p>
              <p className="text-[11px] text-zinc-400 truncate">
                Sample Mysore hubs, session history, and INR receipts loaded.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-zinc-800 hover:bg-zinc-700 text-white border border-zinc-700 transition-colors cursor-pointer"
            >
              <Users className="w-3.5 h-3.5" />
              <span>Switch</span>
            </button>

            <button
              type="button"
              onClick={resetSampleMode}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-white hover:bg-zinc-200 text-black transition-colors cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset</span>
            </button>
          </div>
        </div>
      )}

      <DemoProfileSelectorModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
      />
    </>
  );
}
