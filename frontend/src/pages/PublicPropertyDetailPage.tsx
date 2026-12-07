import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Bath,
  BedDouble,
  Building2,
  CalendarClock,
  Car,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  FileText,
  Film,
  Heart,
  Layers,
  Loader2,
  Mail,
  MapPin,
  Maximize2,
  Phone,
  PhoneCall,
  Send,
  ShieldCheck,
} from 'lucide-react';
import { getCategoryFallbackImage, MarketplacePropertyCard } from '../components/MarketplacePropertyCard';
import { formatInrPrice } from '../components/PropertyDetailsModal';
import { PublicLayout } from '../components/PublicLayout';
import { WhatsAppIcon } from '../components/WhatsAppIcon';
import { useAuth } from '../contexts/AuthContext';
import { API_BASE_URL, apiClient } from '../services/api';
import type { PublicPropertyDetailResponse } from '../types';

const SLOTS = ['09:00', '10:30', '13:00', '14:30', '16:00'];

function resolvePublicMediaUrl(rawUrl: string): string {
  if (rawUrl.startsWith('data:') || rawUrl.startsWith('http://') || rawUrl.startsWith('https://')) {
    return rawUrl;
  }
  const normalized = rawUrl.startsWith('/api/properties/media/')
    ? rawUrl.replace('/api/properties/media/', '/api/public/properties/media/')
    : rawUrl;
  const origin = API_BASE_URL.replace(/\/api\/?$/, '');
  return `${origin}${normalized}`;
}

