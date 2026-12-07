import React, { useEffect, useState } from 'react';
import { Loader2, X } from 'lucide-react';
import type {
  PossessionStatus,
  PropertyItem,
  PropertyPayload,
  PropertyStatus,
  PropertyType,
} from '../types';

interface PropertyFormModalProps {
  open: boolean;
  initialProperty: PropertyItem | null;
  submitting: boolean;
  error: string | null;
  onClose: () => void;
  onSubmit: (payload: PropertyPayload) => Promise<void>;
}

const PROPERTY_TYPES: PropertyType[] = [
  'Apartment',
  'Villa',
  'Independent House',
  'Plot',
  'Commercial Property',
];

const PROPERTY_STATUSES: PropertyStatus[] = [
  'Available',
  'Under Construction',
  'Sold',
  'Rented',
  'Inactive',
];

const POSSESSION_STATUSES: PossessionStatus[] = [
  'Ready to Move',
  'Under Construction',
  'New Launch',
];

export const PropertyFormModal: React.FC<PropertyFormModalProps> = ({
  open,
  initialProperty,
  submitting,
  error,
  onClose,
  onSubmit,
}) => {
  const [title, setTitle] = useState('');
  const [projectName, setProjectName] = useState('');
  const [developerName, setDeveloperName] = useState('');
  const [propertyType, setPropertyType] = useState<PropertyType>('Apartment');
  const [listingPurpose, setListingPurpose] = useState<'buy' | 'rent'>('buy');
  const [propertyCategory, setPropertyCategory] = useState<'residential' | 'commercial' | 'plots_land'>('residential');
  const [bhk, setBhk] = useState('3 BHK');
  const [bathrooms, setBathrooms] = useState('');
  const [parking, setParking] = useState('');
  const [builtUpArea, setBuiltUpArea] = useState('');
  const [carpetArea, setCarpetArea] = useState('');
  const [price, setPrice] = useState('');
  const [city, setCity] = useState('');
  const [locality, setLocality] = useState('');
  const [fullAddress, setFullAddress] = useState('');
  const [description, setDescription] = useState('');
  const [amenitiesText, setAmenitiesText] = useState('');
  const [furnishingStatus, setFurnishingStatus] = useState('Semi-Furnished');
  const [possessionStatus, setPossessionStatus] =
    useState<PossessionStatus>('Ready to Move');
  const [possessionDate, setPossessionDate] = useState('');
  const [reraNumber, setReraNumber] = useState('');
  const [propertyStatus, setPropertyStatus] = useState<PropertyStatus>('Available');
  const [featured, setFeatured] = useState(false);
  const [isPublished, setIsPublished] = useState(true);
  const [isDemo, setIsDemo] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setValidationError(null);
    if (initialProperty) {
      setTitle(initialProperty.property_title);
      setProjectName(initialProperty.project_name);
      setDeveloperName(initialProperty.developer_name || '');
      setPropertyType(initialProperty.property_type);
      setListingPurpose(initialProperty.listing_purpose === 'rent' ? 'rent' : 'buy');
      setPropertyCategory(
        initialProperty.property_category === 'commercial' || initialProperty.property_category === 'plots_land'
          ? initialProperty.property_category
          : 'residential'
      );
      setBhk(initialProperty.bhk || '');
      setBathrooms(initialProperty.bathrooms != null ? String(initialProperty.bathrooms) : '');
      setParking(initialProperty.parking || '');
      setBuiltUpArea(
        initialProperty.built_up_area != null ? String(initialProperty.built_up_area) : ''
      );
      setCarpetArea(
        initialProperty.carpet_area != null ? String(initialProperty.carpet_area) : ''
      );
      setPrice(String(initialProperty.price));
      setCity(initialProperty.city);
      setLocality(initialProperty.locality);
      setFullAddress(initialProperty.full_address || '');
      setDescription(initialProperty.description || '');
      setAmenitiesText(initialProperty.amenities.join(', '));
      setFurnishingStatus(initialProperty.furnishing_status || 'Semi-Furnished');
      setPossessionStatus(initialProperty.possession_status);
      setPossessionDate(initialProperty.possession_date || '');
      setReraNumber(initialProperty.rera_number || '');
      setPropertyStatus(initialProperty.property_status);
      setFeatured(initialProperty.featured);
      setIsPublished(initialProperty.is_published ?? true);
      setIsDemo(initialProperty.is_demo);
    } else {
      setTitle('');
      setProjectName('');
      setDeveloperName('');
      setPropertyType('Apartment');
      setListingPurpose('buy');
      setPropertyCategory('residential');
      setBhk('3 BHK');
      setBathrooms('2');
      setParking('1 Covered');
      setBuiltUpArea('');
      setCarpetArea('');
      setPrice('');
      setCity('');
      setLocality('');
      setFullAddress('');
      setDescription('');
      setAmenitiesText('Clubhouse, 24/7 Security, Covered Parking');
      setFurnishingStatus('Semi-Furnished');
      setPossessionStatus('Ready to Move');
      setPossessionDate('Immediate');
      setReraNumber('');
      setPropertyStatus('Available');
      setFeatured(false);
      setIsPublished(true);
      setIsDemo(false);
    }
  }, [open, initialProperty]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (title.trim().length < 3) {
      setValidationError('Property title must be at least 3 characters.');
      return;
    }
    if (projectName.trim().length < 2) {
      setValidationError('Project name is required.');
      return;
    }
    const numPrice = Number(price);
    if (!price || Number.isNaN(numPrice) || numPrice <= 0) {
      setValidationError('Enter a valid positive price.');
      return;
    }
    if (!city.trim() || !locality.trim()) {
      setValidationError('City and locality are required.');
      return;
    }
    const numBuiltUp = builtUpArea ? Number(builtUpArea) : null;
    const numCarpet = carpetArea ? Number(carpetArea) : null;
    if (numBuiltUp !== null && (Number.isNaN(numBuiltUp) || numBuiltUp <= 0)) {
      setValidationError('Built-up area must be positive.');
      return;
    }
    if (numCarpet !== null && (Number.isNaN(numCarpet) || numCarpet <= 0)) {
      setValidationError('Carpet area must be positive.');
      return;
    }
    if (numBuiltUp !== null && numCarpet !== null && numCarpet > numBuiltUp) {
      setValidationError('Carpet area cannot exceed built-up area.');
      return;
    }

    const payload: PropertyPayload = {
      property_title: title.trim(),
      project_name: projectName.trim(),
      developer_name: developerName.trim() || null,
      property_type: propertyType,
      listing_purpose: listingPurpose,
      property_category: propertyCategory,
      bhk: bhk.trim() || null,
      bathrooms: bathrooms ? Number(bathrooms) : null,
      parking: parking.trim() || null,
      built_up_area: numBuiltUp,
      carpet_area: numCarpet,
      price: numPrice,
      city: city.trim(),
      locality: locality.trim(),
      full_address: fullAddress.trim() || null,
      description: description.trim() || null,
      amenities: amenitiesText
        .split(',')
        .map((a) => a.trim())
        .filter(Boolean),
      furnishing_status: furnishingStatus.trim() || null,
      possession_status: possessionStatus,
      possession_date: possessionDate.trim() || null,
      rera_number: reraNumber.trim() || null,
      property_status: propertyStatus,
      featured,
      is_published: isPublished,
      is_demo: isDemo,
    };

    await onSubmit(payload);
  };

  const displayError = validationError || error;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
          <div>
            <h2 className="font-display text-lg font-bold text-slate-900">
              {initialProperty ? 'Edit Property Listing' : 'Add New Property'}
            </h2>
            <p className="text-xs text-slate-500">
              Structured inventory record scoped to your agency.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {displayError && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-800">
            {displayError}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Property Title *
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., 3 BHK Sky Residence at Prestige Lakeside"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Project Name *
              </label>
              <input
                type="text"
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="e.g., Prestige Lakeside Habitat"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Developer Name
              </label>
              <input
                type="text"
                value={developerName}
                onChange={(e) => setDeveloperName(e.target.value)}
                placeholder="e.g., Prestige Group"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Property Type *
              </label>
              <select
                value={propertyType}
                onChange={(e) => setPropertyType(e.target.value as PropertyType)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              >
                {PROPERTY_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Listing Purpose *
              </label>
              <select
                value={listingPurpose}
                onChange={(e) => setListingPurpose(e.target.value as 'buy' | 'rent')}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              >
                <option value="buy">For Sale (Buy)</option>
                <option value="rent">For Rent / Lease</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Property Category
              </label>
              <select
                value={propertyCategory}
                onChange={(e) => setPropertyCategory(e.target.value as 'residential' | 'commercial' | 'plots_land')}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              >
                <option value="residential">Residential</option>
                <option value="commercial">Commercial</option>
                <option value="plots_land">Plot &amp; Land</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                BHK Configuration
              </label>
              <input
                type="text"
                value={bhk}
                onChange={(e) => setBhk(e.target.value)}
                placeholder="e.g., 2 BHK, 3 BHK, 4 BHK"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Bathrooms
              </label>
              <input
                type="number"
                min={0}
                value={bathrooms}
                onChange={(e) => setBathrooms(e.target.value)}
                placeholder="e.g., 2"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Parking
              </label>
              <input
                type="text"
                value={parking}
                onChange={(e) => setParking(e.target.value)}
                placeholder="e.g., 2 Covered"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Price (INR) *
              </label>
              <input
                type="number"
                min={1}
                value={price}
                onChange={(e) => setPrice(e.target.value)}
                placeholder="e.g., 18500000"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Built-up Area (sq.ft)
              </label>
              <input
                type="number"
                min={1}
                value={builtUpArea}
                onChange={(e) => setBuiltUpArea(e.target.value)}
                placeholder="e.g., 1850"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Carpet Area (sq.ft)
              </label>
              <input
                type="number"
                min={1}
                value={carpetArea}
                onChange={(e) => setCarpetArea(e.target.value)}
                placeholder="e.g., 1340"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                City *
              </label>
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="e.g., Bengaluru"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Locality *
              </label>
              <input
                type="text"
                value={locality}
                onChange={(e) => setLocality(e.target.value)}
                placeholder="e.g., Whitefield"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Full Address
              </label>
              <input
                type="text"
                value={fullAddress}
                onChange={(e) => setFullAddress(e.target.value)}
                placeholder="Street, micro-market, city, PIN"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Property Status
              </label>
              <select
                value={propertyStatus}
                onChange={(e) => setPropertyStatus(e.target.value as PropertyStatus)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              >
                {PROPERTY_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Possession Status
              </label>
              <select
                value={possessionStatus}
                onChange={(e) =>
                  setPossessionStatus(e.target.value as PossessionStatus)
                }
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              >
                {POSSESSION_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Possession Date / Timeline
              </label>
              <input
                type="text"
                value={possessionDate}
                onChange={(e) => setPossessionDate(e.target.value)}
                placeholder="e.g., Immediate or Dec 2027"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                RERA Number
              </label>
              <input
                type="text"
                value={reraNumber}
                onChange={(e) => setReraNumber(e.target.value)}
                placeholder="e.g., PRM/KA/RERA/..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Furnishing Status
              </label>
              <input
                type="text"
                value={furnishingStatus}
                onChange={(e) => setFurnishingStatus(e.target.value)}
                placeholder="Semi-Furnished / Unfurnished / Furnished"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Amenities (comma-separated)
              </label>
              <input
                type="text"
                value={amenitiesText}
                onChange={(e) => setAmenitiesText(e.target.value)}
                placeholder="Clubhouse, Pool, Gym, EV Charging"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Description
              </label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Key highlights, views, connectivity..."
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-propnexa-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-6 sm:col-span-2">
              <label className="flex items-center gap-2 text-xs font-medium text-emerald-800">
                <input
                  type="checkbox"
                  checked={isPublished}
                  onChange={(e) => setIsPublished(e.target.checked)}
                  className="h-4 w-4 rounded border-emerald-300 text-emerald-600"
                />
                Publish to Public Marketplace
              </label>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={featured}
                  onChange={(e) => setFeatured(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-propnexa-600"
                />
                Featured Listing
              </label>
              <label className="flex items-center gap-2 text-xs font-medium text-amber-800">
                <input
                  type="checkbox"
                  checked={isDemo}
                  onChange={(e) => setIsDemo(e.target.checked)}
                  className="h-4 w-4 rounded border-amber-300 text-amber-600"
                />
                Mark as Demonstration Inventory (is_demo)
              </label>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {initialProperty ? 'Save Changes' : 'Create Property'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
