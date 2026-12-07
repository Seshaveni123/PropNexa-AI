import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BedDouble,
  Heart,
  MapPin,
  Maximize2,
  ShieldCheck,
} from 'lucide-react';
import { formatInrPrice, resolvePropertyImageUrl } from './PropertyDetailsModal';
import type { PropertyItem } from '../types';

const FALLBACK_IMAGES: Record<string, string> = {
  Apartment: '/property-photos/apartment/apartment_01.jpg',
  Villa: '/property-photos/villa/villa_01.jpg',
  'Independent House': '/property-photos/house/house_01.jpg',
  Plot: '/property-photos/plot/plot_01.jpg',
  'Residential Plot': '/property-photos/plot/plot_03.jpg',
  'Agricultural Land': '/property-photos/farmland/farmland_01.jpg',
  'Commercial Property': '/property-photos/commercial/commercial_01.jpg',
  'Office Space': '/property-photos/office/office_01.jpg',
  Shop: '/property-photos/shop/shop_04.jpg',
  Penthouse: '/property-photos/penthouse/penthouse_01.jpg',
};

export function getCategoryFallbackImage(propertyType?: string | null): string {
  if (!propertyType) return FALLBACK_IMAGES.Apartment;
  return FALLBACK_IMAGES[propertyType] || FALLBACK_IMAGES.Apartment;
}

export function getPropertyHeroImage(property: PropertyItem): string {
  const primary = property.images?.find((img) => img.is_primary) || property.images?.[0];
  if (primary?.image_url && !primary.image_url.startsWith('data:image/svg+xml')) {
    const raw = primary.image_url;
    if (raw.startsWith('/api/properties/media/')) {
      return resolvePropertyImageUrl(raw.replace('/api/properties/media/', '/api/public/properties/media/'));
    }
    return resolvePropertyImageUrl(raw);
  }
  return getCategoryFallbackImage(property.property_type);
}

interface MarketplacePropertyCardProps {
  property: PropertyItem;
  isSaved?: boolean;
  onToggleSave?: (propertyId: number) => void;
  layout?: 'grid' | 'list';
}

export const MarketplacePropertyCard: React.FC<MarketplacePropertyCardProps> = ({
  property,
  isSaved = false,
  onToggleSave,
  layout = 'grid',
}) => {
  const heroImg = getPropertyHeroImage(property);
  const purposeLabel = property.listing_purpose === 'rent' ? 'For Rent' : 'For Sale';
  const priceDisplay =
    property.listing_purpose === 'rent'
      ? `${formatInrPrice(property.price)}/mo`
      : formatInrPrice(property.price);

  return (
    <div
      className={`group rounded-2xl border border-slate-200/90 bg-white overflow-hidden shadow-card transition-all duration-300 hover:-translate-y-1 hover:shadow-elevated hover:border-propnexa-300 ${
        layout === 'list' ? 'flex flex-col sm:flex-row' : 'flex flex-col h-full'
      }`}
    >
      {/* Image */}
      <div
        className={`relative overflow-hidden bg-slate-100 shrink-0 ${
          layout === 'list' ? 'h-52 sm:h-auto sm:w-72' : 'h-48 w-full'
        }`}
      >
        <Link to={`/properties/${property.id}`} className="block h-full w-full">
          <img
            src={heroImg}
            alt={property.property_title}
            loading="lazy"
            onError={(e) => {
              if (!e.currentTarget.dataset.fallbackApplied) {
                e.currentTarget.dataset.fallbackApplied = '1';
                e.currentTarget.src = getCategoryFallbackImage(property.property_type);
              }
            }}
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        </Link>
        <div className="absolute top-3 left-3 flex flex-wrap items-center gap-1.5">
          <span className="rounded-full bg-slate-900/85 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white backdrop-blur-xs">
            {purposeLabel}
          </span>
          <span className="rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-bold text-slate-800 shadow-xs">
            {property.property_type}
          </span>
          {property.featured && (
            <span className="rounded-full bg-amber-500 px-2.5 py-0.5 text-[10px] font-bold text-slate-950">
              Featured
            </span>
          )}
        </div>
        {property.is_demo && (
          <span className="absolute bottom-2.5 left-3 rounded-md bg-purple-900/90 px-2 py-0.5 text-[10px] font-bold uppercase text-purple-100">
            Sample / Demo
          </span>
        )}
        {onToggleSave && (
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              onToggleSave(property.id);
            }}
            aria-label={isSaved ? 'Remove from saved properties' : 'Save property'}
            className={`absolute top-3 right-3 flex h-8 w-8 items-center justify-center rounded-full shadow-sm transition ${
              isSaved
                ? 'bg-rose-500 text-white'
                : 'bg-white/90 text-slate-700 hover:bg-white hover:text-rose-600'
            }`}
          >
            <Heart className={`h-4 w-4 ${isSaved ? 'fill-current' : ''}`} />
          </button>
        )}
      </div>

      {/* Body */}
      <div className="flex flex-1 flex-col justify-between p-4">
        <div className="space-y-2">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-lg font-extrabold text-propnexa-700">{priceDisplay}</p>
              <Link
                to={`/properties/${property.id}`}
                className="mt-0.5 block text-sm font-bold text-slate-900 hover:text-propnexa-700 line-clamp-1"
              >
                {property.property_title}
              </Link>
            </div>
            {property.rera_number && (
              <span
                title={`RERA: ${property.rera_number}`}
                className="inline-flex items-center gap-0.5 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700 shrink-0"
              >
                <ShieldCheck className="h-3 w-3" />
                RERA
              </span>
            )}
          </div>

          <p className="flex items-center gap-1 text-xs text-slate-600">
            <MapPin className="h-3.5 w-3.5 text-slate-400 shrink-0" />
            <span className="truncate">
              {property.locality}, {property.city}
            </span>
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] font-medium text-slate-700">
            {property.bhk && (
              <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5">
                <BedDouble className="h-3 w-3 text-slate-500" />
                {property.bhk}
              </span>
            )}
            {property.built_up_area && (
              <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5">
                <Maximize2 className="h-3 w-3 text-slate-500" />
                {property.built_up_area.toLocaleString('en-IN')} sq ft
              </span>
            )}
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-600">
              {property.possession_status}
            </span>
          </div>

          {property.description && (
            <p className="text-xs text-slate-500 line-clamp-2 pt-0.5">
              {property.description}
            </p>
          )}
        </div>

        <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
          <span className="text-[11px] font-semibold text-slate-500 truncate max-w-[55%]">
            {property.project_name}
          </span>
          <Link
            to={`/properties/${property.id}`}
            className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-propnexa-700 transition"
          >
            View Details
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
};
