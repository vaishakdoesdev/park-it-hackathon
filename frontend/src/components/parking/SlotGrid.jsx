import { useState } from 'react';
import { Zap, Accessibility, Check, ArrowRight } from 'lucide-react';
import { SLOT_STATUS } from '../../utils/constants';

// Original top-view car SVG illustration (no brand, no plate)
function TopViewCarSvg() {
  return (
    <svg viewBox="0 0 64 96" className="w-7 h-10 mx-auto" fill="none" aria-hidden="true">
      <rect x="14" y="8" width="36" height="80" rx="14" fill="#FEE2E2" stroke="#DC5252" strokeWidth="2.5" />
      <rect x="19" y="22" width="26" height="16" rx="5" fill="#FFFFFF" stroke="#DC5252" strokeWidth="1.5" />
      <rect x="20" y="60" width="24" height="12" rx="4" fill="#FFFFFF" stroke="#DC5252" strokeWidth="1.5" />
      <rect x="10" y="22" width="4" height="14" rx="2" fill="#DC5252" />
      <rect x="50" y="22" width="4" height="14" rx="2" fill="#DC5252" />
      <rect x="10" y="60" width="4" height="14" rx="2" fill="#DC5252" />
      <rect x="50" y="60" width="4" height="14" rx="2" fill="#DC5252" />
    </svg>
  );
}

