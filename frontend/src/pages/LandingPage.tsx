import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  Building2,
  CheckCircle2,
  Compass,
  Headphones,
  Home,
  Loader2,
  Mic,
  PlusCircle,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { PropertyCarousel } from '../components/PropertyCarousel';
import { PublicLayout } from '../components/PublicLayout';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type { PublicHomeResponse } from '../types';

const PROPERTY_CATEGORIES = [
  {
    title: 'Apartments',
    subtitle: 'Modern gated residences',
    to: '/properties?property_type=Apartment',
    image: '/property-photos/apartment/apartment_01.jpg',
  },
  {
    title: 'Independent Houses',
    subtitle: 'Private freehold homes',
    to: '/properties?property_type=Independent+House',
    image: '/property-photos/house/house_01.jpg',
  },
  {
    title: 'Villas',
    subtitle: 'Luxury courtyard living',
    to: '/properties?property_type=Villa',
    image: '/property-photos/villa/villa_01.jpg',
  },
  {
    title: 'Residential Plots',
    subtitle: 'Clear-title gated plots',
    to: '/properties?property_type=Plot',
    image: '/property-photos/plot/plot_01.jpg',
  },
  {
    title: 'Agricultural Land',
    subtitle: 'Farmland & acreage',
    to: '/properties?property_type=Agricultural+Land',
    image: '/property-photos/farmland/farmland_01.jpg',
  },
  {
    title: 'Commercial Properties',
    subtitle: 'High-yield commercial assets',
    to: '/commercial',
    image: '/property-photos/commercial/commercial_01.jpg',
  },
  {
    title: 'Office Spaces',
    subtitle: 'Grade-A IT & corporate floors',
    to: '/properties?property_type=Office+Space',
    image: '/property-photos/office/office_01.jpg',
  },
  {
    title: 'Shops & Retail',
    subtitle: 'High-street & mall frontage',
    to: '/properties?property_type=Shop',
    image: '/property-photos/shop/shop_04.jpg',
  },
  {
    title: 'New Projects',
    subtitle: 'New launch & upcoming towers',
    to: '/new-projects',
    image: '/property-photos/new_project/new_project_01.jpg',
  },
];

const POPULAR_CITIES = [
  {
    name: 'Hyderabad',
    subtitle: 'Kokapet, Gachibowli, Jubilee Hills',
    image: '/property-photos/cities/hyderabad.jpg',
  },
  {
    name: 'Bengaluru',
    subtitle: 'Whitefield, Sarjapur, Indiranagar',
    image: '/property-photos/cities/bengaluru.jpg',
  },
  {
    name: 'Chennai',
    subtitle: 'OMR, Adyar, Anna Nagar',
    image: '/property-photos/cities/chennai.jpg',
  },
  {
    name: 'Mumbai',
    subtitle: 'Powai, Bandra, Worli',
    image: '/property-photos/cities/mumbai.jpg',
  },
  {
    name: 'Delhi NCR',
    subtitle: 'Gurugram, Noida, South Delhi',
    image: '/property-photos/cities/delhi_ncr.jpg',
  },
  {
    name: 'Pune',
    subtitle: 'Baner, Kharadi, Koregaon Park',
    image: '/property-photos/cities/pune.jpg',
  },
  {
    name: 'Visakhapatnam',
    subtitle: 'Madhurawada, Beach Road, MVP',
    image: '/property-photos/cities/visakhapatnam.jpg',
  },
  {
    name: 'Vijayawada',
    subtitle: 'Benz Circle, Poranki, Tadepalli',
    image: '/property-photos/cities/vijayawada.jpg',
  },
];

