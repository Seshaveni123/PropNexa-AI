import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  FileBadge2,
  ImagePlus,
  Loader2,
  MapPin,
  Ruler,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { API_BASE_URL, apiClient } from '../services/api';
import type { PropertyItem } from '../types';

interface PropertyDetailsModalProps {
  property: PropertyItem | null;
  canEdit: boolean;
  onClose: () => void;
  onPropertyUpdated: (updated: PropertyItem) => void;
  onSelectProperty?: (property: PropertyItem) => void;
}

export function resolvePropertyImageUrl(url: string): string {
  if (url.startsWith('data:') || url.startsWith('http://') || url.startsWith('https://')) {
    return url;
  }
  const origin = API_BASE_URL.replace(/\/api\/?$/, '');
  return `${origin}${url}`;
}

export function formatInrPrice(price: number): string {
  if (price >= 10000000) {
    return `₹${(price / 10000000).toFixed(2)} Cr`;
  }
  if (price >= 100000) {
    return `₹${(price / 100000).toFixed(2)} L`;
  }
  return `₹${price.toLocaleString('en-IN')}`;
}

export const PropertyDetailsModal: React.FC<PropertyDetailsModalProps> = ({
  property,
  canEdit,
  onClose,
  onPropertyUpdated,
  onSelectProperty,
}) => {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [imgError, setImgError] = useState<string | null>(null);
  const [similarProperties, setSimilarProperties] = useState<PropertyItem[]>([]);
  const [loadingSimilar, setLoadingSimilar] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setSelectedIdx(0);
    if (!property?.id) return;
    let isCurrent = true;
    setLoadingSimilar(true);
    apiClient
      .getSimilarProperties(property.id, 4)
      .then((res) => {
        if (isCurrent) {
          setSimilarProperties(res.similar_properties || []);
        }
      })
      .catch(() => {
        if (isCurrent) setSimilarProperties([]);
      })
      .finally(() => {
        if (isCurrent) setLoadingSimilar(false);
      });

    return () => {
      isCurrent = false;
    };
  }, [property?.id]);

  if (!property) return null;

  const images = property.images || [];
  const activeImage = images[selectedIdx] || images[0] || null;
  const amenities = Array.isArray(property.amenities) ? property.amenities : [];

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setImgError(null);

    const allowed = ['image/jpeg', 'image/png', 'image/webp'];
    if (!allowed.includes(file.type)) {
      setImgError('Only JPEG, PNG, and WebP images are supported.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setImgError('Image size must be 5 MB or less.');
      return;
    }

    setUploading(true);
    try {
      const base64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(new Error('Failed to read image file.'));
        reader.readAsDataURL(file);
      });

      await apiClient.uploadPropertyImage(property.id, {
        filename: file.name,
        mime_type: file.type,
        content_base64: base64,
        caption: file.name,
        is_primary: images.length === 0,
      });

      const refreshed = await apiClient.getProperty(property.id);
      onPropertyUpdated(refreshed);
      setSelectedIdx(refreshed.images.length - 1);
    } catch (err) {
      setImgError(err instanceof Error ? err.message : 'Failed to upload image.');
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteImage = async (imageId: number) => {
    setImgError(null);
    try {
      await apiClient.deletePropertyImage(property.id, imageId);
      const refreshed = await apiClient.getProperty(property.id);
      onPropertyUpdated(refreshed);
      setSelectedIdx(0);
    } catch (err) {
      setImgError(err instanceof Error ? err.message : 'Failed to remove image.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/65 p-4 backdrop-blur-xs">
      <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 p-6">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-propnexa-50 px-2.5 py-0.5 text-[11px] font-semibold text-propnexa-700">
                {property.property_type}
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                {property.property_status}
              </span>
              {property.is_demo ? (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                  <AlertTriangle className="h-3 w-3" />
                  Demo Inventory
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
                  <CheckCircle2 className="h-3 w-3" />
                  Verified Inventory
                </span>
              )}
            </div>
            <h2 className="mt-2 font-display text-xl font-bold text-slate-900">
              {property.property_title}
            </h2>
            <p className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-500">
              <MapPin className="h-3.5 w-3.5 text-propnexa-600" />
              {property.project_name} · {property.locality}, {property.city}
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close property details"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid grid-cols-1 gap-6 p-6 lg:grid-cols-5">
          {/* Image gallery */}
          <div className="space-y-3 lg:col-span-3">
            <div className="relative aspect-video overflow-hidden rounded-xl border border-slate-200 bg-slate-100">
              {activeImage ? (
                <img
                  src={resolvePropertyImageUrl(activeImage.image_url)}
                  alt={activeImage.caption || property.property_title}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full flex-col items-center justify-center text-slate-400">
                  <Building2 className="h-10 w-10" />
                  <p className="mt-2 text-xs">No property images uploaded yet</p>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {images.map((img, idx) => (
                <div key={img.id} className="group relative">
                  <button
                    type="button"
                    onClick={() => setSelectedIdx(idx)}
                    className={`h-14 w-20 overflow-hidden rounded-lg border-2 transition ${
                      idx === selectedIdx
                        ? 'border-propnexa-600'
                        : 'border-slate-200 opacity-75 hover:opacity-100'
                    }`}
                  >
                    <img
                      src={resolvePropertyImageUrl(img.image_url)}
                      alt={img.caption || 'Thumbnail'}
                      className="h-full w-full object-cover"
                    />
                  </button>
                  {canEdit && (
                    <button
                      type="button"
                      onClick={() => void handleDeleteImage(img.id)}
                      title="Remove image"
                      className="absolute -right-1.5 -top-1.5 hidden rounded-full bg-rose-600 p-1 text-white shadow group-hover:block"
                    >
                      <Trash2 className="h-2.5 w-2.5" />
                    </button>
                  )}
                </div>
              ))}

              {canEdit && (
                <>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    onChange={(e) => void handleImageUpload(e)}
                  />
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={uploading}
                    className="inline-flex h-14 items-center gap-1.5 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3 text-xs font-semibold text-slate-600 hover:border-propnexa-500 hover:text-propnexa-700 disabled:opacity-50"
                  >
                    {uploading ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <ImagePlus className="h-4 w-4" />
                    )}
                    {uploading ? 'Uploading...' : 'Add Image'}
                  </button>
                </>
              )}
            </div>
            {imgError && <p className="text-xs text-rose-600">{imgError}</p>}
          </div>

          {/* Pricing & specs */}
          <div className="space-y-4 lg:col-span-2">
            <div className="rounded-xl border border-propnexa-200 bg-propnexa-50/50 p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-propnexa-700">
                Listed Price
              </p>
              <p className="mt-1 font-display text-2xl font-bold text-slate-900">
                {formatInrPrice(property.price)}
              </p>
              {property.price_per_sqft && (
                <p className="mt-0.5 font-mono text-xs text-slate-600">
                  ₹{property.price_per_sqft.toLocaleString('en-IN')} / sq.ft
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-slate-200 p-3">
                <p className="text-slate-500">Configuration</p>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {property.bhk || property.property_type}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 p-3">
                <p className="text-slate-500 flex items-center gap-1">
                  <Ruler className="h-3 w-3" /> Built-up Area
                </p>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {property.built_up_area ? `${property.built_up_area} sq.ft` : '—'}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 p-3">
                <p className="text-slate-500">Carpet Area</p>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {property.carpet_area ? `${property.carpet_area} sq.ft` : '—'}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 p-3">
                <p className="text-slate-500">Furnishing</p>
                <p className="mt-0.5 font-semibold text-slate-900">
                  {property.furnishing_status || '—'}
                </p>
              </div>
            </div>

            <div className="space-y-2 rounded-xl border border-slate-200 p-3.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-slate-500">
                  <CalendarClock className="h-3.5 w-3.5" /> Possession
                </span>
                <span className="font-semibold text-slate-900">
                  {property.possession_status}
                  {property.possession_date ? ` (${property.possession_date})` : ''}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-slate-500">
                  <FileBadge2 className="h-3.5 w-3.5" /> RERA ID
                </span>
                <span className="font-mono font-semibold text-slate-800">
                  {property.rera_number || 'Not specified'}
                </span>
              </div>
              {property.developer_name && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Developer</span>
                  <span className="font-semibold text-slate-900">
                    {property.developer_name}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Description & Amenities */}
        <div className="space-y-4 border-t border-slate-100 p-6">
          {property.full_address && (
            <p className="text-xs text-slate-600">
              <span className="font-semibold text-slate-800">Address:</span>{' '}
              {property.full_address}
            </p>
          )}
          {property.description && (
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Description
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-700">
                {property.description}
              </p>
            </div>
          )}
          {amenities.length > 0 && (
            <div>
              <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <Sparkles className="h-3.5 w-3.5 text-propnexa-600" /> Amenities
              </h3>
              <div className="mt-2 flex flex-wrap gap-2">
                {amenities.map((a) => (
                  <span
                    key={a}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                  >
                    {a}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Similar Properties Suggestions */}
          <div className="border-t border-slate-100 pt-5">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-display text-sm font-bold text-slate-900">
                  Similar Properties in {property.city}
                </h3>
                <p className="text-xs text-slate-500">
                  Matches based on configuration, locality, and price range.
                </p>
              </div>
              {loadingSimilar && (
                <div className="flex items-center gap-1 text-xs text-slate-400">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-propnexa-600" />
                  Finding matches...
                </div>
              )}
            </div>

            {!loadingSimilar && similarProperties.length === 0 && (
              <p className="mt-3 text-xs text-slate-400 italic">
                No similar properties found matching this configuration.
              </p>
            )}

            {!loadingSimilar && similarProperties.length > 0 && (
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {similarProperties.map((sim) => (
                  <div
                    key={sim.id}
                    className="group relative flex flex-col justify-between overflow-hidden rounded-xl border border-slate-200 bg-slate-50/50 p-2.5 transition hover:border-propnexa-300 hover:bg-white hover:shadow-xs"
                  >
                    <div className="space-y-1.5">
                      <div className="relative aspect-video w-full overflow-hidden rounded-lg bg-slate-200">
                        {sim.images && sim.images[0] ? (
                          <img
                            src={resolvePropertyImageUrl(sim.images[0].image_url)}
                            alt={sim.property_title}
                            className="h-full w-full object-cover group-hover:scale-105 transition duration-300"
                          />
                        ) : (
                          <div className="flex h-full items-center justify-center text-slate-400">
                            <Building2 className="h-6 w-6" />
                          </div>
                        )}
                        <span className="absolute bottom-1 right-1 rounded bg-slate-900/80 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                          {formatInrPrice(sim.price)}
                        </span>
                      </div>
                      <p className="font-semibold text-slate-900 line-clamp-1 text-xs">
                        {sim.property_title}
                      </p>
                      <p className="text-[11px] text-slate-500 line-clamp-1">
                        {sim.bhk || sim.property_type} · {sim.locality}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        if (onSelectProperty) {
                          onSelectProperty(sim);
                        }
                      }}
                      className="mt-2.5 inline-flex w-full items-center justify-center gap-1 rounded-lg border border-slate-200 bg-white py-1 text-[11px] font-semibold text-propnexa-700 hover:bg-propnexa-50"
                    >
                      <ExternalLink className="h-3 w-3" />
                      View Listing
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
