import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  BookmarkPlus,
  Building2,
  CheckCircle2,
  LayoutGrid,
  List,
  Loader2,
  RotateCcw,
  Search,
} from 'lucide-react';
import { MarketplacePropertyCard } from '../components/MarketplacePropertyCard';
import { PublicLayout } from '../components/PublicLayout';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type { PropertyItem, PropertyListResponse } from '../types';

interface PublicPropertiesPageProps {
  presetPurpose?: 'buy' | 'rent';
  presetCategory?: 'residential' | 'commercial' | 'plots_land';
  presetPossession?: string;
  pageHeading?: string;
}

export const PublicPropertiesPage: React.FC<PublicPropertiesPageProps> = ({
  presetPurpose,
  presetCategory,
  presetPossession,
  pageHeading,
}) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();

  const [data, setData] = useState<PropertyListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());
  const [saveNotice, setSaveNotice] = useState<string | null>(null);

  // Filters synchronized with URL search params + route presets
  const [q, setQ] = useState(searchParams.get('q') || '');
  const [city, setCity] = useState(searchParams.get('city') || '');
  const [locality, setLocality] = useState(searchParams.get('locality') || '');
  const [project, setProject] = useState(searchParams.get('project') || '');
  const [purpose, setPurpose] = useState(
    presetPurpose || searchParams.get('listing_purpose') || 'all'
  );
  const [category, setCategory] = useState(
    presetCategory || searchParams.get('property_category') || 'all'
  );
  const [propertyType, setPropertyType] = useState(
    searchParams.get('property_type') || 'all'
  );
  const [bhk, setBhk] = useState(searchParams.get('bhk') || 'all');
  const [minPrice, setMinPrice] = useState(searchParams.get('min_price') || '');
  const [maxPrice, setMaxPrice] = useState(searchParams.get('max_price') || '');
  const [minArea, setMinArea] = useState(searchParams.get('min_area') || '');
  const [furnishing, setFurnishing] = useState(searchParams.get('furnishing_status') || 'all');
  const [possession, setPossession] = useState(
    presetPossession || searchParams.get('possession_status') || 'all'
  );
  const [amenities, setAmenities] = useState(searchParams.get('amenities') || '');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('property_status') || 'all');
  const [sortBy, setSortBy] = useState(searchParams.get('sort_by') || 'created_at');
  const [sortOrder, setSortOrder] = useState(searchParams.get('sort_order') || 'desc');
  const [page, setPage] = useState(Number(searchParams.get('page')) || 1);

  useEffect(() => {
    setPurpose(presetPurpose || searchParams.get('listing_purpose') || 'all');
    setCategory(presetCategory || searchParams.get('property_category') || 'all');
    setPossession(presetPossession || searchParams.get('possession_status') || 'all');
    if (searchParams.get('city') !== null) setCity(searchParams.get('city') || '');
    if (searchParams.get('property_type') !== null) {
      setPropertyType(searchParams.get('property_type') || 'all');
    }
    if (searchParams.get('q') !== null) setQ(searchParams.get('q') || '');
  }, [presetPurpose, presetCategory, presetPossession, searchParams]);

  const fetchListings = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await apiClient.getPublicProperties({
        q: q.trim() || undefined,
        city: city.trim() || undefined,
        locality: locality.trim() || undefined,
        project: project.trim() || undefined,
        listing_purpose: purpose !== 'all' ? purpose : undefined,
        property_category: category !== 'all' ? category : undefined,
        property_type: propertyType !== 'all' ? propertyType : undefined,
        bhk: bhk !== 'all' ? bhk : undefined,
        min_price: minPrice ? Number(minPrice) : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_area: minArea ? Number(minArea) : undefined,
        furnishing_status: furnishing !== 'all' ? furnishing : undefined,
        possession_status: possession !== 'all' ? possession : undefined,
        property_status: statusFilter !== 'all' ? statusFilter : undefined,
        amenities: amenities.trim() || undefined,
        featured: searchParams.get('featured') === 'true' ? true : undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        page: targetPage,
        page_size: 12,
      });
      setData(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load properties.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    document.title = `${pageHeading || 'Explore Properties'} | PropNexa Marketplace`;
    void fetchListings(page);
  }, [purpose, category, possession, propertyType, bhk, furnishing, statusFilter, sortBy, sortOrder, page]);

  useEffect(() => {
    if (isAuthenticated && user?.role === 'buyer') {
      apiClient
        .getBuyerSavedProperties()
        .then((list: PropertyItem[]) => setSavedIds(new Set(list.map((p) => p.id))))
        .catch(() => {});
    }
  }, [isAuthenticated, user?.role]);

  const handleApplyFilters = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    void fetchListings(1);
  };

  const handleClearFilters = () => {
    setQ('');
    setCity('');
    setLocality('');
    setProject('');
    setPurpose(presetPurpose || 'all');
    setCategory(presetCategory || 'all');
    setPropertyType('all');
    setBhk('all');
    setMinPrice('');
    setMaxPrice('');
    setMinArea('');
    setFurnishing('all');
    setPossession(presetPossession || 'all');
    setAmenities('');
    setStatusFilter('all');
    setPage(1);
    setSearchParams({});
    setLoading(true);
    void apiClient
      .getPublicProperties({
        listing_purpose: presetPurpose,
        property_category: presetCategory,
        possession_status: presetPossession,
        sort_by: sortBy,
        sort_order: sortOrder,
        page: 1,
        page_size: 12,
      })
      .then((resp) => setData(resp))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  const handleToggleSave = async (propertyId: number) => {
    if (!isAuthenticated || user?.role !== 'buyer') {
      navigate('/login', {
        state: { successMessage: 'Sign in with a Buyer account to save properties.' },
      });
      return;
    }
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

  const handleSaveSearch = async () => {
    if (!isAuthenticated || user?.role !== 'buyer') {
      navigate('/login', {
        state: { successMessage: 'Sign in with a Buyer account to save searches.' },
      });
      return;
    }
    const labelParts = [
      purpose !== 'all' ? purpose.toUpperCase() : '',
      bhk !== 'all' ? bhk : '',
      propertyType !== 'all' ? propertyType : '',
      city || '',
    ].filter(Boolean);
    try {
      await apiClient.createBuyerSavedSearch({
        title: labelParts.join(' · ') || 'Custom Property Search',
        query_text: q.trim() || undefined,
        filters: { city, locality, purpose, category, propertyType, bhk, minPrice, maxPrice },
      });
      setSaveNotice('Search saved to your Buyer Dashboard.');
    } catch {
      setSaveNotice('Unable to save search.');
    }
  };

  return (
    <PublicLayout>
      <div className="bg-slate-900 text-white py-8 border-b border-slate-800">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-propnexa-300">
              PropNexa Public Marketplace
            </p>
            <h1 className="text-2xl sm:text-3xl font-extrabold mt-1">
              {pageHeading || 'Search & Discover Properties'}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void handleSaveSearch()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white hover:bg-white/20"
            >
              <BookmarkPlus className="h-3.5 w-3.5" />
              Save Search
            </button>
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        {saveNotice && (
          <div className="mb-4 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
            <span className="inline-flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4" />
              {saveNotice}
            </span>
            <button type="button" onClick={() => setSaveNotice(null)} className="font-bold">
              Dismiss
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Filter Sidebar */}
          <aside className="lg:col-span-3">
            <form
              onSubmit={handleApplyFilters}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs space-y-3.5 sticky top-20"
            >
              <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                <h2 className="text-sm font-bold text-slate-900">Filter Properties</h2>
                <button
                  type="button"
                  onClick={handleClearFilters}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-propnexa-700 hover:underline"
                >
                  <RotateCcw className="h-3 w-3" />
                  Clear
                </button>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Keyword</label>
                <div className="relative mt-1">
                  <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-400" />
                  <input
                    type="text"
                    value={q}
                    onChange={(e) => setQ(e.target.value)}
                    placeholder="Title, project, developer..."
                    className="w-full rounded-xl border border-slate-200 py-2 pl-8 pr-2.5 text-xs"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Purpose</label>
                  <select
                    value={purpose}
                    onChange={(e) => setPurpose(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
                  >
                    <option value="all">Buy & Rent</option>
                    <option value="buy">Buy</option>
                    <option value="rent">Rent</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Category</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
                  >
                    <option value="all">All</option>
                    <option value="residential">Residential</option>
                    <option value="commercial">Commercial</option>
                    <option value="plots_land">Plots & Land</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Property Type</label>
                <select
                  value={propertyType}
                  onChange={(e) => setPropertyType(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
                >
                  <option value="all">All Types</option>
                  <option value="Apartment">Apartment</option>
                  <option value="Villa">Villa</option>
                  <option value="Independent House">Independent House</option>
                  <option value="Penthouse">Penthouse</option>
                  <option value="Plot">Plot</option>
                  <option value="Residential Plot">Residential Plot</option>
                  <option value="Agricultural Land">Agricultural Land</option>
                  <option value="Commercial Property">Commercial Property</option>
                  <option value="Office Space">Office Space</option>
                  <option value="Shop">Shop</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">City</label>
                  <input
                    type="text"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Any city"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Locality</label>
                  <input
                    type="text"
                    value={locality}
                    onChange={(e) => setLocality(e.target.value)}
                    placeholder="Any locality"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Project Name</label>
                <input
                  type="text"
                  value={project}
                  onChange={(e) => setProject(e.target.value)}
                  placeholder="Optional project filter"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Min Budget (₹)</label>
                  <input
                    type="number"
                    min={0}
                    value={minPrice}
                    onChange={(e) => setMinPrice(e.target.value)}
                    placeholder="Min"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Max Budget (₹)</label>
                  <input
                    type="number"
                    min={0}
                    value={maxPrice}
                    onChange={(e) => setMaxPrice(e.target.value)}
                    placeholder="Max"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">BHK</label>
                  <select
                    value={bhk}
                    onChange={(e) => setBhk(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
                  >
                    <option value="all">Any</option>
                    <option value="1 BHK">1 BHK</option>
                    <option value="2 BHK">2 BHK</option>
                    <option value="3 BHK">3 BHK</option>
                    <option value="4 BHK">4+ BHK</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Min Sq Ft</label>
                  <input
                    type="number"
                    min={0}
                    value={minArea}
                    onChange={(e) => setMinArea(e.target.value)}
                    placeholder="e.g. 1200"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Furnishing</label>
                  <select
                    value={furnishing}
                    onChange={(e) => setFurnishing(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
                  >
                    <option value="all">Any</option>
                    <option value="Furnished">Furnished</option>
                    <option value="Semi-Furnished">Semi-Furnished</option>
                    <option value="Unfurnished">Unfurnished</option>
                    <option value="Bare Shell">Bare Shell</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600">Possession</label>
                  <select
                    value={possession}
                    onChange={(e) => setPossession(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
                  >
                    <option value="all">Any</option>
                    <option value="Ready to Move">Ready to Move</option>
                    <option value="Under Construction">Under Construction</option>
                    <option value="New Launch">New Launch</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600">Amenities</label>
                <input
                  type="text"
                  value={amenities}
                  onChange={(e) => setAmenities(e.target.value)}
                  placeholder="e.g. Pool, Security, Gym"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-2.5 py-2 text-xs"
                />
              </div>

              <button
                type="submit"
                className="w-full rounded-xl bg-propnexa-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700"
              >
                Apply Filters
              </button>
            </form>
          </aside>

          {/* Results Column */}
          <div className="lg:col-span-9 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
              <p className="text-xs font-semibold text-slate-700">
                {loading
                  ? 'Searching verified inventory...'
                  : `Showing ${data?.items.length || 0} of ${data?.total || 0} published properties`}
              </p>

              <div className="flex items-center gap-2">
                <select
                  value={`${sortBy}:${sortOrder}`}
                  onChange={(e) => {
                    const [sb, so] = e.target.value.split(':');
                    setSortBy(sb);
                    setSortOrder(so);
                    setPage(1);
                  }}
                  className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
                >
                  <option value="created_at:desc">Newest Listings</option>
                  <option value="price:asc">Price: Low to High</option>
                  <option value="price:desc">Price: High to Low</option>
                  <option value="area:desc">Largest Area First</option>
                </select>

                <div className="flex items-center rounded-xl border border-slate-200 p-0.5">
                  <button
                    type="button"
                    onClick={() => setViewMode('grid')}
                    aria-label="Grid view"
                    className={`rounded-lg p-1.5 ${
                      viewMode === 'grid' ? 'bg-slate-900 text-white' : 'text-slate-500'
                    }`}
                  >
                    <LayoutGrid className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewMode('list')}
                    aria-label="List view"
                    className={`rounded-lg p-1.5 ${
                      viewMode === 'list' ? 'bg-slate-900 text-white' : 'text-slate-500'
                    }`}
                  >
                    <List className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </div>

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-800">
                {error}
              </div>
            )}

            {loading ? (
              <div className="flex h-72 items-center justify-center rounded-2xl border border-slate-200 bg-white">
                <Loader2 className="h-6 w-6 animate-spin text-propnexa-600" />
              </div>
            ) : !data || data.items.length === 0 ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center space-y-2">
                <Building2 className="mx-auto h-10 w-10 text-slate-300" />
                <h3 className="text-sm font-bold text-slate-900">No matching properties found</h3>
                <p className="text-xs text-slate-500 max-w-md mx-auto">
                  Try widening your budget range, clearing filters, or asking PropNexa AI for alternatives.
                </p>
                <button
                  type="button"
                  onClick={handleClearFilters}
                  className="mt-2 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-bold text-white"
                >
                  Reset All Filters
                </button>
              </div>
            ) : (
              <>
                <div
                  className={
                    viewMode === 'grid'
                      ? 'grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-3'
                      : 'space-y-4'
                  }
                >
                  {data.items.map((prop) => (
                    <MarketplacePropertyCard
                      key={prop.id}
                      property={prop}
                      layout={viewMode}
                      isSaved={savedIds.has(prop.id)}
                      onToggleSave={handleToggleSave}
                    />
                  ))}
                </div>

                {data.total_pages > 1 && (
                  <div className="flex items-center justify-center gap-2 pt-4">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 disabled:opacity-40"
                    >
                      Previous
                    </button>
                    <span className="text-xs font-semibold text-slate-600">
                      Page {data.page} of {data.total_pages}
                    </span>
                    <button
                      type="button"
                      disabled={page >= data.total_pages}
                      onClick={() => setPage((p) => p + 1)}
                      className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 disabled:opacity-40"
                    >
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </PublicLayout>
  );
};