const HOW_IT_WORKS_STEPS = [
  { step: '01', title: 'Search or Discover', desc: 'Filter real inventory by city, locality, budget, BHK, or category.' },
  { step: '02', title: 'Explore Full Details', desc: 'Review verified specifications, floor plans, RERA IDs, and photo galleries.' },
  { step: '03', title: 'Get AI Recommendations', desc: 'Chat or speak with PropNexa AI to match listings against your exact needs.' },
  { step: '04', title: 'Contact the Agency', desc: 'Submit enquiries or request an immediate advisor callback directly.' },
  { step: '05', title: 'Schedule a Property Visit', desc: 'Book confirmed site visit slots synced with our advisory calendar.' },
  { step: '06', title: 'Close with Confidence', desc: 'Complete buying or renting documentation with transparent guidance.' },
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();

  const [homeData, setHomeData] = useState<PublicHomeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());
  const [recentTab, setRecentTab] = useState<'new_added' | 'new_projects' | 'updated'>('new_added');

  // Hero Search State
  const [searchTab, setSearchTab] = useState<'buy' | 'rent' | 'commercial' | 'plots'>('buy');
  const [searchText, setSearchText] = useState('');
  const [city, setCity] = useState('');
  const [propertyType, setPropertyType] = useState('');
  const [bhk, setBhk] = useState('');
  const [maxBudget, setMaxBudget] = useState('');

  // Contact Agency State
  const [contactName, setContactName] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [contactEmail, setContactEmail] = useState('');
  const [contactMessage, setContactMessage] = useState('');
  const [sendingContact, setSendingContact] = useState(false);
  const [contactFeedback, setContactFeedback] = useState<string | null>(null);

  useEffect(() => {
    document.title = 'PropNexa — Buy, Rent & Discover Verified Real Estate with AI';
    let active = true;
    apiClient
      .getPublicHome()
      .then((res) => {
        if (active) setHomeData(res);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });

    if (isAuthenticated && user?.role === 'buyer') {
      apiClient
        .getBuyerSavedProperties()
        .then((list) => {
          if (active) setSavedIds(new Set(list.map((p) => p.id)));
        })
        .catch(() => {});
    }
    return () => {
      active = false;
    };
  }, [isAuthenticated, user?.role]);

  const handleHeroSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const sp = new URLSearchParams();
    if (searchText.trim()) sp.set('q', searchText.trim());
    if (city.trim()) sp.set('city', city.trim());
    if (propertyType) sp.set('property_type', propertyType);
    if (bhk) sp.set('bhk', bhk);
    if (maxBudget) sp.set('max_price', maxBudget);

    if (searchTab === 'rent') sp.set('listing_purpose', 'rent');
    else if (searchTab === 'buy') sp.set('listing_purpose', 'buy');
    else if (searchTab === 'commercial') sp.set('property_category', 'commercial');
    else if (searchTab === 'plots') sp.set('property_category', 'plots_land');

    navigate(`/properties?${sp.toString()}`);
  };

  const handleToggleSave = async (propertyId: number) => {
    if (!isAuthenticated || user?.role !== 'buyer') {
      navigate('/login', {
        state: { successMessage: 'Sign in with a Buyer account to save properties.' },
      });
      return;
    }
    try {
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
    } catch {
      // Ignore transient errors cleanly
    }
  };

  const handleContactSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAuthenticated) {
      navigate('/login', {
        state: {
          from: '/',
          successMessage: 'Please sign in with your User account to message PropNexa Realty.',
        },
      });
      return;
    }
    setSendingContact(true);
    setContactFeedback(null);
    try {
      const res = await apiClient.submitPublicEnquiry({
        enquiry_type: 'contact',
        full_name: contactName.trim(),
        phone_number: contactPhone.trim(),
        email: contactEmail.trim() || undefined,
        message: contactMessage.trim() || 'General inquiry from PropNexa homepage',
      });
      setContactFeedback(res.message);
      setContactName('');
      setContactPhone('');
      setContactEmail('');
      setContactMessage('');
    } catch (err) {
      setContactFeedback(
        err instanceof Error ? err.message : 'Unable to send message right now.'
      );
    } finally {
      setSendingContact(false);
    }
  };

  const cityCountsMap = new Map<string, number>();
  homeData?.cities?.forEach((c) => cityCountsMap.set(c.city.toLowerCase(), c.property_count));

  const recentList =
    recentTab === 'new_projects'
      ? homeData?.new_projects || []
      : recentTab === 'updated'
      ? homeData?.recently_updated || []
      : homeData?.newly_added || [];

  return (
    <PublicLayout agency={homeData?.agency}>
      {/* HERO SECTION */}
      <section className="relative overflow-hidden bg-slate-950 text-white">
        <img
          src="/property-photos/villa/villa_03.jpg"
          alt="Modern residential architecture"
          className="absolute inset-0 h-full w-full object-cover opacity-35"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-slate-950/75 via-slate-950/65 to-slate-950/90" />

        <div className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
          <div className="mx-auto max-w-3xl text-center space-y-4">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-propnexa-400/40 bg-propnexa-500/15 px-3.5 py-1 text-xs font-semibold text-propnexa-200 backdrop-blur-xs">
              <Sparkles className="h-3.5 w-3.5 text-amber-400" />
              AI-Powered Real Estate Marketplace
            </span>
            <h1 className="text-3xl font-extrabold tracking-tight sm:text-5xl leading-tight">
              Discover Verified Homes, Commercial Spaces & Plots Built Around You
            </h1>
            <p className="text-sm sm:text-base text-slate-300 max-w-2xl mx-auto">
              Search live agency inventory across India’s top cities, explore rich floor plans and RERA details, or ask PropNexa AI to find your ideal match in seconds.
            </p>
          </div>

          {/* Interactive Tabbed Search Component */}
          <form
            onSubmit={handleHeroSearch}
            className="mx-auto mt-10 max-w-5xl rounded-2xl border border-white/15 bg-white p-4 text-slate-900 shadow-2xl sm:p-5"
          >
            {/* Purpose Tabs */}
            <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-100 pb-3 mb-4">
              {[
                { id: 'buy', label: 'Buy' },
                { id: 'rent', label: 'Rent' },
                { id: 'commercial', label: 'Commercial' },
                { id: 'plots', label: 'Plots & Land' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setSearchTab(t.id as any)}
                  className={`rounded-xl px-4 py-2 text-xs font-bold transition ${
                    searchTab === t.id
                      ? 'bg-propnexa-600 text-white shadow-xs'
                      : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {t.label}
                </button>
              ))}
              <Link
                to="/ai-discovery"
                className="ml-auto inline-flex items-center gap-1.5 rounded-xl bg-amber-50 border border-amber-200 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
              >
                <Bot className="h-3.5 w-3.5" />
                Ask AI Instead
              </Link>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-12">
              <div className="lg:col-span-4 relative">
                <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                  placeholder="City, locality, project, or property..."
                  className="w-full rounded-xl border border-slate-200 py-2.5 pl-9 pr-3 text-xs font-medium text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div className="lg:col-span-2">
                <input
                  type="text"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="City (e.g. Hyderabad)"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-xs font-medium text-slate-900 focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div className="lg:col-span-2">
                <select
                  value={propertyType}
                  onChange={(e) => setPropertyType(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-medium text-slate-700"
                >
                  <option value="">All Property Types</option>
                  <option value="Apartment">Apartment</option>
                  <option value="Villa">Villa</option>
                  <option value="Independent House">Independent House</option>
                  <option value="Plot">Residential Plot</option>
                  <option value="Agricultural Land">Agricultural Land</option>
                  <option value="Commercial Property">Commercial</option>
                  <option value="Office Space">Office Space</option>
                  <option value="Shop">Shop</option>
                </select>
              </div>

              <div className="lg:col-span-2">
                <select
                  value={bhk}
                  onChange={(e) => setBhk(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-medium text-slate-700"
                >
                  <option value="">Any BHK</option>
                  <option value="1 BHK">1 BHK</option>
                  <option value="2 BHK">2 BHK</option>
                  <option value="3 BHK">3 BHK</option>
                  <option value="4 BHK">4+ BHK</option>
                </select>
              </div>

              <div className="lg:col-span-2">
                <select
                  value={maxBudget}
                  onChange={(e) => setMaxBudget(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-medium text-slate-700"
                >
                  <option value="">Any Budget</option>
                  <option value="8000000">Under ₹80 L</option>
                  <option value="15000000">Under ₹1.5 Cr</option>
                  <option value="25000000">Under ₹2.5 Cr</option>
                  <option value="50000000">Under ₹5 Cr</option>
                </select>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                <span>Popular:</span>
                {['Hyderabad', 'Bengaluru', 'Mumbai', 'Pune'].map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => navigate(`/properties?city=${encodeURIComponent(c)}`)}
                    className="rounded-full bg-slate-100 px-2.5 py-0.5 font-semibold text-slate-700 hover:bg-propnexa-50 hover:text-propnexa-700"
                  >
                    {c}
                  </button>
                ))}
              </div>
              <button
                type="submit"
                className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-6 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-propnexa-700 transition"
              >
                <Search className="h-4 w-4" />
                Search Properties
              </button>
            </div>
          </form>
        </div>
      </section>

      {/* FEATURED PROPERTIES CAROUSEL */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-6">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
              Handpicked Listings
            </span>
            <h2 className="mt-1 text-2xl font-extrabold text-slate-900">
              Featured Properties
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Hover any card to pause auto-scroll or use navigation arrows to browse.
            </p>
          </div>
          <Link
            to="/properties?featured=true"
            className="inline-flex items-center gap-1 text-xs font-bold text-propnexa-700 hover:underline"
          >
            View All Featured
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="flex h-48 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-propnexa-600" />
          </div>
        ) : (homeData?.featured_properties?.length || 0) === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
            No published featured properties yet. Check back soon or explore all listings.
          </div>
        ) : (
          <PropertyCarousel
            properties={homeData!.featured_properties}
            savedIds={savedIds}
            onToggleSave={handleToggleSave}
          />
        )}
      </section>

      {/* PROPERTY CATEGORIES */}
      <section className="bg-white border-y border-slate-200/80 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8">
            <span className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
              Explore By Segment
            </span>
            <h2 className="mt-1 text-2xl font-extrabold text-slate-900">
              Browse Property Categories
            </h2>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            {PROPERTY_CATEGORIES.map((cat) => (
              <Link
                key={cat.title}
                to={cat.to}
                className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-900 h-40 shadow-xs"
              >
                <img
                  src={cat.image}
                  alt={cat.title}
                  loading="lazy"
                  className="h-full w-full object-cover opacity-75 transition duration-500 group-hover:scale-110"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-slate-950/90 via-slate-950/35 to-transparent" />
                <div className="absolute bottom-3 left-3 right-3 text-white">
                  <p className="text-sm font-bold leading-snug">{cat.title}</p>
                  <p className="text-[11px] text-slate-200">{cat.subtitle}</p>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* NEW PROJECTS & RECENT LISTINGS */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
              Live Database Inventory
            </span>
            <h2 className="mt-1 text-2xl font-extrabold text-slate-900">
              New Projects & Recent Listings
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-slate-200/70 p-1">
            {[
              { id: 'new_added', label: 'Newly Added' },
              { id: 'new_projects', label: 'New Residential Projects' },
              { id: 'updated', label: 'Recently Updated' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setRecentTab(t.id as any)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  recentTab === t.id
                    ? 'bg-white text-slate-900 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {recentList.length === 0 ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
            No listings in this category right now.{' '}
            <Link to="/properties" className="font-semibold text-propnexa-700 hover:underline">
              Browse all properties
            </Link>
          </div>
        ) : (
          <PropertyCarousel
            properties={recentList}
            savedIds={savedIds}
            onToggleSave={handleToggleSave}
            autoPlayMs={5000}
          />
        )}
      </section>

      {/* POPULAR INDIAN CITIES */}
      <section className="bg-white border-y border-slate-200/80 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8 flex flex-col sm:flex-row sm:items-end justify-between gap-2">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
                Top Markets
              </span>
              <h2 className="mt-1 text-2xl font-extrabold text-slate-900">
                Explore Properties Across India
              </h2>
            </div>
            <Link
              to="/properties"
              className="text-xs font-bold text-propnexa-700 hover:underline inline-flex items-center gap-1"
            >
              All Locations
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {POPULAR_CITIES.map((c) => {
              const realCount = cityCountsMap.get(c.name.toLowerCase());
              return (
                <Link
                  key={c.name}
                  to={`/properties?city=${encodeURIComponent(c.name)}`}
                  className="group flex items-center gap-3.5 rounded-2xl border border-slate-200 bg-slate-50/70 p-3 hover:border-propnexa-300 hover:bg-white transition shadow-xs"
                >
                  <img
                    src={c.image}
                    alt={c.name}
                    loading="lazy"
                    className="h-16 w-16 rounded-xl object-cover shrink-0 transition group-hover:scale-105"
                  />
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-slate-900">{c.name}</p>
                    <p className="text-[11px] text-slate-500 truncate">{c.subtitle}</p>
                    {realCount !== undefined && realCount > 0 && (
                      <p className="mt-1 text-[11px] font-semibold text-propnexa-700">
                        {realCount} {realCount === 1 ? 'listing' : 'listings'}
                      </p>
                    )}
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* AI-POWERED PROPERTY DISCOVERY */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-slate-900 to-propnexa-950 p-8 sm:p-12 text-white shadow-2xl">
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-7 space-y-5">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-propnexa-500/20 border border-propnexa-400/30 px-3 py-1 text-xs font-semibold text-propnexa-200">
                <Sparkles className="h-3.5 w-3.5 text-amber-400" />
                PropNexa AI Assistant & Voice Agent
              </span>
              <h2 className="text-2xl sm:text-4xl font-extrabold leading-tight">
                Find Your Right Property Simply by Asking in Natural Language
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                Instead of clicking dozens of dropdowns, describe what you want — or speak directly with our AI Voice Agent. PropNexa searches live published listings, compares floor plans, checks RERA facts from uploaded documents, and recommends matches tailored to your budget.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  to="/ai-discovery"
                  className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-5 py-3 text-xs font-bold text-white shadow-sm hover:bg-propnexa-500 transition"
                >
                  <Bot className="h-4 w-4" />
                  Launch AI Assistant
                </Link>
                <Link
                  to="/ai-discovery?mode=voice"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-xs font-bold text-white hover:bg-white/20 transition"
                >
                  <Mic className="h-4 w-4 text-amber-400" />
                  Talk to AI Voice Agent
                </Link>
              </div>
            </div>

            <div className="lg:col-span-5 space-y-3">
              <div className="rounded-2xl border border-white/15 bg-white/10 p-5 backdrop-blur-md space-y-3">
                <p className="text-[11px] font-bold uppercase tracking-wider text-propnexa-200">
                  Try Asking PropNexa AI
                </p>
                {[
                  'I need a 3 BHK apartment in Hyderabad under ₹80 lakhs with parking.',
                  'Show ready-to-move 3 BHK apartments in Bengaluru under ₹2 Cr.',
                  'Compare available villas and plots for investment.',
                ].map((prompt) => (
                  <Link
                    key={prompt}
                    to={`/ai-discovery?q=${encodeURIComponent(prompt)}`}
                    className="flex items-center justify-between gap-3 rounded-xl border border-white/15 bg-slate-900/70 px-3.5 py-2.5 text-xs text-slate-100 hover:border-propnexa-400 hover:bg-slate-900 transition"
                  >
                    <span>"{prompt}"</span>
                    <ArrowRight className="h-3.5 w-3.5 shrink-0 text-propnexa-400" />
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SELL OR RENT YOUR PROPERTY */}
      <section className="mx-auto max-w-7xl px-4 pb-16 sm:px-6 lg:px-8">
        <div className="rounded-3xl border border-amber-200 bg-gradient-to-r from-amber-50 via-white to-propnexa-50 p-8 sm:p-10 shadow-card">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-2xl space-y-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-[11px] font-bold text-amber-800">
                <Home className="h-3.5 w-3.5" />
                For Property Owners & Builders
              </span>
              <h2 className="text-2xl font-extrabold text-slate-900">
                Have a Property to Sell or Rent? List with PropNexa
              </h2>
              <p className="text-xs sm:text-sm text-slate-600">
                Submit your apartment, villa, plot, or commercial space with photos and specifications. Every owner submission undergoes agency verification before going live to ensure marketplace trust.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <Link
                to="/post-property?purpose=buy"
                className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-5 py-3 text-xs font-bold text-white hover:bg-slate-800 transition"
              >
                <PlusCircle className="h-4 w-4 text-amber-400" />
                Post Property for Sale
              </Link>
              <Link
                to="/post-property?purpose=rent"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-xs font-bold text-slate-800 hover:bg-slate-50 transition"
              >
                List for Rent
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* HOW PROPNEXA WORKS */}
      <section id="how-propnexa-works" className="bg-white border-y border-slate-200/80 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <span className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
              Simple Process
            </span>
            <h2 className="mt-1 text-2xl font-extrabold text-slate-900">
              How PropNexa Works
            </h2>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {HOW_IT_WORKS_STEPS.map((s) => (
              <div
                key={s.step}
                className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5"
              >
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-propnexa-600 text-xs font-extrabold text-white">
                  {s.step}
                </span>
                <h3 className="mt-3 text-sm font-bold text-slate-900">{s.title}</h3>
                <p className="mt-1 text-xs text-slate-600 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* TRUST & SERVICE + CONTACT AGENCY */}
      <section id="contact-agency" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          <div className="lg:col-span-6 space-y-5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
              Why Choose PropNexa
            </span>
            <h2 className="text-2xl font-extrabold text-slate-900">
              Reviewed Listings, Direct Advisory & Transparent Guidance
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {[
                {
                  icon: ShieldCheck,
                  title: 'Reviewed Listings',
                  desc: 'Owner submissions require explicit agency approval before becoming visible on the marketplace.',
                },
                {
                  icon: Compass,
                  title: 'Structured Discovery',
                  desc: 'Filter accurately by real database pricing, carpet/built-up area, BHK, and possession timeline.',
                },
                {
                  icon: TrendingUp,
                  title: 'AI-Assisted Shortlisting',
                  desc: 'Get grounded recommendations directly from active inventory and uploaded property documents.',
                },
                {
                  icon: Headphones,
                  title: 'Dedicated Agency Support',
                  desc: 'Book confirmed site visits and follow up cleanly with our real estate advisors.',
                },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.title}
                    className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
                  >
                    <Icon className="h-5 w-5 text-propnexa-600" />
                    <h3 className="mt-2.5 text-sm font-bold text-slate-900">{item.title}</h3>
                    <p className="mt-1 text-xs text-slate-600">{item.desc}</p>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-card">
              <h3 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                <Building2 className="h-5 w-5 text-propnexa-600" />
                Contact Our Real Estate Agency
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                Have a question or want help shortlisting properties? Send a direct note to our team.
              </p>

              {contactFeedback && (
                <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>{contactFeedback}</span>
                </div>
              )}

              <form onSubmit={handleContactSubmit} className="mt-4 space-y-3">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <input
                    type="text"
                    required
                    value={contactName}
                    onChange={(e) => setContactName(e.target.value)}
                    placeholder="Your Full Name *"
                    className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                  <input
                    type="text"
                    required
                    value={contactPhone}
                    onChange={(e) => setContactPhone(e.target.value)}
                    placeholder="Phone / WhatsApp Number *"
                    className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                </div>
                <input
                  type="email"
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  placeholder="Email Address (Optional)"
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
                <textarea
                  rows={3}
                  value={contactMessage}
                  onChange={(e) => setContactMessage(e.target.value)}
                  placeholder="Tell us your preferred city, budget, or property requirements..."
                  className="w-full rounded-xl border border-slate-200 p-3.5 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
                <button
                  type="submit"
                  disabled={sendingContact}
                  className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {sendingContact ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                  Send Enquiry
                </button>
              </form>
            </div>
          </div>
        </div>
      </section>
    </PublicLayout>
  );
};
