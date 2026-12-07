import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Building2,
  CalendarClock,
  CheckCircle2,
  Heart,
  ImagePlus,
  KeyRound,
  Loader2,
  MessageSquare,
  PlusCircle,
  Search,
  Send,
  Tag,
  Trash2,
} from 'lucide-react';
import { BuyerShell } from '../components/BuyerShell';
import { MarketplacePropertyCard } from '../components/MarketplacePropertyCard';
import { useAuth } from '../contexts/AuthContext';
import { useVoicePreferences } from '../hooks/useVoicePreferences';
import { apiClient } from '../services/api';
import { PublicAIDiscoveryPage } from './PublicAIDiscoveryPage';
import type {
  Appointment,
  BuyerEnquiryItem,
  BuyerOverviewResponse,
  PropertyItem,
  SavedSearchItem,
} from '../types';

export type BuyerTab =
  | 'overview'
  | 'properties'
  | 'saved'
  | 'enquiries'
  | 'bookings'
  | 'appointments'
  | 'searches'
  | 'sell'
  | 'rent'
  | 'submissions'
  | 'ai-assistant'
  | 'voice-agent'
  | 'profile'
  | 'settings';

const PROPERTY_TYPES = [
  'Apartment',
  'Villa',
  'Independent House',
  'Penthouse',
  'Residential Plot',
  'Plot',
  'Agricultural Land',
  'Commercial Property',
  'Office Space',
  'Shop',
];

const CITIES = [
  'Hyderabad',
  'Bengaluru',
  'Mumbai',
  'Pune',
  'Chennai',
  'Delhi NCR',
  'Visakhapatnam',
  'Vijayawada',
];

const bookingBadgeClass = (status: string) => {
  const s = (status || '').toLowerCase();
  if (s === 'confirmed') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (s === 'rescheduled') return 'bg-sky-50 text-sky-700 border-sky-200';
  if (s === 'completed') return 'bg-indigo-50 text-indigo-700 border-indigo-200';
  if (s === 'cancelled') return 'bg-rose-50 text-rose-700 border-rose-200';
  return 'bg-amber-50 text-amber-800 border-amber-200';
};

const approvalBadgeClass = (status: string) => {
  const s = (status || '').toLowerCase();
  if (s === 'approved') return 'bg-emerald-50 text-emerald-700';
  if (s === 'rejected') return 'bg-rose-50 text-rose-700';
  if (s === 'info_requested') return 'bg-sky-50 text-sky-700';
  return 'bg-amber-50 text-amber-800';
};