export default function SlotGrid({ slots = [], selectedSlotId, onSelectSlot, onProceedWithSlot }) {
  const [internalSelected, setInternalSelected] = useState(null);
  const floors = [...new Set(slots.map((s) => s.floor || 'Surface'))];
  const [activeFloor, setActiveFloor] = useState(floors[0] || 'Surface');
  const [activeZone, setActiveZone] = useState('All');

  const activeSelectedSlot =
    slots.find((s) => s.id === (selectedSlotId ?? internalSelected?.id)) || null;

  const floorSlots = slots.filter((s) => (s.floor || 'Surface') === activeFloor);
  const zones = ['All', ...new Set(floorSlots.map((s) => (s.number || 'A').split('-')[0]))];
  const visibleSlots =
    activeZone === 'All'
      ? floorSlots
      : floorSlots.filter((s) => (s.number || '').startsWith(activeZone));

  const getSlotStyles = (status, isSelected) => {
    if (isSelected && status === SLOT_STATUS.EMPTY) {
      return 'bg-[#EAF3FF] border-2 border-[#1769D2] shadow-[0_0_0_3px_rgba(23,105,210,0.16)] text-[#17365D]';
    }
    if (status === SLOT_STATUS.EMPTY) {
      return 'bg-white border border-[#E5EAF1] hover:border-[#16A36A] text-[#172B46]';
    }
    if (status === SLOT_STATUS.OCCUPIED) {
      return 'bg-[#F4F8FF] border border-[#E5EAF1] text-[#718096]';
    }
    return 'bg-amber-50/70 border border-[#F59E0B] text-amber-900';
  };

  const getStatusLabel = (status, isSelected) => {
    if (isSelected && status === SLOT_STATUS.EMPTY) return 'Selected';
    if (status === SLOT_STATUS.EMPTY) return 'Available';
    if (status === SLOT_STATUS.OCCUPIED) return 'Occupied';
    return 'Reserved';
  };

  const handleSelect = (slot) => {
    setInternalSelected(slot);
    if (onSelectSlot) onSelectSlot(slot);
  };

  return (
    <div className="space-y-4">
      <div className="bg-white p-4 sm:p-6 rounded-3xl border border-[#E5EAF1] shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[#E5EAF1]">
          <div>
            <h4 className="text-base font-extrabold text-[#172B46]">Select Space</h4>
            <p className="text-xs text-[#718096] mt-0.5">
              Choose a floor, zone, and available parking bay.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[11px] font-semibold text-[#172B46]">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#16A36A]" />
              Available
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#F59E0B]" />
              Reserved
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#DC5252]" />
              Occupied
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#EAF3FF] border-2 border-[#1769D2]" />
              Selected
            </span>
          </div>
        </div>

        {/* Floor & Zone Tabs */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1.5 p-1 rounded-full bg-[#EAF3FF] border border-[#E5EAF1]">
            {floors.map((floor) => (
              <button
                key={floor}
                type="button"
                onClick={() => {
                  setActiveFloor(floor);
                  setActiveZone('All');
                }}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold transition-all cursor-pointer ${
                  activeFloor === floor
                    ? 'bg-[#1769D2] text-white shadow-xs'
                    : 'text-[#17365D] hover:bg-white/70'
                }`}
              >
                {floor}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5">
            {zones.map((zone) => (
              <button
                key={zone}
                type="button"
                onClick={() => setActiveZone(zone)}
                className={`px-3 py-1 rounded-full text-[11px] font-bold border transition-all cursor-pointer ${
                  activeZone === zone
                    ? 'bg-[#17365D] text-white border-[#17365D]'
                    : 'bg-white text-[#718096] border-[#E5EAF1] hover:bg-[#EAF3FF]'
                }`}
              >
                {zone === 'All' ? 'All Zones' : `Zone ${zone}`}
              </button>
            ))}
          </div>
        </div>

        {/* Two Columns of Compact (~90px) Slots */}
        <div className="p-3 sm:p-4 rounded-2xl bg-[#F4F8FF] border border-[#E5EAF1]">
          <div className="grid grid-cols-2 gap-3">
            {visibleSlots.map((slot) => {
              const isSelected = activeSelectedSlot?.id === slot.id;
              const isEmpty = slot.status === SLOT_STATUS.EMPTY;
              const isOccupied = slot.status === SLOT_STATUS.OCCUPIED;
              const label = getStatusLabel(slot.status, isSelected);

              return (
                <button
                  key={slot.id}
                  type="button"
                  onClick={() => handleSelect(slot)}
                  className={`relative px-3 py-2.5 rounded-2xl flex flex-col items-center justify-between gap-1 transition-all duration-150 cursor-pointer min-h-[90px] ${getSlotStyles(
                    slot.status,
                    isSelected
                  )}`}
                >
                  <div className="w-full flex items-center justify-between">
                    {isSelected && isEmpty ? (
                      <span className="w-4 h-4 rounded-full bg-[#1769D2] text-white flex items-center justify-center">
                        <Check className="w-2.5 h-2.5 stroke-[3]" />
                      </span>
                    ) : (
                      <span className="text-[11px] font-bold font-mono text-[#718096]">
                        {slot.number}
                      </span>
                    )}

                    {slot.type === 'ev' ? (
                      <Zap className="w-3.5 h-3.5 text-[#1769D2]" />
                    ) : slot.type === 'accessible' ? (
                      <Accessibility className="w-3.5 h-3.5 text-[#1769D2]" />
                    ) : null}
                  </div>

                  {isOccupied ? (
                    <TopViewCarSvg />
                  ) : (
                    <span
                      className={`text-base font-extrabold tracking-tight font-mono ${
                        isSelected && isEmpty ? 'text-[#17365D]' : 'text-[#172B46]'
                      }`}
                    >
                      {slot.number}
                    </span>
                  )}

                  <span
                    className={`text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full ${
                      isSelected && isEmpty
                        ? 'bg-[#1769D2] text-white'
                        : isEmpty
                        ? 'bg-emerald-50 text-[#16A36A]'
                        : isOccupied
                        ? 'bg-red-50 text-[#DC5252]'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    {label}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Sticky Book Pill Button */}
      {activeSelectedSlot && (
        <div className="sticky bottom-20 md:bottom-4 z-20 bg-white/95 backdrop-blur-md p-3.5 sm:p-4 rounded-3xl border border-[#E5EAF1] shadow-xl space-y-2">
          {activeSelectedSlot.status !== SLOT_STATUS.EMPTY && (
            <p className="text-xs text-[#DC5252] font-semibold">
              {activeSelectedSlot.status === SLOT_STATUS.OCCUPIED
                ? `Slot ${activeSelectedSlot.number} is occupied. Choose an Available slot.`
                : `Slot ${activeSelectedSlot.number} is reserved. Choose an Available slot.`}
            </p>
          )}

          {activeSelectedSlot.status === SLOT_STATUS.EMPTY && onProceedWithSlot && (
            <button
              type="button"
              onClick={() => onProceedWithSlot(activeSelectedSlot)}
              className="w-full py-3.5 px-6 rounded-full bg-[#1769D2] hover:bg-[#1456A0] text-white font-extrabold text-sm flex items-center justify-center gap-2 transition-colors cursor-pointer shadow-md"
            >
              <span>Book {activeSelectedSlot.number}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          )}
        </div>
      )}
    </div>
  );
}
