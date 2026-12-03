import React, { useState } from 'react';
import { MapPin, ExternalLink, Pencil, Plus, Upload, X, RefreshCw } from 'lucide-react';
import { useOwner } from '../context/OwnerContext';
import { isValidGoogleMapsUrl, readFilesAsDataUrls, readFileAsDataUrl } from '../utils/locationValidation';
import RegisterSpotPage from './RegisterSpotPage';

export default function LocationDetailsPage() {
  const { registeredLocations, updateRegisteredLocation } = useOwner();

  const [isAddingNew, setIsAddingNew] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [formState, setFormState] = useState({
    name: '',
    address: '',
    googleMapsUrl: '',
    totalSpots: '',
    photos: [],
    newFiles: [],
    removedPhotoIds: [],
  });
  const [error, setError] = useState('');

  const startEditing = (loc) => {
    setIsAddingNew(false);
    setEditingId(loc.id);
    setError('');
    setFormState({
      name: loc.name || '',
      address: loc.address || '',
      googleMapsUrl: loc.googleMapsUrl || '',
      totalSpots: String(loc.totalSpots ?? ''),
      photos: Array.isArray(loc.photos) ? [...loc.photos] : [],
      newFiles: [],
      removedPhotoIds: [],
    });
  };

  const cancelEditing = () => {
    setEditingId(null);
    setError('');
  };

  const handleAddPhotos = async (e) => {
    setError('');
    const selected = Array.from(e.target.files || []);
    try {
      const added = await readFilesAsDataUrls(e.target.files);
      if (added.length > 0) {
        setFormState((prev) => ({
          ...prev,
          photos: [...prev.photos, ...added],
          newFiles: [...prev.newFiles, ...selected],
        }));
      }
    } catch {
      setError('Could not read one or more selected images.');
    } finally {
      e.target.value = '';
    }
  };

  const handleReplacePhoto = async (photoId, e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    try {
      const replacement = await readFileAsDataUrl(file);
      setFormState((prev) => ({
        ...prev,
        photos: prev.photos.map((p) => (p.id === photoId ? replacement : p)),
      }));
    } catch {
      setError('Could not replace photograph.');
    } finally {
      e.target.value = '';
    }
  };

  const handleRemovePhoto = (photoId) => {
    setFormState((prev) => ({
      ...prev,
      photos: prev.photos.filter((p) => p.id !== photoId),
      removedPhotoIds: String(photoId).startsWith('PHT_')
        ? [...prev.removedPhotoIds, photoId]
        : prev.removedPhotoIds,
    }));
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    setError('');

    if (!formState.name.trim()) {
      setError('Parking location name is required.');
      return;
    }
    if (!formState.address.trim()) {
      setError('Complete parking location address is required.');
      return;
    }
    if (!formState.googleMapsUrl.trim() || !isValidGoogleMapsUrl(formState.googleMapsUrl)) {
      setError('A valid Google Maps location link is mandatory.');
      return;
    }

    const total = Number(formState.totalSpots);
    if (!Number.isInteger(total) || total < 1) {
      setError('Total parking spots must be at least 1.');
      return;
    }

    try {
      await updateRegisteredLocation(editingId, {
        ...formState,
        totalSpots: total,
        availableSpots: total,
      });
      setEditingId(null);
    } catch (err) {
      setError(err.message || 'Failed to update location details.');
    }
  };

  if (isAddingNew) {
    return (
      <RegisterSpotPage
        isStandaloneFlow={false}
        onCancel={() => setIsAddingNew(false)}
      />
    );
  }

  return (
    <div className="space-y-6">
      {/* Page Header Action */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="font-heading font-bold text-[20px] leading-[26px] text-midnight dark:text-white">
            Registered parking locations
          </h2>
          <p className="text-sm text-textSoft dark:text-darkTextSoft mt-0.5">
            View and manage your registered parking locations, spots, and photographs.
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setEditingId(null);
            setIsAddingNew(true);
          }}
          className="h-11 px-5 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-sm inline-flex items-center gap-2 transition-colors duration-150"
        >
          <Plus className="h-4 w-4" />
          <span>Register new location</span>
        </button>
      </div>

      {/* Location Cards */}
      {registeredLocations.length === 0 ? (
        <div className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-10 text-center">
          <p className="font-heading font-semibold text-base text-midnight dark:text-white">
            No registered locations yet.
          </p>
          <p className="text-sm text-textSoft dark:text-darkTextSoft mt-1">
            Register your first parking spot to manage it here.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {registeredLocations.map((loc) => {
            const isEditing = editingId === loc.id;

            if (isEditing) {
              return (
                <form
                  key={loc.id}
                  onSubmit={handleSaveEdit}
                  noValidate
                  className="bg-white dark:bg-darkCard border border-signal rounded-card p-6 space-y-5"
                >
                  <div className="flex items-center justify-between gap-3 border-b border-borderLight dark:border-darkBorder pb-4">
                    <h3 className="font-heading font-bold text-lg text-midnight dark:text-white">
                      Edit Location Details
                    </h3>
                    <button
                      type="button"
                      onClick={cancelEditing}
                      className="text-xs font-semibold text-textSoft hover:text-midnight dark:text-darkTextSoft dark:hover:text-white"
                    >
                      Cancel
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
                        Parking location name <span className="text-error">*</span>
                      </label>
                      <input
                        type="text"
                        required
                        value={formState.name}
                        onChange={(e) => setFormState((p) => ({ ...p, name: e.target.value }))}
                        className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white"
                      />
                    </div>

                    <div>
                      <label className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
                        Google Maps location link <span className="text-error">*</span>
                      </label>
                      <input
                        type="url"
                        required
                        value={formState.googleMapsUrl}
                        onChange={(e) => setFormState((p) => ({ ...p, googleMapsUrl: e.target.value }))}
                        className="w-full h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
                      Complete address <span className="text-error">*</span>
                    </label>
                    <textarea
                      rows={2}
                      required
                      value={formState.address}
                      onChange={(e) => setFormState((p) => ({ ...p, address: e.target.value }))}
                      className="w-full p-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white"
                    />
                  </div>

                  <div>
                    <label className="block text-[13px] font-semibold text-midnight dark:text-white mb-1.5">
                      Total parking spots <span className="text-error">*</span>
                    </label>
                    <input
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={formState.totalSpots}
                      onChange={(e) => setFormState((p) => ({ ...p, totalSpots: e.target.value }))}
                      className="w-full sm:max-w-xs h-11 px-3.5 rounded-button bg-soft dark:bg-darkSoft border border-borderLight dark:border-darkBorder text-sm text-midnight dark:text-white tabular-nums"
                    />
                  </div>

                  {/* Update Parking Photographs */}
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <label className="text-[13px] font-semibold text-midnight dark:text-white">
                        Parking area photographs (optional)
                      </label>
                      <label className="inline-flex items-center gap-1.5 px-3 h-8 rounded-button bg-mist hover:bg-sky/50 text-navy font-heading font-semibold text-xs cursor-pointer">
                        <Upload className="h-3.5 w-3.5" />
                        <span>Add photos</span>
                        <input
                          type="file"
                          accept="image/*"
                          multiple
                          onChange={handleAddPhotos}
                          className="sr-only"
                        />
                      </label>
                    </div>

                    {formState.photos.length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                        {formState.photos.map((photo) => (
                          <div
                            key={photo.id}
                            className="rounded-space overflow-hidden border border-borderLight dark:border-darkBorder bg-paper dark:bg-darkSoft flex flex-col"
                          >
                            <div className="relative aspect-video bg-soft">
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

                            <label className="py-1.5 px-2 text-[11px] font-semibold text-signal hover:bg-mist dark:hover:bg-darkBorder flex items-center justify-center gap-1 cursor-pointer border-t border-borderLight dark:border-darkBorder">
                              <RefreshCw className="h-3 w-3" />
                              <span>Replace</span>
                              <input
                                type="file"
                                accept="image/*"
                                onChange={(e) => handleReplacePhoto(photo.id, e)}
                                className="sr-only"
                              />
                            </label>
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
                    <button
                      type="button"
                      onClick={cancelEditing}
                      className="h-11 px-4 rounded-button border border-borderLight dark:border-darkBorder text-sm font-heading font-semibold text-midnight dark:text-white hover:bg-mist dark:hover:bg-darkSoft"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="h-11 px-6 rounded-button bg-navy hover:bg-midnight text-white font-heading font-semibold text-sm"
                    >
                      Save changes
                    </button>
                  </div>
                </form>
              );
            }

            return (
              <article
                key={loc.id}
                className="bg-white dark:bg-darkCard border border-borderLight dark:border-darkBorder rounded-card p-6 space-y-5"
              >
                {/* Top row: Location name + Edit button */}
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h3 className="font-heading font-bold text-lg text-midnight dark:text-white">
                      {loc.name}
                    </h3>
                    <p className="text-sm text-textSoft dark:text-darkTextSoft mt-1">
                      {loc.address}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => startEditing(loc)}
                    className="h-10 px-4 rounded-button bg-mist hover:bg-sky/50 text-navy font-heading font-semibold text-xs inline-flex items-center gap-2 transition-colors duration-150"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    <span>Edit Details</span>
                  </button>
                </div>

                {/* Details Grid */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 rounded-xl bg-paper dark:bg-darkSoft border border-borderLight dark:border-darkBorder">
                  <div>
                    <span className="text-xs font-semibold text-textSoft dark:text-darkTextSoft block">
                      Total parking spots
                    </span>
                    <span className="font-heading font-extrabold text-xl text-midnight dark:text-white tabular-nums">
                      {loc.totalSpots}
                    </span>
                  </div>

                  <div>
                    <span className="text-xs font-semibold text-textSoft dark:text-darkTextSoft block">
                      Google Maps location
                    </span>
                    <a
                      href={loc.googleMapsUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 text-sm font-semibold text-signal hover:underline mt-0.5 break-all"
                    >
                      <MapPin className="h-4 w-4 shrink-0" />
                      <span>Open in Google Maps</span>
                      <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                    </a>
                  </div>
                </div>

                {/* Uploaded Photographs */}
                {Array.isArray(loc.photos) && loc.photos.length > 0 && (
                  <div>
                    <h4 className="text-[13px] font-semibold text-textSoft dark:text-darkTextSoft mb-2.5">
                      Parking area photographs ({loc.photos.length})
                    </h4>
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                      {loc.photos.map((photo) => (
                        <div
                          key={photo.id}
                          className="rounded-space overflow-hidden border border-borderLight dark:border-darkBorder bg-soft aspect-video"
                        >
                          <img
                            src={photo.dataUrl}
                            alt={photo.name || `${loc.name} photo`}
                            className="w-full h-full object-cover"
                          />
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
