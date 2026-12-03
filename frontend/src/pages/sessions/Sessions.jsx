import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { sessionService } from '../../services/sessionService';
import ParkingHistoryCard from '../../components/history/ParkingHistoryCard';
import Loader from '../../components/common/Loader';
import EmptyState from '../../components/common/EmptyState';
import { Clock } from 'lucide-react';
import { SESSION_STATUS } from '../../utils/constants';

export default function Sessions() {
  const navigate = useNavigate();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('ALL');

  useEffect(() => {
    const loadSessions = async () => {
      setLoading(true);
      try {
        const res = await sessionService.getUserSessions();
        setSessions(res.data || []);
      } finally {
        setLoading(false);
      }
    };
    loadSessions();
  }, []);

  const filteredSessions = sessions.filter((s) => {
    if (filter === 'ACTIVE') return s.status === SESSION_STATUS.ACTIVE;
    if (filter === 'COMPLETED') return s.status === SESSION_STATUS.COMPLETED;
    return true;
  });

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-extrabold text-[#172B46]">
            Parking Sessions
          </h2>
          <p className="text-xs text-[#71717A] mt-0.5">
            Active QR check-in passes and completed trip summaries.
          </p>
        </div>

        <div className="flex items-center p-1 rounded-xl bg-white border border-[#E5E7EB]">
          {['ALL', 'ACTIVE', 'COMPLETED'].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                filter === tab
                  ? 'bg-[#1769D2] text-white'
                  : 'text-[#71717A] hover:text-[#172B46]'
              }`}
            >
              {tab.charAt(0) + tab.slice(1).toLowerCase()}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <Loader text="Loading your session records..." />
      ) : filteredSessions.length === 0 ? (
        <EmptyState
          icon={Clock}
          title="No sessions found"
          description="You do not have any sessions matching this filter."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredSessions.map((sess) => (
            <ParkingHistoryCard
              key={sess.id}
              session={sess}
              onViewDetails={(s) => navigate(`/sessions/${s.id}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
