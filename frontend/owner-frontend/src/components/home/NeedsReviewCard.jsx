import React from 'react';
import { CheckCircle2, Clock } from 'lucide-react';
import { useOwner } from '../../context/OwnerContext';

function formatRelative(iso) {
  if (!iso) return 'Just now';
  const secs = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (secs < 60) return `${secs} s ago`;
  const mins = Math.floor(secs / 60);
  if (mins < 60) return `${mins} m ago`;
  return `${Math.floor(mins / 60)} h ago`;
}

export default function NeedsReviewCard({ onSelectReview }) {
  const { spaces } = useOwner();
  const uncertainSpaces = spaces.filter((s) => s.physicalStatus === 'review');

  return (
    <div
      id="needs-review-card"
      className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-5 flex flex-col"
    >
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-heading font-bold text-[20px] leading-[26px] text-midnight dark:text-white">
          Needs review
        </h2>
        {uncertainSpaces.length > 0 && (
          <span className="px-2.5 h-6 inline-flex items-center rounded-full bg-warning-fill text-midnight text-xs font-semibold tabular-nums">
            {uncertainSpaces.length}
          </span>
        )}
      </div>

      {uncertainSpaces.length === 0 ? (
        <div className="flex-1 flex flex-col items-center justify-center text-center py-8 px-4">
          <div className="h-12 w-12 rounded-full bg-success-fill text-success flex items-center justify-center mb-3">
            <CheckCircle2 className="h-6 w-6" strokeWidth={2} />
          </div>
          <p className="font-heading font-semibold text-base text-midnight dark:text-white">
            All spaces are clear.
          </p>
          <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1">
            No uncertain camera detections need your attention.
          </p>
        </div>
      ) : (
        <ul className="space-y-3 overflow-y-auto max-h-[380px] pr-1">
          {uncertainSpaces.map((space) => (
            <li
              key={space.id}
              className="p-3.5 rounded-xl bg-warning-fill/60 dark:bg-warning/10 border border-warning/40 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-heading font-bold text-sm text-midnight dark:text-white">
                    {space.id}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-textSoft dark:text-darkTextSoft">
                    <Clock className="h-3 w-3 text-warning" />
                    {formatRelative(space.updatedAt)}
                  </span>
                </div>
                <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1">
                  {space.reviewReason || "Camera can't confirm if this space is occupied."}
                </p>
              </div>

              <button
                type="button"
                onClick={() => onSelectReview(space)}
                className="shrink-0 h-10 px-4 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-xs transition-colors duration-150"
              >
                Review
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
