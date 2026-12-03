import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { sessionService } from '../../services/sessionService';
import { useAuth } from '../../context/AuthContext';
import { usePwa } from '../../context/PwaContext';
import ParkingHistoryCard from '../../components/history/ParkingHistoryCard';
import ParkingHistoryTable from '../../components/history/ParkingHistoryTable';
import Loader from '../../components/common/Loader';
import EmptyState from '../../components/common/EmptyState';
import { Clock, LayoutGrid, List, WifiOff, MapPin, PlusCircle, Ticket } from 'lucide-react';
import { formatCurrency } from '../../utils/formatters';

function getSessionEndDate(sess) {
  if (sess.endTime) return new Date(sess.endTime);
  const start = new Date(sess.entryTime || Date.now());
  return new Date(start.getTime() + (sess.durationMinutes || 60) * 60000);
}

function formatTimeRemaining(endDate) {
  const diffMs = endDate.getTime() - Date.now();
  if (diffMs <= 0) return 'Ending soon';
  const totalMins = Math.ceil(diffMs / 60000);
  const hrs = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  if (hrs > 0) return `${hrs}h ${mins}m left`;
  return `${mins}m left`;
}

export default function ParkingHistory() {
  const navigate = useNavigate();
  const { isSampleMode } = useAuth();
  const { isOnline } = usePwa();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [viewType, setViewType] = useState('cards');

  useEffect(() => {
    const fetchHistory = async () => {
      setLoading(true);
      try {
        const sessRes = await sessionService.getUserSessions();
        setSessions(sessRes.data || []);
      } finally {
        setLoading(false);
      }
    };
    fetchHistory();
  }, [isSampleMode]);

  const activeSessions = sessions.filter((s) => s.status?.toUpperCase() === 'ACTIVE');
  const recentSessions = sessions.filter((s) => {
    if (statusFilter === 'ALL') return s.status?.toUpperCase() !== 'ACTIVE';
    return s.status?.toUpperCase() === statusFilter;
  });

  return (
    <div className="space-y-5 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-[#172B46]">Bookings</h2>
          <p className="text-xs text-[#526580] mt-0.5">
            Active parking sessions and recent receipts.
          </p>
        </div>

        <div className="flex items-center p-1 rounded-xl bg-white border border-[#D6E6FF]">
          <button
            type="button"
            onClick={() => setViewType('cards')}
            className={`p-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
              viewType === 'cards' ? 'bg-[#1769D2] text-white' : 'text-[#526580] hover:text-[#172B46]'
            }`}
            title="Card View"
          >
            <LayoutGrid className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => setViewType('table')}
            className={`p-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
              viewType === 'table' ? 'bg-[#1769D2] text-white' : 'text-[#526580] hover:text-[#172B46]'
            }`}
            title="Table View"
          >
            <List className="w-4 h-4" />
          </button>
        </div>
      </div>

      {!isOnline && (
        <div className="p-3 rounded-2xl bg-amber-50 border border-amber-200 flex items-center gap-2 text-xs text-amber-800 font-semibold">
          <WifiOff className="w-4 h-4 shrink-0" />
          <span>Offline mode — showing saved bookings stored on this device.</span>
        </div>
      )}

      {loading ? (
        <Loader text="Loading your bookings..." />
      ) : (
        <>
          {/* Active Session Cards */}
          {activeSessions.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#71717A]">
                Active Session
              </h3>
              {activeSessions.map((sess) => {
                const endDate = getSessionEndDate(sess);
                const endTimeStr = endDate.toLocaleTimeString('en-IN', {
                  hour: '2-digit',
                  minute: '2-digit',
                  hour12: true,
                });
                const remaining = formatTimeRemaining(endDate);

                return (
                  <div
                    key={sess.id}
                    className="bg-white rounded-[20px] border-2 border-[#1769D2] p-4 sm:p-5 shadow-md space-y-4"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="px-2.5 py-0.5 rounded-full text-[10px] font-extrabold bg-emerald-50 text-emerald-700 border border-emerald-200 uppercase tracking-wider">
                            Active
                          </span>
                          <span className="font-mono text-xs font-bold text-[#172B46]">
                            {sess.bookingId || sess.id}
                          </span>
                          {sess.slotNumber && (
                            <span className="px-2 py-0.5 rounded-full bg-[#EAF3FF] text-[10px] font-bold font-mono text-[#1769D2]">
                              Slot {sess.slotNumber}
                            </span>
                          )}
                        </div>
                        <h4 className="text-base sm:text-lg font-extrabold text-[#172B46] mt-2">
                          {sess.locationName}
                        </h4>
                        <p className="text-xs text-[#526580] flex items-center gap-1 mt-0.5">
                          <MapPin className="w-3.5 h-3.5 text-[#1769D2] shrink-0" />
                          <span className="truncate">{sess.locationAddress}</span>
                        </p>
                      </div>

                      <div className="text-right shrink-0 tabular-nums">
                        <span className="text-lg font-extrabold text-[#172B46] block">
                          {formatCurrency(sess.amountPaid || sess.estimatedAmount)}
                        </span>
                        <span className="text-[11px] font-bold text-[#16A34A] block mt-0.5">
                          {remaining}
                        </span>
                      </div>
                    </div>

                    <div className="p-3 rounded-2xl bg-[#F5F9FF] border border-[#D6E6FF] flex items-center justify-between text-xs">
                      <span className="text-[#526580]">Ends at</span>
                      <strong className="text-[#172B46] font-extrabold tabular-nums">{endTimeStr}</strong>
                    </div>

                    <div className="grid grid-cols-2 gap-2.5">
                      <button
                        type="button"
                        onClick={() => navigate(`/sessions/${sess.id}`)}
                        className="py-3 px-4 rounded-2xl bg-[#EAF3FF] hover:bg-[#D6E6FF] text-[#172B46] font-bold text-xs flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
                      >
                        <Ticket className="w-4 h-4 text-[#1769D2]" />
                        <span>View Ticket</span>
                      </button>

                      <button
                        type="button"
                        disabled={!isOnline || !sess.locationId}
                        onClick={() =>
                          navigate(
                            `/checkout/${sess.locationId}?slot=${encodeURIComponent(
                              sess.slotNumber || 'Bay 01'
                            )}&extendSessionId=${encodeURIComponent(sess.id)}`
                          )
                        }
                        className="py-3 px-4 rounded-2xl bg-[#1769D2] hover:bg-[#1456A0] disabled:opacity-50 text-white font-bold text-xs flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
                      >
                        <PlusCircle className="w-4 h-4" />
                        <span>Add time</span>
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Status Filter */}
          <div className="flex items-center justify-between gap-2 pt-1">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#71717A]">
              Recent Parkings
            </h3>
            <div className="flex items-center gap-1 p-1 rounded-xl bg-white border border-[#D6E6FF] overflow-x-auto">
              {['ALL', 'COMPLETED', 'CANCELLED'].map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setStatusFilter(tab)}
                  className={`px-3 py-1 rounded-lg text-[11px] font-semibold transition-all cursor-pointer whitespace-nowrap ${
                    statusFilter === tab
                      ? 'bg-[#1769D2] text-white'
                      : 'text-[#526580] hover:text-[#172B46]'
                  }`}
                >
                  {tab.charAt(0) + tab.slice(1).toLowerCase()}
                </button>
              ))}
            </div>
          </div>

          {recentSessions.length === 0 ? (
            <EmptyState
              icon={Clock}
              title="No recent parkings"
              description="Your completed bookings and receipts will appear here."
            />
          ) : viewType === 'table' ? (
            <ParkingHistoryTable
              sessions={recentSessions}
              onViewDetails={(sess) => navigate(`/sessions/${sess.id}`)}
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {recentSessions.map((sess) => (
                <ParkingHistoryCard
                  key={sess.id}
                  session={sess}
                  onViewDetails={(s) => navigate(`/sessions/${s.id}`)}
                />
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
