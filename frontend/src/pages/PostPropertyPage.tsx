import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  CheckCircle2,
  ImagePlus,
  Loader2,
  PlusCircle,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { PublicLayout } from '../components/PublicLayout';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';

const AMENITY_PRESETS = [
  'Covered Parking',
  '24/7 Security',
  'Swimming Pool',
  'Gymnasium',
  'Power Backup',
  'Clubhouse',
  'Lift',
  'Garden / Park',
];

interface DraftImage {
  filename: string;
  mime_type: string;
  content_base64: string;
  preview: string;
}

export const PostPropertyPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { user, isAuthenticated } = useAuth();

  const [propertyTitle, setPropertyTitle] = useState('');
  const [projectName, setProjectName] = useState('');
  const [propertyType, setPropertyType] = useState('Apartment');
  const [listingPurpose, setListingPurpose] = useState<'buy' | 'rent'>(
    searchParams.get('purpose') === 'rent' ? 'rent' : 'buy'
  );
  const [city, setCity] = useState('');
  const [locality, setLocality] = useState('');
  const [fullAddress, setFullAddress] = useState('');
  const [price, setPrice] = useState('');
  const [builtUpArea, setBuiltUpArea] = useState('');
  const [carpetArea, setCarpetArea] = useState('');
  const [bhk, setBhk] = useState('3 BHK');
  const [bathrooms, setBathrooms] = useState('2');
  const [furnishing, setFurnishing] = useState('Semi-Furnished');
  const [parking, setParking] = useState('1 Covered');
  const [possessionStatus, setPossessionStatus] = useState<
    'Ready to Move' | 'Under Construction' | 'New Launch'
  >('Ready to Move');
  const [reraNumber, setReraNumber] = useState('');
  const [amenities, setAmenities] = useState<string[]>(['24/7 Security']);
  const [description, setDescription] = useState('');
  const [ownerName, setOwnerName] = useState(user?.name || '');
  const [ownerEmail, setOwnerEmail] = useState(user?.email || '');
  const [ownerPhone, setOwnerPhone] = useState('');
  const [images, setImages] = useState<DraftImage[]>([]);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedProp, setSubmittedProp] = useState<any | null>(null);

  const handleImageFiles = async (files: FileList | null) => {
    if (!files) return;
    setError(null);
    const next: DraftImage[] = [];
    for (const file of Array.from(files).slice(0, 6 - images.length)) {
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
        setError('Only JPEG, PNG, and WebP images are supported.');
        continue;
      }
      if (file.size > 4.5 * 1024 * 1024) {
        setError('Each image must be under 4.5 MB.');
        continue;
      }
      const dataUrl = await new Promise<string>((resolve) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.readAsDataURL(file);
      });
      next.push({
        filename: file.name,
        mime_type: file.type,
        content_base64: dataUrl,
        preview: dataUrl,
      });
    }
    setImages((prev) => [...prev, ...next]);
  };

  const toggleAmenity = (am: string) => {
    setAmenities((prev) =>
      prev.includes(am) ? prev.filter((x) => x !== am) : [...prev, am]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const numPrice = Number(price);
    if (!numPrice || numPrice <= 0) {
      setError('Please enter a valid positive price or monthly rent.');
      return;
    }
    if (builtUpArea && carpetArea && Number(carpetArea) > Number(builtUpArea)) {
      setError('Carpet area cannot exceed built-up area.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await apiClient.submitOwnerProperty({
        property_title: propertyTitle.trim(),
        project_name: projectName.trim() || undefined,
        property_type: propertyType,
        listing_purpose: listingPurpose,
        bhk: ['Plot', 'Residential Plot', 'Agricultural Land', 'Commercial Property', 'Office Space', 'Shop'].includes(
          propertyType
        )
          ? undefined
          : bhk,
        bathrooms: bathrooms ? Number(bathrooms) : undefined,
        built_up_area: builtUpArea ? Number(builtUpArea) : undefined,
        carpet_area: carpetArea ? Number(carpetArea) : undefined,
        price: numPrice,
        city: city.trim(),
        locality: locality.trim(),
        full_address: fullAddress.trim() || undefined,
        furnishing_status: furnishing,
        parking: parking.trim() || undefined,
        possession_status: possessionStatus,
        rera_number: reraNumber.trim() || undefined,
        amenities,
        description: description.trim() || undefined,
        owner_name: ownerName.trim(),
        owner_email: ownerEmail.trim(),
        owner_phone: ownerPhone.trim(),
        images: images.map((im, idx) => ({
          filename: im.filename,
          mime_type: im.mime_type,
          content_base64: im.content_base64,
          is_primary: idx === 0,
        })),
      });
      setSubmittedProp(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit property listing.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PublicLayout>
      <div className="bg-slate-900 text-white py-10">
        <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/20 px-3 py-1 text-[11px] font-bold text-amber-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            Agency-Reviewed Marketplace Submission
          </span>
          <h1 className="mt-2 text-2xl sm:text-3xl font-extrabold">
            Sell or Rent Your Property on PropNexa
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-slate-300">
            Submit your property details below. All owner listings enter pending agency review and go live once verified and approved by our Admin team.
          </p>
        </div>
      </div>

      <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
        {submittedProp ? (
          <div className="rounded-3xl border border-emerald-200 bg-white p-8 text-center shadow-card space-y-4">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <CheckCircle2 className="h-7 w-7" />
            </div>
            <h2 className="text-xl font-extrabold text-slate-900">
              Property Submitted for Agency Review
            </h2>
            <p className="text-xs sm:text-sm text-slate-600 max-w-lg mx-auto">
              <strong>{submittedProp.property_title}</strong> ({submittedProp.city}) has been received with status{' '}
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
                Pending Approval
              </span>
              . It will appear publicly on PropNexa once approved by the agency administrator.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
              {isAuthenticated && user?.role === 'buyer' && (
                <Link
                  to="/user/submissions"
                  className="rounded-xl bg-propnexa-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700"
                >
                  Track My Submissions
                </Link>
              )}
              <Link
                to="/properties"
                className="rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Browse Marketplace
              </Link>
            </div>
          </div>
        ) : !isAuthenticated ? (
          <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-card space-y-4">
            <ShieldCheck className="mx-auto h-10 w-10 text-propnexa-600" />
            <h2 className="text-lg font-extrabold text-slate-900">
              Sign In Required to List Your Property
            </h2>
            <p className="text-xs text-slate-600 max-w-md mx-auto">
              Please sign in with your PropNexa User account (or create one for free) to submit a property for Sale or Rent and track approval status in your dashboard.
            </p>
            <div className="flex justify-center gap-3 pt-2">
              <Link
                to="/login"
                state={{ from: '/post-property' }}
                className="rounded-xl bg-propnexa-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700"
              >
                User Login
              </Link>
              <Link
                to="/signup"
                className="rounded-xl border border-slate-200 px-5 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
              >
                Create User Account
              </Link>
            </div>
          </div>
        ) : (
          <form
            onSubmit={handleSubmit}
            className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-card space-y-6"
          >
            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
                {error}
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">I want to *</label>
                <div className="mt-1 grid grid-cols-2 gap-2">
                  {[
                    { id: 'buy', label: 'Sell Property' },
                    { id: 'rent', label: 'Rent / Lease' },
                  ].map((p) => (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => setListingPurpose(p.id as 'buy' | 'rent')}
                      className={`rounded-xl border py-2 text-xs font-bold transition ${
                        listingPurpose === p.id
                          ? 'border-propnexa-600 bg-propnexa-50 text-propnexa-700'
                          : 'border-slate-200 text-slate-600'
                      }`}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Property Type *</label>
                <select
                  value={propertyType}
                  onChange={(e) => setPropertyType(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                >
                  <option value="Apartment">Apartment</option>
                  <option value="Villa">Villa</option>
                  <option value="Independent House">Independent House</option>
                  <option value="Penthouse">Penthouse</option>
                  <option value="Plot">Residential Plot</option>
                  <option value="Agricultural Land">Agricultural Land</option>
                  <option value="Commercial Property">Commercial Property</option>
                  <option value="Office Space">Office Space</option>
                  <option value="Shop">Shop</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Property Title *
                </label>
                <input
                  type="text"
                  required
                  value={propertyTitle}
                  onChange={(e) => setPropertyTitle(e.target.value)}
                  placeholder="e.g. Spacious 3 BHK Corner Apartment"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Project / Building Name
                </label>
                <input
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="e.g. My Home Avatar"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">City *</label>
                <input
                  type="text"
                  required
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Hyderabad"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Locality *</label>
                <input
                  type="text"
                  required
                  value={locality}
                  onChange={(e) => setLocality(e.target.value)}
                  placeholder="Gachibowli"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  {listingPurpose === 'rent' ? 'Expected Monthly Rent (₹) *' : 'Expected Price (₹) *'}
                </label>
                <input
                  type="number"
                  required
                  min={1000}
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  placeholder={listingPurpose === 'rent' ? '45000' : '12500000'}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700">BHK</label>
                <select
                  value={bhk}
                  onChange={(e) => setBhk(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                >
                  <option value="1 BHK">1 BHK</option>
                  <option value="2 BHK">2 BHK</option>
                  <option value="3 BHK">3 BHK</option>
                  <option value="4 BHK">4 BHK</option>
                  <option value="5+ BHK">5+ BHK</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Bathrooms</label>
                <input
                  type="number"
                  min={0}
                  value={bathrooms}
                  onChange={(e) => setBathrooms(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Built-up Area (sq ft)</label>
                <input
                  type="number"
                  min={50}
                  value={builtUpArea}
                  onChange={(e) => setBuiltUpArea(e.target.value)}
                  placeholder="1650"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Carpet Area (sq ft)</label>
                <input
                  type="number"
                  min={50}
                  value={carpetArea}
                  onChange={(e) => setCarpetArea(e.target.value)}
                  placeholder="1250"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Furnishing</label>
                <select
                  value={furnishing}
                  onChange={(e) => setFurnishing(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                >
                  <option value="Furnished">Furnished</option>
                  <option value="Semi-Furnished">Semi-Furnished</option>
                  <option value="Unfurnished">Unfurnished</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Possession</label>
                <select
                  value={possessionStatus}
                  onChange={(e) => setPossessionStatus(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                >
                  <option value="Ready to Move">Ready to Move</option>
                  <option value="Under Construction">Under Construction</option>
                  <option value="New Launch">New Launch</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Parking</label>
                <input
                  type="text"
                  value={parking}
                  onChange={(e) => setParking(e.target.value)}
                  placeholder="1 Covered"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">Full Address & RERA (Optional)</label>
              <div className="mt-1 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  value={fullAddress}
                  onChange={(e) => setFullAddress(e.target.value)}
                  placeholder="Street / Landmark / Pin code"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="text"
                  value={reraNumber}
                  onChange={(e) => setReraNumber(e.target.value)}
                  placeholder="RERA Registration Number"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">Amenities</label>
              <div className="flex flex-wrap gap-2">
                {AMENITY_PRESETS.map((am) => (
                  <button
                    key={am}
                    type="button"
                    onClick={() => toggleAmenity(am)}
                    className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                      amenities.includes(am)
                        ? 'border-propnexa-600 bg-propnexa-50 text-propnexa-700'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {am}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">Description</label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe highlights, facing, floor, nearby schools/metro..."
                className="mt-1 w-full rounded-xl border border-slate-200 p-3 text-xs"
              />
            </div>

            {/* Image Upload */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                Property Photographs (Up to 6 images, max 4.5 MB each)
              </label>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-propnexa-300 bg-propnexa-50/50 px-4 py-2.5 text-xs font-semibold text-propnexa-700 hover:bg-propnexa-50">
                <ImagePlus className="h-4 w-4" />
                Upload Photos
                <input
                  type="file"
                  multiple
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={(e) => void handleImageFiles(e.target.files)}
                />
              </label>
              {images.length > 0 && (
                <div className="mt-3 grid grid-cols-3 gap-3 sm:grid-cols-6">
                  {images.map((im, idx) => (
                    <div key={idx} className="relative rounded-xl overflow-hidden border border-slate-200 h-20">
                      <img src={im.preview} alt="" className="h-full w-full object-cover" />
                      <button
                        type="button"
                        onClick={() =>
                          setImages((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="absolute top-1 right-1 rounded-full bg-slate-900/80 p-1 text-white"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Owner Contact Details */}
            <div className="border-t border-slate-100 pt-5 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Owner / Contact Information</h3>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <input
                  type="text"
                  required
                  value={ownerName}
                  onChange={(e) => setOwnerName(e.target.value)}
                  placeholder="Your Name *"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="email"
                  required
                  value={ownerEmail}
                  onChange={(e) => setOwnerEmail(e.target.value)}
                  placeholder="Email Address *"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="text"
                  required
                  value={ownerPhone}
                  onChange={(e) => setOwnerPhone(e.target.value)}
                  placeholder="Phone Number *"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-6 py-3 text-xs font-bold text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <PlusCircle className="h-4 w-4" />
                )}
                Submit Property for Review
              </button>
            </div>
          </form>
        )}
      </div>
    </PublicLayout>
  );
};
