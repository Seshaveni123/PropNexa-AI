import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Building2,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Edit3,
  Eye,
  EyeOff,
  FilterX,
  Globe,
  Home,
  Loader2,
  Mail,
  MapPin,
  MessageSquare,
  Phone,
  Plus,
  Ruler,
  Search,
  Sparkles,
  Trash2,
  Upload,
  User,
  XCircle,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { getCategoryFallbackImage } from '../components/MarketplacePropertyCard';
import { PageHeader } from '../components/PageHeader';
import {
  formatInrPrice,
  PropertyDetailsModal,
  resolvePropertyImageUrl,
} from '../components/PropertyDetailsModal';
import { PropertyFormModal } from '../components/PropertyFormModal';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type {
  PropertyItem,
  PropertyPayload,
  PropertySummary,
} from '../types';

const STATUS_BADGE_STYLES: Record<string, string> = {
  Available: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'Under Construction': 'bg-amber-50 text-amber-800 border-amber-200',
  Sold: 'bg-slate-100 text-slate-700 border-slate-300',
  Rented: 'bg-sky-50 text-sky-700 border-sky-200',
  Inactive: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const PropertiesPage: React.FC<{ initialTab?: 'inventory' | 'approvals' }> = ({
  initialTab,
}) => {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const canCreateOrEdit = user?.role === 'admin' || user?.role === 'sales_manager';
  const canDelete = user?.role === 'admin';

  const [activeTab, setActiveTab] = useState<'inventory' | 'approvals'>(
    initialTab || (searchParams.get('tab') === 'approvals' ? 'approvals' : 'inventory')
  );
  const [pendingApprovals, setPendingApprovals] = useState<PropertyItem[]>([]);
  const [processingApprovalId, setProcessingApprovalId] = useState<number | null>(null);
  const [requestInfoProp, setRequestInfoProp] = useState<PropertyItem | null>(null);
  const [requestInfoReason, setRequestInfoReason] = useState('');

  // Media upload modal state (videos / floor plans / brochures)
  const [mediaTargetProperty, setMediaTargetProperty] = useState<PropertyItem | null>(null);
  const [mediaType, setMediaType] = useState<'video' | 'floor_plan' | 'brochure' | 'document'>('floor_plan');
  const [mediaTitle, setMediaTitle] = useState('');
  const [mediaFile, setMediaFile] = useState<File | null>(null);
  const [uploadingMedia, setUploadingMedia] = useState(false);

  const [summary, setSummary] = useState<PropertySummary | null>(null);
  const [items, setItems] = useState<PropertyItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);

  // Filters & sorting
  const [search, setSearch] = useState('');
  const [city, setCity] = useState('');
  const [locality, setLocality] = useState('');
  const [propertyType, setPropertyType] = useState('');
  const [bhk, setBhk] = useState('');
  const [minPrice, setMinPrice] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [minArea, setMinArea] = useState('');
  const [maxArea, setMaxArea] = useState('');
  const [furnishingStatus, setFurnishingStatus] = useState('');
  const [possessionStatus, setPossessionStatus] = useState('');
  const [propertyStatus, setPropertyStatus] = useState('');
  const [sortBy, setSortBy] = useState<'created_at' | 'price' | 'area' | 'relevance'>('created_at');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  // UI state
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  // Modals
  const [formOpen, setFormOpen] = useState(false);
  const [editingProperty, setEditingProperty] = useState<PropertyItem | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [viewingProperty, setViewingProperty] = useState<PropertyItem | null>(null);
  const [deletingProperty, setDeletingProperty] = useState<PropertyItem | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumResp, listResp, pendingResp] = await Promise.all([
        apiClient.getPropertiesSummary(),
        apiClient.searchProperties({
          search: search.trim() || undefined,
          city: city.trim() || undefined,
          locality: locality.trim() || undefined,
          property_type: propertyType || undefined,
          bhk: bhk.trim() || undefined,
          min_price: minPrice ? Number(minPrice) : undefined,
          max_price: maxPrice ? Number(maxPrice) : undefined,
          min_area: minArea ? Number(minArea) : undefined,
          max_area: maxArea ? Number(maxArea) : undefined,
          furnishing_status: furnishingStatus || undefined,
          possession_status: possessionStatus || undefined,
          property_status: propertyStatus || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 9,
        }),
        canCreateOrEdit ? apiClient.getPendingPropertyApprovals().catch(() => []) : Promise.resolve([]),
      ]);
      setSummary(sumResp);
      setItems(listResp.items);
      setTotal(listResp.total);
      setTotalPages(listResp.total_pages);
      setPendingApprovals(pendingResp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load properties.');
    } finally {
      setLoading(false);
    }
  }, [
    search,
    city,
    locality,
    propertyType,
    bhk,
    minPrice,
    maxPrice,
    minArea,
    maxArea,
    furnishingStatus,
    possessionStatus,
    propertyStatus,
    sortBy,
    sortOrder,
    page,
    canCreateOrEdit,
  ]);

  useEffect(() => {
    const t = searchParams.get('tab');
    if (initialTab) setActiveTab(initialTab);
    else if (t === 'approvals') setActiveTab('approvals');
  }, [searchParams, initialTab]);

  const switchTab = (tab: 'inventory' | 'approvals') => {
    setActiveTab(tab);
    const next = new URLSearchParams(searchParams);
    if (tab === 'approvals') next.set('tab', 'approvals');
    else next.delete('tab');
    setSearchParams(next, { replace: true });
  };

  const handleTogglePublish = async (prop: PropertyItem) => {
    const nextPub = !(prop.is_published ?? true);
    try {
      await apiClient.togglePublishProperty(prop.id, nextPub);
      showToast(
        nextPub
          ? `Published "${prop.property_title}" to public marketplace.`
          : `Unpublished "${prop.property_title}" from public marketplace.`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update publish state.');
    }
  };

  const handleApproveProperty = async (prop: PropertyItem, publish: boolean) => {
    setProcessingApprovalId(prop.id);
    setError(null);
    try {
      await apiClient.approveProperty(prop.id, publish);
      showToast(
        publish
          ? `Approved and published "${prop.property_title}" to public marketplace.`
          : `Approved "${prop.property_title}" as draft.`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to approve property.');
    } finally {
      setProcessingApprovalId(null);
    }
  };

  const handleRejectProperty = async (prop: PropertyItem) => {
    setProcessingApprovalId(prop.id);
    setError(null);
    try {
      await apiClient.rejectProperty(prop.id, 'Rejected during agency quality review.');
      showToast(`Rejected "${prop.property_title}".`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reject property.');
    } finally {
      setProcessingApprovalId(null);
    }
  };

  const handleConfirmRequestInfo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requestInfoProp) return;
    setProcessingApprovalId(requestInfoProp.id);
    setError(null);
    try {
      await apiClient.requestInfoProperty(
        requestInfoProp.id,
        requestInfoReason.trim() || 'Please share updated ownership and RERA documents.'
      );
      showToast(`Requested additional information for "${requestInfoProp.property_title}".`);
      setRequestInfoProp(null);
      setRequestInfoReason('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send info request.');
    } finally {
      setProcessingApprovalId(null);
    }
  };

  const handleUploadMediaSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mediaTargetProperty || !mediaFile) return;
    setUploadingMedia(true);
    setError(null);
    try {
      const buffer = await mediaFile.arrayBuffer();
      const bytes = new Uint8Array(buffer);
      let binary = '';
      for (let i = 0; i < bytes.byteLength; i++) {
        binary += String.fromCharCode(bytes[i]);
      }
      await apiClient.uploadPropertyMedia(mediaTargetProperty.id, {
        media_type: mediaType,
        title: mediaTitle.trim() || mediaFile.name,
        filename: mediaFile.name,
        mime_type: mediaFile.type || 'application/octet-stream',
        content_base64: btoa(binary),
      });
      showToast(`Uploaded ${mediaType.replace('_', ' ')} for "${mediaTargetProperty.property_title}".`);
      setMediaTargetProperty(null);
      setMediaTitle('');
      setMediaFile(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to upload media asset.');
    } finally {
      setUploadingMedia(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const handleClearFilters = () => {
    setSearch('');
    setCity('');
    setLocality('');
    setPropertyType('');
    setBhk('');
    setMinPrice('');
    setMaxPrice('');
    setMinArea('');
    setMaxArea('');
    setFurnishingStatus('');
    setPossessionStatus('');
    setPropertyStatus('');
    setSortBy('created_at');
    setSortOrder('desc');
    setPage(1);
  };

  const handleSeedDemo = async () => {
    setSeeding(true);
    setError(null);
    try {
      const seeded = await apiClient.seedDemoProperties();
      showToast(
        `Loaded ${seeded.length} clearly labelled demonstration properties (is_demo=true).`
      );
      setPage(1);
      await loadData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load demonstration properties.'
      );
    } finally {
      setSeeding(false);
    }
  };

  const handleFormSubmit = async (payload: PropertyPayload) => {
    setSubmitting(true);
    setFormError(null);
    try {
      if (editingProperty) {
        await apiClient.updateProperty(editingProperty.id, payload);
        showToast(`Updated "${payload.property_title}".`);
      } else {
        await apiClient.createProperty(payload);
        showToast(`Created "${payload.property_title}".`);
      }
      setFormOpen(false);
      setEditingProperty(null);
      await loadData();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save property.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingProperty) return;
    setDeleting(true);
    try {
      await apiClient.deleteProperty(deletingProperty.id);
      showToast(`Deleted "${deletingProperty.property_title}".`);
      setDeletingProperty(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete property.');
      setDeletingProperty(null);
    } finally {
      setDeleting(false);
    }
  };

  const hasActiveFilters = Boolean(
    search ||
      city ||
      locality ||
      propertyType ||
      bhk ||
      minPrice ||
      maxPrice ||
      minArea ||
      maxArea ||
      furnishingStatus ||
      possessionStatus ||
      propertyStatus
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Property Inventory"
        eyebrow="Real Estate Catalog"
        description={`Manage ${user?.agency_name || 'your agency'}'s verified listings and demonstration properties.`}
        actions={
          canCreateOrEdit ? (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void handleSeedDemo()}
                disabled={seeding}
                className="inline-flex items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50"
              >
                {seeding ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                )}
                Load Demo Inventory
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditingProperty(null);
                  setFormError(null);
                  setFormOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white shadow-glow-sm hover:bg-propnexa-700"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Property
              </button>
            </div>
          ) : undefined
        }
      />

      {toast && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{toast}</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {/* Property Overview KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Total Properties</p>
          <p className="mt-1 font-display text-2xl font-bold text-slate-900">
            {summary?.total_properties ?? 0}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Published Live</p>
          <p className="mt-1 font-display text-2xl font-bold text-emerald-600">
            {summary?.published_properties ?? summary?.available_properties ?? 0}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Pending Approvals</p>
          <p className="mt-1 font-display text-2xl font-bold text-amber-600">
            {summary?.pending_approvals_count ?? pendingApprovals.length}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Sold</p>
          <p className="mt-1 font-display text-2xl font-bold text-slate-700">
            {summary?.sold_properties ?? 0}
          </p>
        </Card>
        <Card className="col-span-2 border-amber-200/80 bg-amber-50/40 p-4 lg:col-span-1">
          <p className="flex items-center gap-1 text-xs font-semibold text-amber-800">
            <AlertTriangle className="h-3.5 w-3.5" /> Demo Inventory
          </p>
          <p className="mt-1 font-display text-2xl font-bold text-amber-900">
            {summary?.demo_properties ?? 0}
            <span className="ml-1.5 text-xs font-normal text-amber-700">
              / {summary?.verified_properties ?? 0} verified
            </span>
          </p>
        </Card>
      </div>

      {/* Inventory vs Owner Approvals Tabs */}
      {canCreateOrEdit && (
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3">
          <button
            type="button"
            onClick={() => switchTab('inventory')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
              activeTab === 'inventory'
                ? 'bg-propnexa-600 text-white shadow-sm'
                : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Building2 className="h-3.5 w-3.5" />
            All Inventory ({total})
          </button>
          <button
            type="button"
            onClick={() => switchTab('approvals')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
              activeTab === 'approvals'
                ? 'bg-propnexa-600 text-white shadow-sm'
                : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            Pending Owner Approvals
            {pendingApprovals.length > 0 && (
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  activeTab === 'approvals'
                    ? 'bg-white text-propnexa-700'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                {pendingApprovals.length}
              </span>
            )}
          </button>
        </div>
      )}

      {activeTab === 'approvals' ? (
        pendingApprovals.length === 0 ? (
          <EmptyState
            icon={CheckCircle2}
            title="No pending owner property submissions"
            description="When property owners or buyers submit properties via the public Post Property page, they appear here for review before going live."
            action={
              <button
                type="button"
                onClick={() => switchTab('inventory')}
                className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Back to Inventory
              </button>
            }
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {pendingApprovals.map((prop) => {
              const primaryImg = prop.images.find((i) => i.is_primary) || prop.images[0] || null;
              const isBusy = processingApprovalId === prop.id;
              return (
                <Card key={prop.id} className="overflow-hidden p-0">
                  <div className="flex flex-col sm:flex-row">
                    <div className="relative h-44 w-full shrink-0 bg-slate-900 sm:h-auto sm:w-48">
                      {primaryImg ? (
                        <img
                          src={resolvePropertyImageUrl(primaryImg.image_url)}
                          alt={prop.property_title}
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        <div className="flex h-full items-center justify-center text-slate-400">
                          <Home className="h-7 w-7" />
                        </div>
                      )}
                      <span
                        className={`absolute left-2.5 top-2.5 rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                          prop.approval_status === 'info_requested'
                            ? 'bg-sky-400 text-slate-950'
                            : 'bg-amber-400 text-slate-950'
                        }`}
                      >
                        {prop.approval_status === 'info_requested' ? 'Info Requested' : 'Pending Review'}
                      </span>
                    </div>

                    <div className="flex flex-1 flex-col justify-between p-4">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="text-[11px] font-semibold uppercase tracking-wide text-propnexa-600">
                              {prop.listing_purpose === 'rent' ? 'For Rent' : 'For Sale'} · {prop.property_type}
                            </p>
                            <h3 className="font-display text-sm font-bold text-slate-900">
                              {prop.property_title}
                            </h3>
                          </div>
                          <span className="font-display text-sm font-bold text-slate-900">
                            {formatInrPrice(prop.price)}
                          </span>
                        </div>
                        <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
                          <MapPin className="h-3.5 w-3.5 text-slate-400" />
                          {prop.locality}, {prop.city}
                        </p>

                        <div className="mt-3 space-y-1 rounded-xl border border-slate-100 bg-slate-50 p-2.5 text-[11px] text-slate-600">
                          <p className="flex items-center gap-1.5 font-semibold text-slate-800">
                            <User className="h-3 w-3 text-slate-400" />
                            Submitted by: {prop.owner_name || 'Public Owner'}
                          </p>
                          {prop.owner_phone && (
                            <p className="flex items-center gap-1.5">
                              <Phone className="h-3 w-3 text-slate-400" />
                              {prop.owner_phone}
                            </p>
                          )}
                          {prop.owner_email && (
                            <p className="flex items-center gap-1.5">
                              <Mail className="h-3 w-3 text-slate-400" />
                              {prop.owner_email}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="mt-4 flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleApproveProperty(prop, true)}
                          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          {isBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                          Approve &amp; Publish
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleRejectProperty(prop)}
                          className="inline-flex items-center justify-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Reject
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => {
                            setRequestInfoProp(prop);
                            setRequestInfoReason('');
                          }}
                          className="inline-flex items-center justify-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-xs font-semibold text-sky-700 hover:bg-sky-100 disabled:opacity-50"
                        >
                          <MessageSquare className="h-3.5 w-3.5" />
                          Request Info
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingProperty(prop);
                            setFormError(null);
                            setFormOpen(true);
                          }}
                          className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50"
                          title="Edit submission details"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setViewingProperty(prop)}
                          className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50"
                          title="Inspect details"
                        >
                          <Eye className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        )
      ) : (
        <>

      {/* Search & Filters */}
      <Card className="p-4 space-y-3">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-4">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search by title, project, developer, city, or locality..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs text-slate-900 placeholder-slate-400 focus:border-propnexa-600 focus:bg-white focus:outline-none"
            />
          </div>

          <input
            type="text"
            value={city}
            onChange={(e) => {
              setCity(e.target.value);
              setPage(1);
            }}
            placeholder="Filter City (e.g. Bengaluru)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs focus:border-propnexa-600 focus:bg-white focus:outline-none"
          />

          <input
            type="text"
            value={locality}
            onChange={(e) => {
              setLocality(e.target.value);
              setPage(1);
            }}
            placeholder="Filter Locality (e.g. Whitefield)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs focus:border-propnexa-600 focus:bg-white focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <select
            aria-label="Property Type"
            value={propertyType}
            onChange={(e) => {
              setPropertyType(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          >
            <option value="">All Types</option>
            <option value="Apartment">Apartment</option>
            <option value="Villa">Villa</option>
            <option value="Independent House">Independent House</option>
            <option value="Plot">Plot</option>
            <option value="Commercial Property">Commercial Property</option>
          </select>

          <input
            type="text"
            value={bhk}
            onChange={(e) => {
              setBhk(e.target.value);
              setPage(1);
            }}
            placeholder="BHK (e.g. 3 BHK)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          />

          <input
            type="number"
            min={0}
            value={minPrice}
            onChange={(e) => {
              setMinPrice(e.target.value);
              setPage(1);
            }}
            placeholder="Min Price (₹)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          />

          <input
            type="number"
            min={0}
            value={maxPrice}
            onChange={(e) => {
              setMaxPrice(e.target.value);
              setPage(1);
            }}
            placeholder="Max Price (₹)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          />

          <input
            type="number"
            min={0}
            value={minArea}
            onChange={(e) => {
              setMinArea(e.target.value);
              setPage(1);
            }}
            placeholder="Min Area (sq.ft)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          />

          <input
            type="number"
            min={0}
            value={maxArea}
            onChange={(e) => {
              setMaxArea(e.target.value);
              setPage(1);
            }}
            placeholder="Max Area (sq.ft)"
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          />

          <select
            aria-label="Furnishing Status"
            value={furnishingStatus}
            onChange={(e) => {
              setFurnishingStatus(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          >
            <option value="">All Furnishing</option>
            <option value="Unfurnished">Unfurnished</option>
            <option value="Semi-Furnished">Semi-Furnished</option>
            <option value="Fully Furnished">Fully Furnished</option>
          </select>

          <select
            aria-label="Possession Status"
            value={possessionStatus}
            onChange={(e) => {
              setPossessionStatus(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          >
            <option value="">All Possession</option>
            <option value="Ready to Move">Ready to Move</option>
            <option value="Under Construction">Under Construction</option>
          </select>

          <select
            aria-label="Property Status"
            value={propertyStatus}
            onChange={(e) => {
              setPropertyStatus(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="Available">Available</option>
            <option value="Under Construction">Under Construction</option>
            <option value="Sold">Sold</option>
            <option value="Rented">Rented</option>
            <option value="Inactive">Inactive</option>
          </select>

          <select
            aria-label="Sort Properties"
            value={`${sortBy}:${sortOrder}`}
            onChange={(e) => {
              const [col, ord] = e.target.value.split(':') as [
                'created_at' | 'price' | 'area' | 'relevance',
                'asc' | 'desc',
              ];
              setSortBy(col);
              setSortOrder(ord);
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
          >
            <option value="created_at:desc">Newest First</option>
            <option value="created_at:asc">Oldest First</option>
            <option value="price:asc">Price: Low to High</option>
            <option value="price:desc">Price: High to Low</option>
            <option value="area:asc">Area: Low to High</option>
            <option value="area:desc">Area: High to Low</option>
            <option value="relevance:desc">Relevance</option>
          </select>

          <button
            type="button"
            onClick={handleClearFilters}
            disabled={!hasActiveFilters && sortBy === 'created_at' && sortOrder === 'desc'}
            className="col-span-2 sm:col-span-1 lg:col-span-2 inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-40"
          >
            <FilterX className="h-3.5 w-3.5" />
            Clear Filters
          </button>
        </div>
      </Card>

      {/* Property Listing Grid */}
      {loading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <Card key={i} className="h-80 animate-pulse bg-slate-100/80">
              <div />
            </Card>
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Building2}
          title="No properties match your criteria"
          description={
            hasActiveFilters
              ? 'Try clearing or adjusting your search filters to see more listings.'
              : 'Add your first agency property listing or load the clearly labelled demonstration inventory.'
          }
          action={
            hasActiveFilters ? (
              <button
                type="button"
                onClick={handleClearFilters}
                className="btn-secondary text-xs"
              >
                Clear All Filters
              </button>
            ) : canCreateOrEdit ? (
              <button
                type="button"
                onClick={() => void handleSeedDemo()}
                className="btn-primary text-xs"
              >
                Load Demo Inventory
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {items.map((prop) => {
            const primaryImg =
              prop.images.find((i) => i.is_primary) || prop.images[0] || null;
            return (
              <Card
                key={prop.id}
                className="flex flex-col overflow-hidden p-0 transition-shadow hover:shadow-elevated"
              >
                {/* Image banner */}
                <div className="relative h-44 w-full bg-slate-100">
                  <img
                    src={
                      primaryImg && !primaryImg.image_url.startsWith('data:image/svg+xml')
                        ? resolvePropertyImageUrl(primaryImg.image_url)
                        : getCategoryFallbackImage(prop.property_type)
                    }
                    alt={prop.property_title}
                    loading="lazy"
                    onError={(e) => {
                      if (!e.currentTarget.dataset.fallbackApplied) {
                        e.currentTarget.dataset.fallbackApplied = '1';
                        e.currentTarget.src = getCategoryFallbackImage(prop.property_type);
                      }
                    }}
                    className="h-full w-full object-cover"
                  />

                  <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold backdrop-blur-sm ${
                        STATUS_BADGE_STYLES[prop.property_status] ||
                        'bg-white/90 text-slate-700 border-slate-200'
                      }`}
                    >
                      {prop.property_status}
                    </span>
                    {prop.is_published && prop.approval_status !== 'pending' ? (
                      <span className="rounded-full bg-emerald-600/95 px-2.5 py-0.5 text-[10px] font-bold text-white">
                        Live
                      </span>
                    ) : prop.approval_status === 'pending' ? (
                      <span className="rounded-full bg-amber-500/95 px-2.5 py-0.5 text-[10px] font-bold text-white">
                        Pending
                      </span>
                    ) : (
                      <span className="rounded-full bg-slate-700/90 px-2.5 py-0.5 text-[10px] font-bold text-white">
                        Draft
                      </span>
                    )}
                    {prop.is_demo && (
                      <span className="rounded-full border border-amber-300 bg-amber-400/95 px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
                        DEMO
                      </span>
                    )}
                  </div>
                </div>

                {/* Card body */}
                <div className="flex flex-1 flex-col justify-between p-4">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-propnexa-600">
                          {prop.project_name}
                        </p>
                        <h3 className="mt-0.5 line-clamp-1 font-display text-sm font-bold text-slate-900">
                          {prop.property_title}
                        </h3>
                      </div>
                    </div>

                    <p className="mt-1.5 flex items-center gap-1 text-xs text-slate-500">
                      <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                      <span className="truncate">
                        {prop.locality}, {prop.city}
                      </span>
                    </p>

                    <div className="mt-3 flex items-baseline justify-between border-y border-slate-100 py-2.5">
                      <span className="font-display text-lg font-bold text-slate-900">
                        {formatInrPrice(prop.price)}
                      </span>
                      <span className="text-[11px] font-medium text-slate-500">
                        {prop.possession_status}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs text-slate-600">
                      <span className="font-semibold text-slate-800">
                        {prop.bhk || prop.property_type}
                      </span>
                      {prop.built_up_area && (
                        <span className="flex items-center gap-1">
                          <Ruler className="h-3.5 w-3.5 text-slate-400" />
                          {prop.built_up_area} sq.ft
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Card actions */}
                  <div className="mt-4 flex items-center gap-2 pt-2">
                    <button
                      type="button"
                      onClick={() => setViewingProperty(prop)}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Details
                    </button>
                    {canCreateOrEdit && prop.approval_status !== 'pending' && (
                      <button
                        type="button"
                        onClick={() => void handleTogglePublish(prop)}
                        title={prop.is_published ? 'Unpublish from marketplace' : 'Publish to marketplace'}
                        className={`inline-flex items-center justify-center rounded-lg border p-1.5 transition ${
                          prop.is_published
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                            : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                        }`}
                      >
                        {prop.is_published ? <Globe className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                      </button>
                    )}
                    {canCreateOrEdit && (
                      <button
                        type="button"
                        onClick={() => {
                          setMediaTargetProperty(prop);
                          setMediaType('floor_plan');
                          setMediaTitle('');
                          setMediaFile(null);
                        }}
                        title="Upload Video / Floor Plan / Brochure"
                        className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 hover:text-propnexa-700"
                      >
                        <Upload className="h-3.5 w-3.5" />
                      </button>
                    )}
                    {canCreateOrEdit && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingProperty(prop);
                          setFormError(null);
                          setFormOpen(true);
                        }}
                        aria-label={`Edit ${prop.property_title}`}
                        className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 hover:text-propnexa-700"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                    )}
                    {canDelete && (
                      <button
                        type="button"
                        onClick={() => setDeletingProperty(prop)}
                        aria-label={`Delete ${prop.property_title}`}
                        className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Pagination */}
      {total > 0 && (
        <div className="flex items-center justify-between border-t border-slate-200 pt-4 text-xs text-slate-600">
          <span>
            Showing page <strong className="text-slate-900">{page}</strong> of{' '}
            <strong className="text-slate-900">{totalPages}</strong> ({total}{' '}
            properties)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-medium hover:bg-slate-50 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 font-medium hover:bg-slate-50 disabled:opacity-40"
            >
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
        </>
      )}

      {/* Property Media Upload Modal (Video, Floor Plan, Brochure) */}
      {mediaTargetProperty && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
          <form
            onSubmit={(e) => void handleUploadMediaSubmit(e)}
            className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl space-y-4"
          >
            <div>
              <h3 className="font-display text-base font-bold text-slate-900">
                Upload Property Media
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Attach a walkthrough video, floor plan, or brochure to{' '}
                <strong className="text-slate-700">{mediaTargetProperty.property_title}</strong>.
              </p>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Media Type</label>
              <select
                value={mediaType}
                onChange={(e) => setMediaType(e.target.value as 'video' | 'floor_plan' | 'brochure' | 'document')}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
              >
                <option value="floor_plan">Floor Plan (PNG / JPG / PDF)</option>
                <option value="video">Walkthrough Video (MP4 / WebM)</option>
                <option value="brochure">Property Brochure (PDF)</option>
                <option value="document">Spec / Legal Document</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Title</label>
              <input
                type="text"
                value={mediaTitle}
                onChange={(e) => setMediaTitle(e.target.value)}
                placeholder="e.g., 3 BHK East-Facing Floor Plan"
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs focus:border-propnexa-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Select File</label>
              <input
                type="file"
                required
                onChange={(e) => setMediaFile(e.target.files?.[0] || null)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setMediaTargetProperty(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={uploadingMedia || !mediaFile}
                className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
              >
                {uploadingMedia && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Upload Media
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Add / Edit Modal */}
      <PropertyFormModal
        open={formOpen}
        initialProperty={editingProperty}
        submitting={submitting}
        error={formError}
        onClose={() => {
          setFormOpen(false);
          setEditingProperty(null);
        }}
        onSubmit={handleFormSubmit}
      />

      {/* Details Modal */}
      <PropertyDetailsModal
        property={viewingProperty}
        canEdit={canCreateOrEdit}
        onClose={() => setViewingProperty(null)}
        onPropertyUpdated={(updated) => {
          setViewingProperty(updated);
          setItems((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
        }}
        onSelectProperty={(selected) => setViewingProperty(selected)}
      />

      {/* Delete Confirmation Dialog */}
      {deletingProperty && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <h3 className="font-display text-base font-bold text-slate-900">
              Delete Property Listing?
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              Are you sure you want to permanently remove{' '}
              <strong className="text-slate-900">
                {deletingProperty.property_title}
              </strong>{' '}
              and its attached images? This action cannot be undone.
            </p>
            <div className="mt-5 flex justify-end gap-2.5">
              <button
                type="button"
                onClick={() => setDeletingProperty(null)}
                className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={() => void handleConfirmDelete()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
              >
                {deleting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Delete Property
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Request Additional Info Modal */}
      {requestInfoProp && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <h3 className="font-display text-base font-bold text-slate-900">
              Request Additional Information
            </h3>
            <p className="mt-1 text-xs text-slate-600">
              Send a clarification note to{' '}
              <strong className="text-slate-900">
                {requestInfoProp.owner_name || 'Property Owner'}
              </strong>{' '}
              regarding <strong className="text-slate-900">{requestInfoProp.property_title}</strong>.
            </p>
            <form onSubmit={(e) => void handleConfirmRequestInfo(e)} className="mt-4 space-y-3">
              <textarea
                rows={3}
                required
                value={requestInfoReason}
                onChange={(e) => setRequestInfoReason(e.target.value)}
                placeholder="e.g., Please upload clear interior photographs and confirm RERA registration ID."
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-none"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setRequestInfoProp(null)}
                  className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={processingApprovalId === requestInfoProp.id}
                  className="rounded-xl bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-700 disabled:opacity-60"
                >
                  Send Request
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
