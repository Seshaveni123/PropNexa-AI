import React, { useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { MarketplacePropertyCard } from './MarketplacePropertyCard';
import type { PropertyItem } from '../types';

interface PropertyCarouselProps {
  properties: PropertyItem[];
  savedIds?: Set<number>;
  onToggleSave?: (propertyId: number) => void;
  autoPlayMs?: number;
}

export const PropertyCarousel: React.FC<PropertyCarouselProps> = ({
  properties,
  savedIds,
  onToggleSave,
  autoPlayMs = 4000,
}) => {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const [paused, setPaused] = useState(false);

  const scrollByCard = (direction: 'prev' | 'next') => {
    const el = trackRef.current;
    if (!el) return;
    const step = Math.min(360, el.clientWidth * 0.85);
    if (direction === 'next') {
      if (el.scrollLeft + el.clientWidth >= el.scrollWidth - 16) {
        el.scrollTo({ left: 0, behavior: 'smooth' });
      } else {
        el.scrollBy({ left: step, behavior: 'smooth' });
      }
    } else {
      if (el.scrollLeft <= 16) {
        el.scrollTo({ left: el.scrollWidth, behavior: 'smooth' });
      } else {
        el.scrollBy({ left: -step, behavior: 'smooth' });
      }
    }
  };

  useEffect(() => {
    if (paused || properties.length <= 1) return;
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) return;

    const timer = window.setInterval(() => {
      scrollByCard('next');
    }, autoPlayMs);
    return () => window.clearInterval(timer);
  }, [paused, properties.length, autoPlayMs]);

  if (properties.length === 0) return null;

  return (
    <div
      className="relative group/carousel"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      {/* Controls */}
      <div className="mb-3 flex items-center justify-end gap-2">
        <button
          type="button"
          onClick={() => scrollByCard('prev')}
          aria-label="Previous properties"
          className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-700 shadow-xs hover:bg-slate-50 hover:text-propnexa-700 transition"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => scrollByCard('next')}
          aria-label="Next properties"
          className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-700 shadow-xs hover:bg-slate-50 hover:text-propnexa-700 transition"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>

      {/* Horizontal Smooth Track */}
      <div
        ref={trackRef}
        className="flex gap-5 overflow-x-auto pb-3 snap-x snap-mandatory scroll-smooth"
        style={{ scrollbarWidth: 'thin' }}
      >
        {properties.map((prop) => (
          <div
            key={prop.id}
            className="w-[85vw] sm:w-[330px] lg:w-[310px] shrink-0 snap-start"
          >
            <MarketplacePropertyCard
              property={prop}
              isSaved={savedIds?.has(prop.id)}
              onToggleSave={onToggleSave}
            />
          </div>
        ))}
      </div>
    </div>
  );
};
