import React, { useState } from 'react';
import { Upload, X, MapPin, LogOut } from 'lucide-react';
import { useOwner } from '../context/OwnerContext';
import { isValidGoogleMapsUrl, readFilesAsDataUrls } from '../utils/locationValidation';

export default function RegisterSpotPage({ onCancel, isStandaloneFlow = true }) {
  const { owner, registerLocation, logout } = useOwner();

  const [name, setName] = useState('');
  const [address, setAddress] = useState('');
  const [googleMapsUrl, setGoogleMapsUrl] = useState('');
  const [totalSpots, setTotalSpots] = useState('');
  const [photos, setPhotos] = useState([]);
  const [rawFiles, setRawFiles] = useState([]);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handlePhotoUpload = async (e) => {
    setError('');
    const selected = Array.from(e.target.files || []);
    try {
      const added = await readFilesAsDataUrls(e.target.files);
      if (added.length > 0) {
        setPhotos((prev) => [...prev, ...added]);
        setRawFiles((prev) => [...prev, ...selected]);
      }
    } catch {
      setError('Could not read one or more selected images. Please try again.');
    } finally {
      e.target.value = '';
    }
  };

  const handleRemovePhoto = (photoId) => {
    const idx = photos.findIndex((p) => p.id === photoId);
    setPhotos((prev) => prev.filter((p) => p.id !== photoId));
    if (idx >= 0) {
      setRawFiles((prev) => prev.filter((_, i) => i !== idx));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!name.trim()) {
      setError('Parking location name is required.');
      return;
    }
    if (!address.trim()) {
      setError('Complete parking location address is required.');
      return;
    }
    if (!googleMapsUrl.trim()) {
      setError('Google Maps location link is mandatory.');
      return;
    }
    if (!isValidGoogleMapsUrl(googleMapsUrl)) {
      setError('Please enter a valid Google Maps link (for example, https://maps.google.com/... or https://maps.app.goo.gl/...).');
      return;
    }

    const total = Number(totalSpots);
    if (!Number.isInteger(total) || total < 1) {
      setError('Total number of parking spots must be a whole number of at least 1.');
      return;
    }

    setSubmitting(true);
    try {
      await registerLocation({
        name,
        address,
        googleMapsUrl,
        totalSpots: total,
        availableSpots: total,
        photos,
        rawFiles,
      });
      if (onCancel) onCancel();
    } catch (err) {
      setError(err.message || 'Failed to register parking location.');
    } finally {
      setSubmitting(false);
    }
  };

  const formContent = (
    <div className="w-full max-w-[720px] bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-6 sm:p-8">
      {/* Header */}
      <div className="flex items-start justify-between gap-4 mb-6">
        <div className="flex items-center gap-3">
          <div className="h-12 w-12 rounded-lg overflow-hidden bg-paper shrink-0 flex items-center justify-center">
            <img
              src="/parkit-logo.jpg"
              alt="PARKit"
              className="h-full w-full object-contain scale-[1.12]"
            />
          </div>
          <div>
            <h1 className="font-heading font-extrabold text-[22px] sm:text-[26px] leading-[32px] text-navy dark:text-white">
              Register Your Spot
            </h1>
            <p className="text-sm text-textSoft dark:text-darkTextSoft mt-0.5">
              Add your parking location details to get started{owner?.name ? `, ${owner.name}` : ''}.
            </p>
          </div>
        </div>

        {isStandaloneFlow && (
          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center gap-1.5 px-3 h-9 rounded-button border border-borderLight dark:border-darkBorder text-xs font-semibold text-textSoft hover:text-midnight dark:text-darkTextSoft dark:hover:text-white hover:bg-mist dark:hover:bg-darkSoft"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Log out</span>
          </button>
        )}
      </div>

      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {/* Parking location name */}
        <div>
          <label htmlFor="reg-name" className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
            Parking location name <span className="text-error">*</span>
          </label>
          <input
            id="reg-name"
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. West Lot"
            className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
          />
        </div>

        {/* Complete address */}
        <div>
          <label htmlFor="reg-address" className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
            Complete parking location address <span className="text-error">*</span>
          </label>
          <textarea
            id="reg-address"
            rows={2}
            required
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Street, area, city, postal code"
            className="w-full p-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
          />
        </div>

        {/* Google Maps link (Mandatory) */}
        <div>
          <label htmlFor="reg-maps" className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
            Google Maps location link <span className="text-error">*</span>
          </label>
          <div className="relative">
            <MapPin className="h-4 w-4 text-textSoft absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              id="reg-maps"
              type="url"
              required
              value={googleMapsUrl}
              onChange={(e) => setGoogleMapsUrl(e.target.value)}
              placeholder="https://maps.google.com/?q=..."
              className="w-full h-11 pl-10 pr-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint"
            />
          </div>
          <p className="text-xs text-textSoft dark:text-darkTextSoft mt-1">
            Paste a valid Google Maps URL so drivers can navigate directly to your lot.
          </p>
        </div>

        {/* Total parking spots */}
        <div>
          <label htmlFor="reg-total" className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
            Total parking spots <span className="text-error">*</span>
          </label>
          <input
            id="reg-total"
            type="number"
            min="1"
            step="1"
            required
            value={totalSpots}
            onChange={(e) => setTotalSpots(e.target.value)}
            placeholder="e.g. 20"
            className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white placeholder:text-textFaint tabular-nums"
          />
        </div>

        {/* Optional Parking Area Photographs */}
        <div>
          <label className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
            Parking area photographs (optional)
          </label>

          <label className="flex flex-col items-center justify-center gap-2 p-5 rounded-card border-2 border-dashed border-borderLight dark:border-darkBorder bg-paper dark:bg-darkSoft hover:bg-mist/40 dark:hover:bg-darkBorder/40 cursor-pointer transition-colors duration-150">
            <Upload className="h-5 w-5 text-navy dark:text-sky" />
            <span className="text-sm font-medium text-midnight dark:text-white">
              Click to upload parking area photos
            </span>
            <span className="text-xs text-textSoft dark:text-darkTextSoft">
              PNG, JPG, or WebP images supported
            </span>
            <input
              type="file"
              accept="image/*"
              multiple
              onChange={handlePhotoUpload}
              className="sr-only"
            />
          </label>

          {/* Photo Previews */}
          {photos.length > 0 && (
            <div className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-3">
              {photos.map((photo) => (
                <div
                  key={photo.id}
                  className="relative group rounded-space overflow-hidden border border-borderLight dark:border-darkBorder bg-soft aspect-video"
                >
                  <img
                    src={photo.dataUrl}
                    alt={photo.name}
                    className="w-full h-full object-cover"
                  />
                  <button
                    type="button"
                    onClick={() => handleRemovePhoto(photo.id)}
                    aria-label={`Remove ${photo.name}`}
                    className="absolute top-1.5 right-1.5 h-6 w-6 rounded-full bg-midnight/80 text-white flex items-center justify-center hover:bg-error"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {error && (
          <div role="alert" className="p-3 rounded-xl bg-error-fill border border-error/40 text-xs font-medium text-error">
            {error}
          </div>
        )}

        <div className="flex items-center justify-end gap-3 pt-2">
          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="h-11 px-5 rounded-button border border-borderLight dark:border-darkBorder text-sm font-heading font-semibold text-midnight dark:text-white hover:bg-mist dark:hover:bg-darkSoft"
            >
              Cancel
            </button>
          )}
          <button
            type="submit"
            disabled={submitting}
            className="h-11 px-6 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-sm transition-colors duration-150 disabled:opacity-50"
          >
            {submitting ? 'Saving…' : 'Register Parking Location'}
          </button>
        </div>
      </form>
    </div>
  );

  if (!isStandaloneFlow) {
    return <div className="flex justify-center">{formContent}</div>;
  }

  return (
    <div className="min-h-screen bg-paper dark:bg-midnight flex items-center justify-center p-4 sm:p-6">
      {formContent}
    </div>
  );
}
