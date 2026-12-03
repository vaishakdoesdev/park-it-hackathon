import React, { useState } from 'react';
import { useOwner } from '../context/OwnerContext';
import StatusBanners from '../components/layout/StatusBanners';
import OverviewStats from '../components/home/OverviewStats';
import LiveCameraFeed from '../components/home/LiveCameraFeed';
import NeedsReviewCard from '../components/home/NeedsReviewCard';
import ParkingSpacesMap from '../components/home/ParkingSpacesMap';
import ManageSpacesCard from '../components/home/ManageSpacesCard';
import RecentActivityCard from '../components/home/RecentActivityCard';
import ReviewSidePanel from '../components/home/ReviewSidePanel';

export default function HomePage() {
  const { spaces } = useOwner();
  const [selectedSpaceId, setSelectedSpaceId] = useState(null);
  const [reviewingSpace, setReviewingSpace] = useState(null);

  const handleReviewFirst = () => {
    const firstYellow = spaces.find((s) => s.physicalStatus === 'review');
    if (firstYellow) {
      setReviewingSpace(firstYellow);
    } else {
      const el = document.getElementById('needs-review-card');
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  return (
    <div className="space-y-6">
      <StatusBanners />

      {/* 1. Six Overview Stat Cards */}
      <OverviewStats onJumpToReview={handleReviewFirst} />

      {/* 2. Live Camera Feed (8 cols) + Needs Review Card (4 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <div className="lg:col-span-8 flex flex-col">
          <LiveCameraFeed onReviewFirst={handleReviewFirst} />
        </div>
        <div className="lg:col-span-4 flex flex-col">
          <NeedsReviewCard onSelectReview={(space) => setReviewingSpace(space)} />
        </div>
      </div>

      {/* 3. Full-Width Parking Spaces Map */}
      <ParkingSpacesMap
        selectedSpaceId={selectedSpaceId}
        onSelectSpace={(space) => setSelectedSpaceId(space.id)}
        onReviewSpace={(space) => setReviewingSpace(space)}
      />

      {/* 4. Manage Parking Spaces + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7">
          <ManageSpacesCard
            selectedSpaceId={selectedSpaceId}
            onSelectSpaceId={setSelectedSpaceId}
          />
        </div>
        <div className="lg:col-span-5">
          <RecentActivityCard />
        </div>
      </div>

      {/* 5. Yellow-Space Review Side Panel */}
      <ReviewSidePanel
        space={reviewingSpace}
        onClose={() => setReviewingSpace(null)}
      />
    </div>
  );
}