export const BuyerPortalPage: React.FC<{ tab: BuyerTab }> = ({ tab }) => {
  const { user, updateUser } = useAuth();
  const navigate = useNavigate();
  const { preferences, updatePreferences } = useVoicePreferences();

  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState<BuyerOverviewResponse | null>(null);
  const [saved, setSaved] = useState<PropertyItem[]>([]);
  const [enquiries, setEnquiries] = useState<BuyerEnquiryItem[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [searches, setSearches] = useState<SavedSearchItem[]>([]);
  const [submissions, setSubmissions] = useState<PropertyItem[]>([]);

  // All Properties explorer inside portal
  const [catalog, setCatalog] = useState<PropertyItem[]>([]);
  const [catalogTotal, setCatalogTotal] = useState(0);
  const [catalogPage, setCatalogPage] = useState(1);
  const [catalogTotalPages, setCatalogTotalPages] = useState(1);
  const [catalogQuery, setCatalogQuery] = useState('');
  const [catalogCity, setCatalogCity] = useState('all');
  const [catalogPurpose, setCatalogPurpose] = useState<'all' | 'buy' | 'rent'>('all');
  const [catalogCategory, setCatalogCategory] = useState<'all' | 'residential' | 'commercial' | 'plots_land'>('all');
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());

  // Inline Enquiry form
  const [enquiryOptions, setEnquiryOptions] = useState<PropertyItem[]>([]);
  const [enquiryPropertyId, setEnquiryPropertyId] = useState<string>('');
  const [enquiryType, setEnquiryType] = useState<'enquiry' | 'callback' | 'contact'>('enquiry');
  const [enquiryPhone, setEnquiryPhone] = useState('');
  const [enquiryCity, setEnquiryCity] = useState('');
  const [enquiryBudget, setEnquiryBudget] = useState('');
  const [enquiryMessage, setEnquiryMessage] = useState('');
  const [sendingEnquiry, setSendingEnquiry] = useState(false);

  // Inline Booking / Site Visit form
  const [bookingPropertyId, setBookingPropertyId] = useState<string>('');
  const [bookingPhone, setBookingPhone] = useState('');
  const [bookingDate, setBookingDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return d.toISOString().slice(0, 10);
  });
  const [bookingTime, setBookingTime] = useState('11:00');
  const [bookingNotes, setBookingNotes] = useState('');
  const [submittingBooking, setSubmittingBooking] = useState(false);

  // Sell / Rent Property Submission form
  const [listingTitle, setListingTitle] = useState('');
  const [projectName, setProjectName] = useState('');
  const [propertyType, setPropertyType] = useState('Apartment');
  const [bhk, setBhk] = useState('3 BHK');
  const [bathrooms, setBathrooms] = useState('2');
  const [builtUpArea, setBuiltUpArea] = useState('1450');
  const [price, setPrice] = useState('');
  const [city, setCity] = useState('Hyderabad');
  const [locality, setLocality] = useState('');
  const [fullAddress, setFullAddress] = useState('');
  const [furnishing, setFurnishing] = useState('Semi-Furnished');
  const [parking, setParking] = useState('1 Covered');
  const [possessionStatus, setPossessionStatus] = useState<'Ready to Move' | 'Under Construction' | 'New Launch'>('Ready to Move');
  const [reraNumber, setReraNumber] = useState('');
  const [amenitiesText, setAmenitiesText] = useState('Lift, Parking, Security, Power Backup');
  const [description, setDescription] = useState('');
  const [ownerPhone, setOwnerPhone] = useState('');
  const [uploadedPhotos, setUploadedPhotos] = useState<
    Array<{ filename: string; mime_type: string; content_base64: string; caption?: string; is_primary?: boolean }>
  >([]);
  const [submittingProperty, setSubmittingProperty] = useState(false);

  // Profile / Password forms
  const [profileName, setProfileName] = useState(user?.name || '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const loadCatalog = async (pageNum = catalogPage) => {
    const res = await apiClient.getPublicProperties({
      q: catalogQuery.trim() || undefined,
      city: catalogCity !== 'all' ? catalogCity : undefined,
      listing_purpose: catalogPurpose !== 'all' ? catalogPurpose : undefined,
      property_category: catalogCategory !== 'all' ? catalogCategory : undefined,
      page: pageNum,
      page_size: 12,
    });
    setCatalog(res.items || []);
    setCatalogTotal(res.total || 0);
    setCatalogTotalPages(res.total_pages || 1);
  };

  const loadSection = async () => {
    if (tab === 'ai-assistant' || tab === 'voice-agent' || tab === 'profile' || tab === 'settings') {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      if (tab === 'overview') {
        setOverview(await apiClient.getBuyerOverview());
      } else if (tab === 'properties') {
        const [, savedList] = await Promise.all([
          loadCatalog(catalogPage),
          apiClient.getBuyerSavedProperties(),
        ]);
        setSavedIds(new Set(savedList.map((p) => p.id)));
      } else if (tab === 'saved') {
        const [savedRes, searchRes] = await Promise.all([
          apiClient.getBuyerSavedProperties(),
          apiClient.getBuyerSavedSearches(),
        ]);
        setSaved(savedRes);
        setSearches(searchRes);
      } else if (tab === 'searches') {
        setSearches(await apiClient.getBuyerSavedSearches());
      } else if (tab === 'enquiries') {
        const [enqRes, propRes] = await Promise.all([
          apiClient.getBuyerEnquiries(),
          apiClient.getPublicProperties({ page: 1, page_size: 30 }),
        ]);
        setEnquiries(enqRes);
        setEnquiryOptions(propRes.items || []);
      } else if (tab === 'bookings' || tab === 'appointments') {
        const [apptRes, propRes] = await Promise.all([
          apiClient.getBuyerAppointments(),
          apiClient.getPublicProperties({ page: 1, page_size: 30 }),
        ]);
        setAppointments(apptRes);
        setEnquiryOptions(propRes.items || []);
      } else if (tab === 'submissions') {
        setSubmissions(await apiClient.getBuyerSubmissions());
      } else if (tab === 'sell' || tab === 'rent') {
        setPrice(tab === 'rent' ? '32000' : '8500000');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    document.title = 'User Portal | PropNexa';
    setFeedback(null);
    void loadSection();
  }, [tab]);

  useEffect(() => {
    if (tab === 'properties') {
      void loadCatalog(catalogPage);
    }
  }, [catalogPage, catalogCity, catalogPurpose, catalogCategory]);

  const handleToggleCatalogSave = async (propertyId: number) => {
    if (savedIds.has(propertyId)) {
      await apiClient.unsaveProperty(propertyId);
      setSavedIds((prev) => {
        const next = new Set(prev);
        next.delete(propertyId);
        return next;
      });
    } else {
      await apiClient.saveProperty(propertyId);
      setSavedIds((prev) => new Set(prev).add(propertyId));
    }
  };

  const handleUnsave = async (propertyId: number) => {
    await apiClient.unsaveProperty(propertyId);
    setSaved((prev) => prev.filter((p) => p.id !== propertyId));
    if (overview) {
      setOverview({
        ...overview,
        saved_count: Math.max(0, overview.saved_count - 1),
        recent_saved: overview.recent_saved.filter((p) => p.id !== propertyId),
      });
    }
  };

  const handleSubmitEnquiry = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    setSendingEnquiry(true);
    try {
      await apiClient.submitPublicEnquiry({
        property_id: enquiryPropertyId ? Number(enquiryPropertyId) : undefined,
        enquiry_type: enquiryType,
        full_name: user?.name || 'PropNexa User',
        email: user?.email,
        phone_number: enquiryPhone.trim(),
        preferred_city: enquiryCity.trim() || undefined,
        budget_max: enquiryBudget ? Number(enquiryBudget) : undefined,
        message: enquiryMessage.trim() || undefined,
      });
      setEnquiryMessage('');
      setEnquiryPropertyId('');
      setEnquiries(await apiClient.getBuyerEnquiries());
      setFeedback({ type: 'success', text: 'Your enquiry has been sent to the PropNexa team.' });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to send enquiry.',
      });
    } finally {
      setSendingEnquiry(false);
    }
  };

  const handleBookVisit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    setSubmittingBooking(true);
    try {
      await apiClient.schedulePublicSiteVisit({
        property_id: bookingPropertyId ? Number(bookingPropertyId) : undefined,
        full_name: user?.name || 'PropNexa User',
        email: user?.email,
        phone_number: bookingPhone.trim(),
        scheduled_date: bookingDate,
        scheduled_time: bookingTime,
        notes: bookingNotes.trim() || undefined,
      });
      setBookingNotes('');
      setAppointments(await apiClient.getBuyerAppointments());
      setFeedback({
        type: 'success',
        text: 'Site visit requested with Pending status. Our team will confirm shortly.',
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to schedule site visit.',
      });
    } finally {
      setSubmittingBooking(false);
    }
  };

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []).slice(0, 5);
    const loaded: typeof uploadedPhotos = [];
    for (let i = 0; i < files.length; i += 1) {
      const f = files[i];
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(new Error('Failed to read file'));
        reader.readAsDataURL(f);
      });
      const base64 = dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl;
      loaded.push({
        filename: f.name,
        mime_type: f.type || 'image/jpeg',
        content_base64: base64,
        is_primary: i === 0,
      });
    }
    setUploadedPhotos(loaded);
  };

  const handleSubmitPropertyListing = async (e: React.FormEvent, purpose: 'buy' | 'rent') => {
    e.preventDefault();
    setFeedback(null);
    setSubmittingProperty(true);
    try {
      await apiClient.submitOwnerProperty({
        property_title: listingTitle.trim(),
        project_name: projectName.trim() || undefined,
        property_type: propertyType,
        listing_purpose: purpose,
        bhk: bhk.trim() || undefined,
        bathrooms: bathrooms ? Number(bathrooms) : undefined,
        built_up_area: builtUpArea ? Number(builtUpArea) : undefined,
        price: Number(price),
        city: city.trim(),
        locality: locality.trim(),
        full_address: fullAddress.trim() || undefined,
        furnishing_status: furnishing || undefined,
        parking: parking || undefined,
        possession_status: possessionStatus,
        rera_number: reraNumber.trim() || undefined,
        amenities: amenitiesText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        description: description.trim() || undefined,
        owner_name: user?.name || 'Property Owner',
        owner_email: user?.email || '',
        owner_phone: ownerPhone.trim(),
        images: uploadedPhotos,
      });
      setListingTitle('');
      setProjectName('');
      setLocality('');
      setFullAddress('');
      setDescription('');
      setUploadedPhotos([]);
      setFeedback({
        type: 'success',
        text: `Property submitted for ${purpose === 'rent' ? 'Rent' : 'Sale'}! Status is Pending Admin Approval.`,
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to submit property.',
      });
    } finally {
      setSubmittingProperty(false);
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      const updated = await apiClient.updateBuyerProfile(profileName.trim());
      updateUser(updated);
      setFeedback({ type: 'success', text: 'Profile updated successfully.' });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to update profile.',
      });
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    try {
      await apiClient.changePassword(currentPassword, newPassword);
      setCurrentPassword('');
      setNewPassword('');
      setFeedback({ type: 'success', text: 'Password updated successfully.' });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to update password.',
      });
    }
  };

  return (
    <BuyerShell>
      {feedback && (
        <div
          className={`mb-4 flex items-center justify-between gap-2 rounded-xl border px-4 py-3 text-xs font-medium ${
            feedback.type === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{feedback.text}</span>
          </div>
          {(tab === 'sell' || tab === 'rent') && feedback.type === 'success' && (
            <Link to="/user/submissions" className="font-bold underline">
              View My Submissions
            </Link>
          )}
        </div>
      )}

      {tab === 'ai-assistant' ? (
        <PublicAIDiscoveryPage embeddedInBuyerPortal defaultMode="chat" />
      ) : tab === 'voice-agent' ? (
        <PublicAIDiscoveryPage embeddedInBuyerPortal defaultMode="voice" />
      ) : loading ? (
        <div className="flex h-64 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-propnexa-600" />
        </div>
      ) : tab === 'overview' && overview ? (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-xl font-extrabold text-slate-900">User Dashboard Overview</h1>
              <p className="text-xs text-slate-500">
                Browse verified properties, manage bookings, chat with AI, or list your property for sale or rent.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to="/user/properties"
                className="rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-propnexa-700"
              >
                Explore All Properties
              </Link>
              <Link
                to="/user/sell"
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Sell My Property
              </Link>
              <Link
                to="/user/rent"
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Rent My Property
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              { label: 'Saved Properties', val: overview.saved_count, to: '/user/saved', icon: Heart },
              { label: 'My Enquiries', val: overview.enquiries_count, to: '/user/enquiries', icon: MessageSquare },
              { label: 'My Bookings', val: overview.appointments_count, to: '/user/bookings', icon: CalendarClock },
              { label: 'Saved Searches', val: overview.searches_count, to: '/user/saved', icon: Search },
              { label: 'My Submissions', val: overview.submissions_count, to: '/user/submissions', icon: PlusCircle },
            ].map((k) => {
              const Icon = k.icon;
              return (
                <Link
                  key={k.label}
                  to={k.to}
                  className="rounded-2xl border border-slate-200 bg-white p-4 hover:border-propnexa-300 shadow-xs"
                >
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                    <span>{k.label}</span>
                    <Icon className="h-4 w-4 text-propnexa-600" />
                  </div>
                  <p className="mt-2 text-2xl font-extrabold text-slate-900">{k.val}</p>
                </Link>
              );
            })}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Recent Enquiries & Messages</h2>
                <Link to="/user/enquiries" className="text-xs font-semibold text-propnexa-700">
                  Manage
                </Link>
              </div>
              {overview.recent_enquiries.length === 0 ? (
                <p className="text-xs text-slate-500">No enquiries submitted yet.</p>
              ) : (
                overview.recent_enquiries.map((e) => (
                  <div key={e.id} className="rounded-xl bg-slate-50 p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between font-bold text-slate-800">
                      <span>{e.interested_property_title || 'General Agency Enquiry'}</span>
                      <span className="rounded-full bg-white px-2 py-0.5 text-[10px] border border-slate-200 uppercase">
                        {e.lead_status}
                      </span>
                    </div>
                    {e.notes && <p className="text-slate-600 line-clamp-2">{e.notes}</p>}
                  </div>
                ))
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">My Site Visit Bookings</h2>
                <Link to="/user/bookings" className="text-xs font-semibold text-propnexa-700">
                  View all
                </Link>
              </div>
              {overview.recent_appointments.length === 0 ? (
                <p className="text-xs text-slate-500">No site visits booked yet.</p>
              ) : (
                overview.recent_appointments.map((a) => (
                  <div key={a.id} className="rounded-xl bg-slate-50 p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between font-bold text-slate-800">
                      <span>{a.property_title || a.topic}</span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${bookingBadgeClass(
                          a.status
                        )}`}
                      >
                        {a.status}
                      </span>
                    </div>
                    <p className="text-slate-600">
                      {a.scheduled_date} at {a.scheduled_time}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      ) : tab === 'properties' ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-xl font-extrabold text-slate-900">
                All Properties ({catalogTotal})
              </h1>
              <p className="text-xs text-slate-500">
                Browse residential, commercial, plots, farmland, and rental listings across India.
              </p>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setCatalogPage(1);
                void loadCatalog(1);
              }}
              className="grid grid-cols-1 gap-2.5 sm:grid-cols-4"
            >
              <input
                type="text"
                value={catalogQuery}
                onChange={(e) => setCatalogQuery(e.target.value)}
                placeholder="Search title, locality, city..."
                className="sm:col-span-2 rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <select
                value={catalogCity}
                onChange={(e) => {
                  setCatalogCity(e.target.value);
                  setCatalogPage(1);
                }}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs bg-white"
              >
                <option value="all">All Cities</option>
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-bold text-white hover:bg-propnexa-700"
              >
                Search Listings
              </button>
            </form>

            <div className="flex flex-wrap gap-2">
              {(['all', 'buy', 'rent'] as const).map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => {
                    setCatalogPurpose(p);
                    setCatalogPage(1);
                  }}
                  className={`rounded-full px-3 py-1 text-[11px] font-bold ${
                    catalogPurpose === p
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  {p === 'all' ? 'Buy & Rent' : p === 'buy' ? 'For Sale' : 'For Rent'}
                </button>
              ))}
              {(['all', 'residential', 'commercial', 'plots_land'] as const).map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => {
                    setCatalogCategory(c);
                    setCatalogPage(1);
                  }}
                  className={`rounded-full px-3 py-1 text-[11px] font-bold ${
                    catalogCategory === c
                      ? 'bg-propnexa-600 text-white'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  {c === 'all'
                    ? 'All Categories'
                    : c === 'residential'
                    ? 'Residential'
                    : c === 'commercial'
                    ? 'Commercial'
                    : 'Plots & Land'}
                </button>
              ))}
            </div>
          </div>

          {catalog.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
              No properties match your filters.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {catalog.map((p) => (
                <MarketplacePropertyCard
                  key={p.id}
                  property={p}
                  isSaved={savedIds.has(p.id)}
                  onToggleSave={handleToggleCatalogSave}
                />
              ))}
            </div>
          )}

          {catalogTotalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-2">
              <button
                type="button"
                disabled={catalogPage <= 1}
                onClick={() => setCatalogPage((p) => Math.max(1, p - 1))}
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold disabled:opacity-50"
              >
                Previous
              </button>
              <span className="text-xs font-semibold text-slate-600">
                Page {catalogPage} of {catalogTotalPages}
              </span>
              <button
                type="button"
                disabled={catalogPage >= catalogTotalPages}
                onClick={() => setCatalogPage((p) => Math.min(catalogTotalPages, p + 1))}
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold disabled:opacity-50"
              >
                Next
              </button>
            </div>
          )}
        </div>
      ) : tab === 'saved' ? (
        <div className="space-y-8">
          <div className="space-y-4">
            <h1 className="text-xl font-extrabold text-slate-900">Saved Properties ({saved.length})</h1>
            {saved.length === 0 ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
                You have not saved any properties yet.{' '}
                <Link to="/user/properties" className="font-bold text-propnexa-700 hover:underline">
                  Explore All Properties
                </Link>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {saved.map((p) => (
                  <MarketplacePropertyCard
                    key={p.id}
                    property={p}
                    isSaved
                    onToggleSave={handleUnsave}
                  />
                ))}
              </div>
            )}
          </div>

          <div className="space-y-3">
            <h2 className="text-base font-extrabold text-slate-900">
              Saved Searches ({searches.length})
            </h2>
            {searches.length === 0 ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-6 text-xs text-slate-500">
                No saved searches yet. Use &quot;Save Search&quot; on the public property search page.
              </div>
            ) : (
              <div className="space-y-2.5">
                {searches.map((s) => (
                  <div
                    key={s.id}
                    className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 text-xs"
                  >
                    <div>
                      <p className="font-bold text-slate-900">{s.title}</p>
                      <p className="text-slate-500">{s.query_text || 'Filtered marketplace view'}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          const sp = new URLSearchParams();
                          if (s.query_text) sp.set('q', s.query_text);
                          Object.entries(s.filters || {}).forEach(([k, v]) => {
                            if (v && v !== 'all') sp.set(k, String(v));
                          });
                          navigate(`/properties?${sp.toString()}`);
                        }}
                        className="rounded-xl bg-propnexa-600 px-3 py-1.5 font-semibold text-white"
                      >
                        Run Search
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await apiClient.deleteBuyerSavedSearch(s.id);
                          setSearches((prev) => prev.filter((x) => x.id !== s.id));
                        }}
                        className="rounded-lg p-1.5 text-slate-400 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : tab === 'enquiries' ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-4">
              <h1 className="text-xl font-extrabold text-slate-900">
                My Enquiries &amp; Messages ({enquiries.length})
              </h1>
              {enquiries.length === 0 ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
                  No enquiries submitted yet. Use the form to message PropNexa Realty.
                </div>
              ) : (
                <div className="space-y-3">
                  {enquiries.map((e) => (
                    <div key={e.id} className="rounded-2xl border border-slate-200 bg-white p-4 text-xs space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-slate-900">
                          {e.interested_property_title || 'General Advisory Enquiry'}
                        </span>
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                          {e.lead_status}
                        </span>
                      </div>
                      <p className="text-slate-500">
                        Type: {e.enquiry_type} · Submitted {new Date(e.created_at).toLocaleString()}
                      </p>
                      {e.notes && <p className="text-slate-700 whitespace-pre-line">{e.notes}</p>}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Send className="h-4 w-4 text-propnexa-600" />
                <span>Send Message / Enquiry</span>
              </div>
              <form onSubmit={handleSubmitEnquiry} className="space-y-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Property (Optional)</label>
                  <select
                    value={enquiryPropertyId}
                    onChange={(e) => setEnquiryPropertyId(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
                  >
                    <option value="">General PropNexa Advisory</option>
                    {enquiryOptions.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.property_title} ({p.city})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Request Type</label>
                  <select
                    value={enquiryType}
                    onChange={(e) => setEnquiryType(e.target.value as 'enquiry' | 'callback' | 'contact')}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
                  >
                    <option value="enquiry">Property Enquiry</option>
                    <option value="callback">Request Callback</option>
                    <option value="contact">Direct Agency Message</option>
                  </select>
                </div>
                <input
                  type="tel"
                  required
                  value={enquiryPhone}
                  onChange={(e) => setEnquiryPhone(e.target.value)}
                  placeholder="Phone Number (+91 98765 43210)"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    value={enquiryCity}
                    onChange={(e) => setEnquiryCity(e.target.value)}
                    placeholder="Preferred City"
                    className="w-full rounded-xl border border-slate-200 px-3 py-2"
                  />
                  <input
                    type="number"
                    value={enquiryBudget}
                    onChange={(e) => setEnquiryBudget(e.target.value)}
                    placeholder="Max Budget (INR)"
                    className="w-full rounded-xl border border-slate-200 px-3 py-2"
                  />
                </div>
                <textarea
                  rows={3}
                  required
                  value={enquiryMessage}
                  onChange={(e) => setEnquiryMessage(e.target.value)}
                  placeholder="Write your question or requirement for our advisor..."
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
                <button
                  type="submit"
                  disabled={sendingEnquiry}
                  className="w-full rounded-xl bg-propnexa-600 py-2.5 font-bold text-white hover:bg-propnexa-700 disabled:opacity-60"
                >
                  {sendingEnquiry ? 'Sending...' : 'Send Enquiry'}
                </button>
              </form>
            </div>
          </div>
        </div>
      ) : tab === 'bookings' || tab === 'appointments' ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-4">
              <h1 className="text-xl font-extrabold text-slate-900">
                My Bookings &amp; Site Visits ({appointments.length})
              </h1>
              {appointments.length === 0 ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
                  No site visits booked yet. Use the booking form to schedule a visit.
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {appointments.map((a) => (
                    <div key={a.id} className="rounded-2xl border border-slate-200 bg-white p-4 text-xs space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">{a.property_title || a.topic}</span>
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase ${bookingBadgeClass(
                            a.status
                          )}`}
                        >
                          {a.status}
                        </span>
                      </div>
                      <p className="font-semibold text-propnexa-700">
                        {a.scheduled_date} at {a.scheduled_time}
                      </p>
                      {a.location && <p className="text-slate-500">{a.location}</p>}
                      {a.notes && <p className="text-slate-600">{a.notes}</p>}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 h-fit">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <CalendarClock className="h-4 w-4 text-propnexa-600" />
                <span>Book a Site Visit</span>
              </div>
              <form onSubmit={handleBookVisit} className="space-y-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Property</label>
                  <select
                    required
                    value={bookingPropertyId}
                    onChange={(e) => setBookingPropertyId(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
                  >
                    <option value="">Select a property...</option>
                    {enquiryOptions.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.property_title} ({p.city})
                      </option>
                    ))}
                  </select>
                </div>
                <input
                  type="tel"
                  required
                  value={bookingPhone}
                  onChange={(e) => setBookingPhone(e.target.value)}
                  placeholder="Phone Number (+91 98765 43210)"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="date"
                    required
                    value={bookingDate}
                    onChange={(e) => setBookingDate(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2"
                  />
                  <input
                    type="time"
                    required
                    value={bookingTime}
                    onChange={(e) => setBookingTime(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2"
                  />
                </div>
                <textarea
                  rows={2}
                  value={bookingNotes}
                  onChange={(e) => setBookingNotes(e.target.value)}
                  placeholder="Preferred visit notes (optional)"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
                <button
                  type="submit"
                  disabled={submittingBooking}
                  className="w-full rounded-xl bg-propnexa-600 py-2.5 font-bold text-white hover:bg-propnexa-700 disabled:opacity-60"
                >
                  {submittingBooking ? 'Booking...' : 'Request Site Visit'}
                </button>
              </form>
            </div>
          </div>
        </div>
      ) : tab === 'sell' || tab === 'rent' ? (
        <div className="max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              {tab === 'sell' ? (
                <Tag className="h-5 w-5 text-propnexa-600" />
              ) : (
                <KeyRound className="h-5 w-5 text-propnexa-600" />
              )}
              <div>
                <h1 className="text-xl font-extrabold text-slate-900">
                  {tab === 'sell' ? 'Sell My Property' : 'Rent My Property'}
                </h1>
                <p className="text-xs text-slate-500">
                  Submit complete property details for PropNexa Realty review and publishing.
                </p>
              </div>
            </div>
            <Link to="/user/submissions" className="text-xs font-bold text-propnexa-700 hover:underline">
              View Submissions
            </Link>
          </div>

          <form onSubmit={(e) => void handleSubmitPropertyListing(e, tab === 'rent' ? 'rent' : 'buy')} className="space-y-4 text-xs">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Property Title *</label>
                <input
                  type="text"
                  required
                  value={listingTitle}
                  onChange={(e) => setListingTitle(e.target.value)}
                  placeholder={tab === 'rent' ? 'e.g., Semi-Furnished 3 BHK Flat for Rent in Kondapur' : 'e.g., Spacious 3 BHK Corner Apartment in Jubilee Hills'}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Project / Building Name</label>
                <input
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="Optional"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Property Type *</label>
                <select
                  value={propertyType}
                  onChange={(e) => setPropertyType(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
                >
                  {PROPERTY_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  {tab === 'rent' ? 'Monthly Rent (INR) *' : 'Expected Sale Price (INR) *'}
                </label>
                <input
                  type="number"
                  required
                  min={1000}
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Built-up Area (sq.ft)</label>
                <input
                  type="number"
                  min={100}
                  value={builtUpArea}
                  onChange={(e) => setBuiltUpArea(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Configuration / BHK</label>
                <input
                  type="text"
                  value={bhk}
                  onChange={(e) => setBhk(e.target.value)}
                  placeholder="e.g., 3 BHK"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Bathrooms</label>
                <input
                  type="number"
                  min={0}
                  value={bathrooms}
                  onChange={(e) => setBathrooms(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">City *</label>
                <select
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
                >
                  {CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Locality *</label>
                <input
                  type="text"
                  required
                  value={locality}
                  onChange={(e) => setLocality(e.target.value)}
                  placeholder="e.g., Gachibowli / Indiranagar"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Furnishing</label>
                <input
                  type="text"
                  value={furnishing}
                  onChange={(e) => setFurnishing(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Parking</label>
                <input
                  type="text"
                  value={parking}
                  onChange={(e) => setParking(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Possession Status</label>
                <select
                  value={possessionStatus}
                  onChange={(e) => setPossessionStatus(e.target.value as any)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
                >
                  <option value="Ready to Move">Ready to Move</option>
                  <option value="Under Construction">Under Construction</option>
                  <option value="New Launch">New Launch</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Owner Phone *</label>
                <input
                  type="tel"
                  required
                  value={ownerPhone}
                  onChange={(e) => setOwnerPhone(e.target.value)}
                  placeholder="+91 98765 43210"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">RERA ID (Optional)</label>
                <input
                  type="text"
                  value={reraNumber}
                  onChange={(e) => setReraNumber(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Full Address</label>
                <input
                  type="text"
                  value={fullAddress}
                  onChange={(e) => setFullAddress(e.target.value)}
                  placeholder="Street, tower, landmark..."
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Amenities (comma separated)</label>
                <input
                  type="text"
                  value={amenitiesText}
                  onChange={(e) => setAmenitiesText(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Description</label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe highlights, facing, floor, nearby schools/metro..."
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">
                  Upload Property Photos (up to 5)
                </label>
                <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-slate-600 hover:bg-slate-100">
                  <ImagePlus className="h-4 w-4 text-propnexa-600" />
                  <span>
                    {uploadedPhotos.length > 0
                      ? `${uploadedPhotos.length} photo(s) selected`
                      : 'Choose JPEG / PNG photos'}
                  </span>
                  <input
                    type="file"
                    accept="image/*"
                    multiple
                    onChange={(e) => void handlePhotoUpload(e)}
                    className="hidden"
                  />
                </label>
              </div>
            </div>

            <button
              type="submit"
              disabled={submittingProperty}
              className="rounded-xl bg-propnexa-600 px-5 py-2.5 font-bold text-white hover:bg-propnexa-700 disabled:opacity-60"
            >
              {submittingProperty
                ? 'Submitting...'
                : tab === 'rent'
                ? 'Submit Property for Rent'
                : 'Submit Property for Sale'}
            </button>
          </form>
        </div>
      ) : tab === 'searches' ? (
        <div className="space-y-4">
          <h1 className="text-xl font-extrabold text-slate-900">My Saved Searches ({searches.length})</h1>
          {searches.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
              No saved searches yet. Use &quot;Save Search&quot; on the property search page.
            </div>
          ) : (
            <div className="space-y-3">
              {searches.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 text-xs"
                >
                  <div>
                    <p className="font-bold text-slate-900">{s.title}</p>
                    <p className="text-slate-500">{s.query_text || 'Filtered marketplace view'}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        const sp = new URLSearchParams();
                        if (s.query_text) sp.set('q', s.query_text);
                        Object.entries(s.filters || {}).forEach(([k, v]) => {
                          if (v && v !== 'all') sp.set(k, String(v));
                        });
                        navigate(`/properties?${sp.toString()}`);
                      }}
                      className="rounded-xl bg-propnexa-600 px-3 py-1.5 font-semibold text-white"
                    >
                      Run Search
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await apiClient.deleteBuyerSavedSearch(s.id);
                        setSearches((prev) => prev.filter((x) => x.id !== s.id));
                      }}
                      className="rounded-lg p-1.5 text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : tab === 'submissions' ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-xl font-extrabold text-slate-900">
              My Property Submissions ({submissions.length})
            </h1>
            <div className="flex gap-2">
              <Link
                to="/user/sell"
                className="rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-bold text-white"
              >
                Sell Property
              </Link>
              <Link
                to="/user/rent"
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700"
              >
                Rent Property
              </Link>
            </div>
          </div>
          {submissions.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
              You have not submitted any properties for sale or rent yet.
            </div>
          ) : (
            <div className="space-y-3">
              {submissions.map((sub) => (
                <div
                  key={sub.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <Building2 className="h-4 w-4 text-propnexa-600" />
                      <p className="font-bold text-slate-900">{sub.property_title}</p>
                    </div>
                    <p className="text-slate-500 mt-0.5">
                      {sub.locality}, {sub.city} · {sub.property_type} ·{' '}
                      {sub.listing_purpose === 'rent' ? 'For Rent' : 'For Sale'}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${approvalBadgeClass(
                        sub.approval_status || 'pending'
                      )}`}
                    >
                      {sub.approval_status === 'info_requested'
                        ? 'Info Requested'
                        : sub.approval_status || 'pending'}
                    </span>
                    {sub.is_published && (
                      <Link
                        to={`/properties/${sub.id}`}
                        className="font-bold text-propnexa-700 hover:underline"
                      >
                        View Live
                      </Link>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : tab === 'profile' ? (
        <div className="max-w-lg rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h1 className="text-lg font-extrabold text-slate-900">My Profile</h1>
          <form onSubmit={handleSaveProfile} className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Full Name</label>
              <input
                type="text"
                required
                value={profileName}
                onChange={(e) => setProfileName(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Email</label>
              <input
                type="text"
                disabled
                value={user?.email || ''}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-500"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-bold text-white"
            >
              Save Profile
            </button>
          </form>
        </div>
      ) : (
        <div className="max-w-lg space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
            <h1 className="text-lg font-extrabold text-slate-900">Account Security &amp; Settings</h1>
            <form onSubmit={handleChangePassword} className="space-y-3">
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Current Password"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="New Password (min 8 chars)"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <button
                type="submit"
                className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white"
              >
                Update Password
              </button>
            </form>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3">
            <h2 className="text-sm font-bold text-slate-900">Voice Agent Preferences</h2>
            <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={preferences.autoSpeak}
                onChange={(e) => updatePreferences({ autoSpeak: e.target.checked })}
              />
              Automatically read AI responses aloud in Voice Mode
            </label>
          </div>
        </div>
      )}
    </BuyerShell>
  );
};