export const PublicPropertyDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();

  const [detail, setDetail] = useState<PublicPropertyDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [imgIdx, setImgIdx] = useState(0);
  const [isSaved, setIsSaved] = useState(false);

  // Action Tab State
  const [actionTab, setActionTab] = useState<'enquiry' | 'callback' | 'visit'>('enquiry');
  const [fullName, setFullName] = useState(user?.name || '');
  const [email, setEmail] = useState(user?.email || '');
  const [phone, setPhone] = useState('');
  const [message, setMessage] = useState('');
  const [visitDate, setVisitDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return d.toISOString().slice(0, 10);
  });
  const [visitTime, setVisitTime] = useState('10:30');
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(
    null
  );

  useEffect(() => {
    if (user) {
      if (!fullName) setFullName(user.name);
      if (!email) setEmail(user.email);
    }
  }, [user]);

  useEffect(() => {
    const propId = Number(id);
    if (!propId || Number.isNaN(propId)) {
      setError('Invalid property ID.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    setImgIdx(0);
    apiClient
      .getPublicPropertyDetail(propId)
      .then((res: PublicPropertyDetailResponse) => {
        setDetail(res);
        document.title = `${res.property.property_title} | PropNexa`;
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Property unavailable.');
      })
      .finally(() => setLoading(false));

    if (isAuthenticated && user?.role === 'buyer') {
      apiClient
        .getBuyerSavedProperties()
        .then((saved) => setIsSaved(saved.some((p) => p.id === propId)))
        .catch(() => {});
    }
  }, [id, isAuthenticated, user?.role]);

  const handleToggleSave = async () => {
    if (!detail) return;
    if (!isAuthenticated || user?.role !== 'buyer') {
      navigate('/login', {
        state: {
          from: `/properties/${detail.property.id}`,
          successMessage: 'Please sign in with your User account to save properties.',
        },
      });
      return;
    }
    if (isSaved) {
      await apiClient.unsaveProperty(detail.property.id);
      setIsSaved(false);
    } else {
      await apiClient.saveProperty(detail.property.id);
      setIsSaved(true);
    }
  };

  const handleActionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    if (!isAuthenticated) {
      navigate('/login', {
        state: {
          from: `/properties/${detail.property.id}`,
          successMessage: 'Please sign in with your User account to send enquiries or book site visits.',
        },
      });
      return;
    }
    setSubmitting(true);
    setFeedback(null);
    try {
      if (actionTab === 'visit') {
        const res = await apiClient.schedulePublicSiteVisit({
          property_id: detail.property.id,
          full_name: fullName.trim(),
          email: email.trim() || undefined,
          phone_number: phone.trim(),
          scheduled_date: visitDate,
          scheduled_time: visitTime,
          notes: message.trim() || undefined,
        });
        setFeedback({
          type: 'success',
          text: `Site visit request submitted for ${res.scheduled_date} at ${res.scheduled_time} (Status: ${res.status}).`,
        });
      } else {
        const res = await apiClient.submitPublicEnquiry({
          property_id: detail.property.id,
          enquiry_type: actionTab,
          full_name: fullName.trim(),
          email: email.trim() || undefined,
          phone_number: phone.trim(),
          message: message.trim() || undefined,
        });
        setFeedback({ type: 'success', text: res.message });
      }
      setMessage('');
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to submit request.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <PublicLayout>
        <div className="flex h-96 items-center justify-center">
          <Loader2 className="h-7 w-7 animate-spin text-propnexa-600" />
        </div>
      </PublicLayout>
    );
  }

  if (error || !detail) {
    return (
      <PublicLayout>
        <div className="mx-auto max-w-3xl px-4 py-16 text-center space-y-4">
          <Building2 className="mx-auto h-12 w-12 text-slate-300" />
          <h1 className="text-xl font-bold text-slate-900">Property Not Found</h1>
          <p className="text-xs text-slate-500">
            {error || 'This listing may have been unpublished or removed.'}
          </p>
          <Link
            to="/properties"
            className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-bold text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Browse Published Properties
          </Link>
        </div>
      </PublicLayout>
    );
  }

  const prop = detail.property;
  const categoryFallback = getCategoryFallbackImage(prop.property_type);
  const validPropImages = (prop.images || []).filter(
    (i) => i.image_url && !i.image_url.startsWith('data:image/svg+xml')
  );
  const images = validPropImages.length
    ? validPropImages.map((i) => ({ url: resolvePublicMediaUrl(i.image_url), caption: i.caption }))
    : [
        {
          url: categoryFallback,
          caption: prop.property_title,
        },
        {
          url: '/property-photos/amenities/amenities_01.jpg',
          caption: 'Representative interior living view',
        },
      ];
  const currentImg = images[imgIdx] || images[0];
  const videos = (prop.media_assets || []).filter((m) => m.media_type === 'video');
  const floorPlans = (prop.media_assets || []).filter((m) => m.media_type === 'floor_plan');
  const brochures = (prop.media_assets || []).filter(
    (m) => m.media_type === 'brochure' || m.media_type === 'document'
  );
  const priceDisplay =
    prop.listing_purpose === 'rent' ? `${formatInrPrice(prop.price)} / month` : formatInrPrice(prop.price);

  const waClean = detail.agency.whatsapp_number?.replace(/[^\d]/g, '');

  return (
    <PublicLayout agency={detail.agency}>
      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
        {/* Top Breadcrumb + Save */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/properties"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-propnexa-700"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Property Search
          </Link>

          <button
            type="button"
            onClick={() => void handleToggleSave()}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-bold transition ${
              isSaved
                ? 'border-rose-200 bg-rose-50 text-rose-700'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Heart className={`h-4 w-4 ${isSaved ? 'fill-current text-rose-600' : ''}`} />
            {isSaved ? 'Saved Property' : 'Save Property'}
          </button>
        </div>

        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          {/* Left 8 Columns: Gallery, Specs, Media, Map */}
          <div className="lg:col-span-8 space-y-6">
            {/* Gallery */}
            <div className="rounded-3xl border border-slate-200 bg-white overflow-hidden shadow-card">
              <div className="relative h-72 sm:h-[420px] bg-slate-900">
                <img
                  src={currentImg.url}
                  alt={currentImg.caption || prop.property_title}
                  onError={(e) => {
                    if (!e.currentTarget.dataset.fallbackApplied) {
                      e.currentTarget.dataset.fallbackApplied = '1';
                      e.currentTarget.src = categoryFallback;
                    }
                  }}
                  className="h-full w-full object-cover"
                />
                {images.length > 1 && (
                  <>
                    <button
                      type="button"
                      onClick={() =>
                        setImgIdx((idx) => (idx - 1 + images.length) % images.length)
                      }
                      aria-label="Previous image"
                      className="absolute left-3 top-1/2 -translate-y-1/2 flex h-9 w-9 items-center justify-center rounded-full bg-white/90 text-slate-800 shadow-md hover:bg-white"
                    >
                      <ChevronLeft className="h-5 w-5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setImgIdx((idx) => (idx + 1) % images.length)}
                      aria-label="Next image"
                      className="absolute right-3 top-1/2 -translate-y-1/2 flex h-9 w-9 items-center justify-center rounded-full bg-white/90 text-slate-800 shadow-md hover:bg-white"
                    >
                      <ChevronRight className="h-5 w-5" />
                    </button>
                  </>
                )}
                <div className="absolute top-4 left-4 flex flex-wrap gap-2">
                  <span className="rounded-full bg-slate-950/85 px-3 py-1 text-[11px] font-bold uppercase text-white">
                    {prop.listing_purpose === 'rent' ? 'For Rent' : 'For Sale'}
                  </span>
                  <span className="rounded-full bg-white/95 px-3 py-1 text-[11px] font-bold text-slate-900">
                    {prop.property_status}
                  </span>
                  {prop.is_demo && (
                    <span className="rounded-full bg-purple-700 px-3 py-1 text-[11px] font-bold text-white">
                      Sample / Demo Listing
                    </span>
                  )}
                </div>
              </div>

              {images.length > 1 && (
                <div className="flex gap-2 overflow-x-auto p-3 bg-slate-50 border-t border-slate-100">
                  {images.map((im, i) => (
                    <button
                      key={`${im.url}-${i}`}
                      type="button"
                      onClick={() => setImgIdx(i)}
                      className={`h-16 w-24 shrink-0 overflow-hidden rounded-xl border-2 transition ${
                        i === imgIdx ? 'border-propnexa-600' : 'border-transparent opacity-70 hover:opacity-100'
                      }`}
                    >
                      <img
                        src={im.url}
                        alt={im.caption || prop.property_title}
                        loading="lazy"
                        onError={(e) => {
                          if (!e.currentTarget.dataset.fallbackApplied) {
                            e.currentTarget.dataset.fallbackApplied = '1';
                            e.currentTarget.src = categoryFallback;
                          }
                        }}
                        className="h-full w-full object-cover"
                      />
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Title & Key Metrics */}
            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 border-b border-slate-100 pb-5">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-propnexa-700">
                    <span>{prop.property_type}</span>
                    <span>·</span>
                    <span>{prop.project_name}</span>
                    {prop.developer_name && (
                      <>
                        <span>·</span>
                        <span className="text-slate-500">By {prop.developer_name}</span>
                      </>
                    )}
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                    {prop.property_title}
                  </h1>
                  <p className="flex items-center gap-1.5 text-xs text-slate-600">
                    <MapPin className="h-4 w-4 text-propnexa-600 shrink-0" />
                    {prop.full_address || `${prop.locality}, ${prop.city}`}
                  </p>
                </div>

                <div className="sm:text-right shrink-0">
                  <p className="text-2xl sm:text-3xl font-extrabold text-propnexa-700">
                    {priceDisplay}
                  </p>
                  {prop.price_per_sqft && (
                    <p className="text-xs text-slate-500">
                      ₹{prop.price_per_sqft.toLocaleString('en-IN')} / sq ft
                    </p>
                  )}
                </div>
              </div>

              {/* Spec Tiles */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {prop.bhk && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500 flex items-center gap-1">
                      <BedDouble className="h-3.5 w-3.5" /> Configuration
                    </p>
                    <p className="mt-1 text-sm font-bold text-slate-900">{prop.bhk}</p>
                  </div>
                )}
                {prop.bathrooms !== null && prop.bathrooms !== undefined && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500 flex items-center gap-1">
                      <Bath className="h-3.5 w-3.5" /> Bathrooms
                    </p>
                    <p className="mt-1 text-sm font-bold text-slate-900">{prop.bathrooms}</p>
                  </div>
                )}
                {prop.built_up_area && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500 flex items-center gap-1">
                      <Maximize2 className="h-3.5 w-3.5" /> Built-up Area
                    </p>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {prop.built_up_area.toLocaleString('en-IN')} sq ft
                    </p>
                  </div>
                )}
                {prop.carpet_area && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500 flex items-center gap-1">
                      <Layers className="h-3.5 w-3.5" /> Carpet Area
                    </p>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {prop.carpet_area.toLocaleString('en-IN')} sq ft
                    </p>
                  </div>
                )}
                {prop.furnishing_status && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500">Furnishing</p>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {prop.furnishing_status}
                    </p>
                  </div>
                )}
                {prop.parking && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500 flex items-center gap-1">
                      <Car className="h-3.5 w-3.5" /> Parking
                    </p>
                    <p className="mt-1 text-sm font-bold text-slate-900">{prop.parking}</p>
                  </div>
                )}
                {(prop.floor_number || prop.total_floors) && (
                  <div className="rounded-2xl bg-slate-50 p-3">
                    <p className="text-[11px] text-slate-500">Floor</p>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {prop.floor_number ?? '-'} / {prop.total_floors ?? '-'}
                    </p>
                  </div>
                )}
                <div className="rounded-2xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">Possession</p>
                  <p className="mt-1 text-sm font-bold text-slate-900">
                    {prop.possession_status}
                    {prop.possession_date ? ` (${prop.possession_date})` : ''}
                  </p>
                </div>
              </div>

              {prop.rera_number && (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-semibold text-emerald-800">
                  <ShieldCheck className="h-4 w-4 shrink-0" />
                  <span>RERA Registration: {prop.rera_number}</span>
                </div>
              )}

              {prop.description && (
                <div>
                  <h2 className="text-sm font-bold text-slate-900 mb-2">About This Property</h2>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed whitespace-pre-line">
                    {prop.description}
                  </p>
                </div>
              )}

              {prop.amenities?.length > 0 && (
                <div>
                  <h2 className="text-sm font-bold text-slate-900 mb-2.5">Amenities & Features</h2>
                  <div className="flex flex-wrap gap-2">
                    {prop.amenities.map((am) => (
                      <span
                        key={am}
                        className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 text-propnexa-600" />
                        {am}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Videos, Floor Plans & Brochures */}
            {(videos.length > 0 || floorPlans.length > 0 || brochures.length > 0 || detail.documents.length > 0) && (
              <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
                <h2 className="text-base font-bold text-slate-900">
                  Videos, Floor Plans & Brochures
                </h2>
                {videos.map((v) => (
                  <div key={v.id} className="space-y-2">
                    <p className="flex items-center gap-1.5 text-xs font-bold text-slate-700">
                      <Film className="h-4 w-4 text-propnexa-600" />
                      {v.title}
                    </p>
                    <video
                      controls
                      src={resolvePublicMediaUrl(v.file_url)}
                      className="w-full rounded-2xl border border-slate-200 max-h-80 bg-black"
                    />
                  </div>
                ))}

                {floorPlans.length > 0 && (
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {floorPlans.map((fp) => (
                      <div key={fp.id} className="rounded-2xl border border-slate-200 p-3 space-y-2">
                        <p className="text-xs font-bold text-slate-800">{fp.title}</p>
                        {fp.mime_type?.startsWith('image/') ? (
                          <img
                            src={resolvePublicMediaUrl(fp.file_url)}
                            alt={fp.title}
                            className="rounded-xl max-h-56 w-full object-contain bg-slate-50"
                          />
                        ) : (
                          <a
                            href={resolvePublicMediaUrl(fp.file_url)}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 text-xs font-semibold text-propnexa-700 hover:underline"
                          >
                            <Download className="h-3.5 w-3.5" />
                            View Floor Plan
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {(brochures.length > 0 || detail.documents.length > 0) && (
                  <div className="space-y-2">
                    {brochures.map((b) => (
                      <a
                        key={b.id}
                        href={resolvePublicMediaUrl(b.file_url)}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                      >
                        <span className="inline-flex items-center gap-2">
                          <FileText className="h-4 w-4 text-propnexa-600" />
                          {b.title}
                        </span>
                        <Download className="h-4 w-4 text-slate-500" />
                      </a>
                    ))}
                    {detail.documents.map((d) => (
                      <div
                        key={d.id}
                        className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-700"
                      >
                        <span className="inline-flex items-center gap-2 font-semibold">
                          <FileText className="h-4 w-4 text-propnexa-600" />
                          {d.title} ({d.category})
                        </span>
                        <span className="text-[11px] text-slate-500">Indexed in AI Assistant</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Location Map */}
            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-bold text-slate-900">Location & Neighbourhood</h2>
                <a
                  href={`https://www.openstreetmap.org/search?query=${encodeURIComponent(
                    `${prop.locality}, ${prop.city}`
                  )}`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-semibold text-propnexa-700 hover:underline"
                >
                  Open Full Map
                </a>
              </div>
              {prop.latitude && prop.longitude ? (
                <iframe
                  title="Property Location Map"
                  className="h-64 w-full rounded-2xl border border-slate-200"
                  src={`https://www.openstreetmap.org/export/embed.html?bbox=${
                    prop.longitude - 0.015
                  }%2C${prop.latitude - 0.015}%2C${prop.longitude + 0.015}%2C${
                    prop.latitude + 0.015
                  }&layer=mapnik&marker=${prop.latitude}%2C${prop.longitude}`}
                />
              ) : (
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 text-xs text-slate-600">
                  Location: <span className="font-semibold text-slate-900">{prop.locality}, {prop.city}</span>
                  {prop.full_address ? ` — ${prop.full_address}` : ''}
                </div>
              )}
            </div>
          </div>

          {/* Right 4 Columns: Agency Contact, Enquiry, Callback, Site Visit, WhatsApp */}
          <div className="lg:col-span-4">
            <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-card space-y-4 sticky top-20">
              <div className="border-b border-slate-100 pb-3">
                <p className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
                  {detail.agency.agency_name}
                </p>
                <h2 className="text-base font-extrabold text-slate-900 mt-0.5">
                  Interested in This Property?
                </h2>
                <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-600">
                  {detail.agency.phone && (
                    <span className="inline-flex items-center gap-1">
                      <Phone className="h-3.5 w-3.5 text-propnexa-600" />
                      {detail.agency.phone}
                    </span>
                  )}
                  {detail.agency.email && (
                    <span className="inline-flex items-center gap-1">
                      <Mail className="h-3.5 w-3.5 text-propnexa-600" />
                      {detail.agency.email}
                    </span>
                  )}
                </div>
              </div>

              {/* Tabs */}
              <div className="grid grid-cols-3 gap-1 rounded-xl bg-slate-100 p-1">
                {[
                  { id: 'enquiry', label: 'Enquire' },
                  { id: 'callback', label: 'Callback' },
                  { id: 'visit', label: 'Site Visit' },
                ].map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => {
                      setActionTab(t.id as any);
                      setFeedback(null);
                    }}
                    className={`rounded-lg py-1.5 text-xs font-bold transition ${
                      actionTab === t.id
                        ? 'bg-white text-slate-900 shadow-xs'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              {feedback && (
                <div
                  className={`rounded-xl border p-3 text-xs font-medium ${
                    feedback.type === 'success'
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                      : 'border-rose-200 bg-rose-50 text-rose-800'
                  }`}
                >
                  {feedback.text}
                </div>
              )}

              <form onSubmit={handleActionSubmit} className="space-y-3">
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Full Name *"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="text"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="Phone Number *"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email Address"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />

                {actionTab === 'visit' && (
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="date"
                      required
                      value={visitDate}
                      onChange={(e) => setVisitDate(e.target.value)}
                      className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                    />
                    <select
                      value={visitTime}
                      onChange={(e) => setVisitTime(e.target.value)}
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                    >
                      {SLOTS.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <textarea
                  rows={3}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder={
                    actionTab === 'visit'
                      ? 'Preferred pickup / visit notes...'
                      : actionTab === 'callback'
                      ? 'Best time to call you back...'
                      : 'Ask about pricing, payment plan, or floor plans...'
                  }
                  className="w-full rounded-xl border border-slate-200 p-3 text-xs"
                />

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-propnexa-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {submitting ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : actionTab === 'visit' ? (
                    <CalendarClock className="h-4 w-4" />
                  ) : actionTab === 'callback' ? (
                    <PhoneCall className="h-4 w-4" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                  {actionTab === 'visit'
                    ? 'Schedule Site Visit'
                    : actionTab === 'callback'
                    ? 'Request Callback'
                    : 'Send Enquiry'}
                </button>
              </form>

              {detail.agency.whatsapp_configured && waClean && (
                <a
                  href={`https://wa.me/${waClean}?text=${encodeURIComponent(
                    `Hi, I am interested in ${prop.property_title} (${prop.locality}, ${prop.city}) on PropNexa.`
                  )}`}
                  target="_blank"
                  rel="noreferrer"
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-xs font-bold text-emerald-800 hover:bg-emerald-100"
                >
                  <WhatsAppIcon className="h-4 w-4 text-emerald-600" />
                  WhatsApp Enquiry
                </a>
              )}
            </div>
          </div>
        </div>

        {/* Similar Properties */}
        {detail.similar_properties.length > 0 && (
          <section className="pt-6 border-t border-slate-200 space-y-4">
            <h2 className="text-xl font-extrabold text-slate-900">Similar Properties Nearby</h2>
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {detail.similar_properties.map((sp) => (
                <MarketplacePropertyCard key={sp.id} property={sp} />
              ))}
            </div>
          </section>
        )}
      </div>
    </PublicLayout>
  );
};
