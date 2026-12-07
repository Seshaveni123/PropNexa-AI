"""Expand PropNexa database with 150 diverse SAMPLE/DEMO properties and real stock photography.

Also upgrades existing agency properties (including legacy SVG demo placeholders)
to use verified local property photographs matching each record's property_type.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import SessionLocal
from app.models.property import Property, PropertyImage
from app.services.auth_service import get_primary_agency
from app.services.property_service import infer_property_category

STOCK_DIR = BACKEND_DIR / "app" / "static" / "property_photos"

PHOTO_POOLS: Dict[str, List[Tuple[str, str]]] = {
    "apartment": [
        ("/api/public/stock-photos/apartment/apartment_01.jpg", "Apartment exterior facade"),
        ("/api/public/stock-photos/apartment/apartment_02.jpg", "Modern apartment living area"),
        ("/api/public/stock-photos/apartment/apartment_03.jpg", "Furnished apartment lounge"),
        ("/api/public/stock-photos/apartment/apartment_04.jpg", "Open-plan residence interior"),
        ("/api/public/stock-photos/apartment/apartment_05.jpg", "Contemporary flat living room"),
        ("/api/public/stock-photos/apartment/apartment_06.jpg", "High-rise residential block"),
        ("/api/public/stock-photos/apartment/apartment_07.jpg", "Modular kitchen & dining"),
        ("/api/public/stock-photos/apartment/apartment_08.jpg", "Multi-storey apartment tower"),
    ],
    "villa": [
        ("/api/public/stock-photos/villa/villa_01.jpg", "Luxury villa pool courtyard"),
        ("/api/public/stock-photos/villa/villa_02.jpg", "Modern villa exterior architecture"),
        ("/api/public/stock-photos/villa/villa_03.jpg", "Landscaped villa residence"),
        ("/api/public/stock-photos/villa/villa_04.jpg", "Contemporary duplex villa"),
        ("/api/public/stock-photos/villa/villa_05.jpg", "Garden-facing gated villa"),
        ("/api/public/stock-photos/villa/villa_06.jpg", "Independent pool villa"),
    ],
    "house": [
        ("/api/public/stock-photos/house/house_01.jpg", "Independent house elevation"),
        ("/api/public/stock-photos/house/house_02.jpg", "Suburban family home exterior"),
        ("/api/public/stock-photos/house/house_03.jpg", "Freehold residential house"),
        ("/api/public/stock-photos/house/house_04.jpg", "Two-storey independent house"),
        ("/api/public/stock-photos/house/house_05.jpg", "Modern standalone residence"),
    ],
    "penthouse": [
        ("/api/public/stock-photos/penthouse/penthouse_01.jpg", "Sky penthouse terrace view"),
        ("/api/public/stock-photos/penthouse/penthouse_02.jpg", "Luxury double-height living room"),
        ("/api/public/stock-photos/penthouse/penthouse_03.jpg", "Designer penthouse lounge"),
        ("/api/public/stock-photos/penthouse/penthouse_04.jpg", "Signature penthouse interior"),
    ],
    "plot": [
        ("/api/public/stock-photos/plot/plot_01.jpg", "Open level residential plot"),
        ("/api/public/stock-photos/plot/plot_03.jpg", "Panoramic plotted land parcel"),
        ("/api/public/stock-photos/plot/plot_04.jpg", "Road-facing cleared development plot"),
    ],
    "farmland": [
        ("/api/public/stock-photos/farmland/farmland_01.jpg", "Irrigated agricultural crop land"),
        ("/api/public/stock-photos/farmland/farmland_02.jpg", "Cultivated green farm acreage"),
        ("/api/public/stock-photos/farmland/farmland_03.jpg", "Managed row-crop farmland"),
        ("/api/public/stock-photos/farmland/farmland_04.jpg", "Fertile rural agricultural tract"),
    ],
    "commercial": [
        ("/api/public/stock-photos/commercial/commercial_01.jpg", "Glass commercial tower facade"),
        ("/api/public/stock-photos/commercial/commercial_02.jpg", "Commercial boardroom interior"),
        ("/api/public/stock-photos/commercial/commercial_03.jpg", "Grade-A commercial business park"),
        ("/api/public/stock-photos/commercial/commercial_04.jpg", "Corporate commercial building"),
    ],
    "office": [
        ("/api/public/stock-photos/office/office_01.jpg", "Modern office corridor & pantry"),
        ("/api/public/stock-photos/office/office_02.jpg", "Turnkey collaborative office floor"),
        ("/api/public/stock-photos/office/office_03.jpg", "Furnished workspace bays"),
        ("/api/public/stock-photos/office/office_04.jpg", "Tech hub open office suite"),
    ],
    "shop": [
        ("/api/public/stock-photos/shop/shop_01.jpg", "Commercial retail market interior"),
        ("/api/public/stock-photos/shop/shop_02.jpg", "Boutique retail showroom"),
        ("/api/public/stock-photos/shop/shop_03.jpg", "Organized retail display space"),
        ("/api/public/stock-photos/shop/shop_04.jpg", "High-street retail storefront"),
    ],
    "new_project": [
        ("/api/public/stock-photos/new_project/new_project_01.jpg", "Contemporary residential enclave"),
        ("/api/public/stock-photos/new_project/new_project_02.jpg", "High-rise residential towers"),
        ("/api/public/stock-photos/new_project/new_project_03.jpg", "New launch gated apartments"),
        ("/api/public/stock-photos/new_project/new_project_04.jpg", "Modern urban housing development"),
    ],
    "amenities": [
        ("/api/public/stock-photos/amenities/amenities_01.jpg", "Living room showcase"),
        ("/api/public/stock-photos/amenities/amenities_02.jpg", "Modern modular kitchen"),
        ("/api/public/stock-photos/amenities/amenities_03.jpg", "Master bedroom suite"),
        ("/api/public/stock-photos/amenities/amenities_04.jpg", "Clubhouse swimming pool"),
        ("/api/public/stock-photos/amenities/amenities_05.jpg", "Contemporary bathroom fittings"),
    ],
}


def build_gallery_for_property(
    property_type: str, possession_status: str, seed_idx: int
) -> List[Tuple[str, str]]:
    """Select 3 distinct local stock photographs matching category & lifecycle."""
    if property_type == "Apartment":
        primary_pool = (
            PHOTO_POOLS["new_project"]
            if possession_status in ("New Launch", "Under Construction")
            else PHOTO_POOLS["apartment"]
        )
        primary = primary_pool[seed_idx % len(primary_pool)]
        sec1 = PHOTO_POOLS["apartment"][(seed_idx + 1) % len(PHOTO_POOLS["apartment"])]
        sec2 = PHOTO_POOLS["amenities"][seed_idx % len(PHOTO_POOLS["amenities"])]
    elif property_type == "Villa":
        primary = PHOTO_POOLS["villa"][seed_idx % len(PHOTO_POOLS["villa"])]
        sec1 = PHOTO_POOLS["amenities"][(seed_idx + 1) % len(PHOTO_POOLS["amenities"])]
        sec2 = PHOTO_POOLS["amenities"][(seed_idx + 3) % len(PHOTO_POOLS["amenities"])]
    elif property_type == "Independent House":
        primary = PHOTO_POOLS["house"][seed_idx % len(PHOTO_POOLS["house"])]
        sec1 = PHOTO_POOLS["amenities"][(seed_idx + 0) % len(PHOTO_POOLS["amenities"])]
        sec2 = PHOTO_POOLS["amenities"][(seed_idx + 2) % len(PHOTO_POOLS["amenities"])]
    elif property_type == "Penthouse":
        primary = PHOTO_POOLS["penthouse"][seed_idx % len(PHOTO_POOLS["penthouse"])]
        sec1 = PHOTO_POOLS["penthouse"][(seed_idx + 1) % len(PHOTO_POOLS["penthouse"])]
        sec2 = PHOTO_POOLS["amenities"][(seed_idx + 3) % len(PHOTO_POOLS["amenities"])]
    elif property_type in ("Plot", "Residential Plot"):
        pool = PHOTO_POOLS["plot"]
        primary = pool[seed_idx % len(pool)]
        sec1 = pool[(seed_idx + 1) % len(pool)]
        sec2 = pool[(seed_idx + 2) % len(pool)]
    elif property_type == "Agricultural Land":
        pool = PHOTO_POOLS["farmland"]
        primary = pool[seed_idx % len(pool)]
        sec1 = pool[(seed_idx + 1) % len(pool)]
        sec2 = pool[(seed_idx + 2) % len(pool)]
    elif property_type == "Commercial Property":
        primary = PHOTO_POOLS["commercial"][seed_idx % len(PHOTO_POOLS["commercial"])]
        sec1 = PHOTO_POOLS["office"][seed_idx % len(PHOTO_POOLS["office"])]
        sec2 = PHOTO_POOLS["commercial"][(seed_idx + 1) % len(PHOTO_POOLS["commercial"])]
    elif property_type == "Office Space":
        primary = PHOTO_POOLS["office"][seed_idx % len(PHOTO_POOLS["office"])]
        sec1 = PHOTO_POOLS["office"][(seed_idx + 1) % len(PHOTO_POOLS["office"])]
        sec2 = PHOTO_POOLS["commercial"][seed_idx % len(PHOTO_POOLS["commercial"])]
    elif property_type == "Shop":
        primary = PHOTO_POOLS["shop"][seed_idx % len(PHOTO_POOLS["shop"])]
        sec1 = PHOTO_POOLS["shop"][(seed_idx + 1) % len(PHOTO_POOLS["shop"])]
        sec2 = PHOTO_POOLS["commercial"][seed_idx % len(PHOTO_POOLS["commercial"])]
    else:
        primary = PHOTO_POOLS["apartment"][0]
        sec1 = PHOTO_POOLS["amenities"][0]
        sec2 = PHOTO_POOLS["amenities"][1]

    # Ensure unique URLs inside gallery
    seen = set()
    unique_gallery: List[Tuple[str, str]] = []
    for url, caption in (primary, sec1, sec2):
        if url not in seen:
            seen.add(url)
            unique_gallery.append((url, caption))
    return unique_gallery


CITIES_DATA: Dict[str, dict] = {
    "Hyderabad": {
        "count": 22,
        "rera_prefix": "P0240000",
        "price_factor": 1.0,
        "urban_localities": [
            ("Kokapet", 17.3944, 78.3347),
            ("Gachibowli", 17.4401, 78.3489),
            ("Kondapur", 17.4622, 78.3568),
            ("Jubilee Hills", 17.4326, 78.4071),
            ("Banjara Hills", 17.4156, 78.4347),
            ("Miyapur", 17.4968, 78.3614),
            ("Tellapur", 17.4563, 78.2882),
            ("Hitec City", 17.4435, 78.3772),
        ],
        "outskirt_localities": [
            ("Shamshabad", 17.2403, 78.4294),
            ("Shadnagar", 17.0715, 78.2096),
            ("Maheshwaram", 17.1338, 78.4352),
        ],
    },
    "Bengaluru": {
        "count": 22,
        "rera_prefix": "PRM/KA/RERA/1251/",
        "price_factor": 1.12,
        "urban_localities": [
            ("Whitefield", 12.9698, 77.7500),
            ("Sarjapur Road", 12.9116, 77.6742),
            ("Indiranagar", 12.9784, 77.6408),
            ("Hebbal", 13.0354, 77.5988),
            ("Electronic City", 12.8399, 77.6770),
            ("Koramangala", 12.9352, 77.6245),
            ("Yelahanka", 13.1007, 77.5963),
            ("HSR Layout", 12.9121, 77.6446),
        ],
        "outskirt_localities": [
            ("Devanahalli", 13.2473, 77.7130),
            ("Kanakapura Road", 12.7965, 77.5030),
            ("Nandi Hills Road", 13.3680, 77.6835),
        ],
    },
    "Chennai": {
        "count": 18,
        "rera_prefix": "TN/29/Building/",
        "price_factor": 0.95,
        "urban_localities": [
            ("Perungudi OMR", 12.9654, 80.2461),
            ("Adyar", 13.0012, 80.2565),
            ("Anna Nagar", 13.0850, 80.2101),
            ("Velachery", 12.9815, 80.2180),
            ("Sholinganallur", 12.9010, 80.2279),
            ("Porur", 13.0382, 80.1565),
            ("Guindy", 13.0067, 80.2206),
        ],
        "outskirt_localities": [
            ("Sriperumbudur", 12.9675, 79.9419),
            ("ECR Mahabalipuram", 12.7850, 80.2370),
            ("Oragadam", 12.8330, 79.9445),
        ],
    },
    "Mumbai": {
        "count": 18,
        "rera_prefix": "P5180000",
        "price_factor": 1.65,
        "urban_localities": [
            ("Powai", 19.1176, 72.9060),
            ("Bandra West", 19.0596, 72.8295),
            ("Worli", 19.0176, 72.8162),
            ("Lower Parel", 18.9977, 72.8376),
            ("Andheri West", 19.1363, 72.8277),
            ("Thane West", 19.2183, 72.9781),
            ("Goregaon East", 19.1663, 72.8526),
        ],
        "outskirt_localities": [
            ("Kharghar Navi Mumbai", 19.0473, 73.0699),
            ("Panvel", 18.9894, 73.1175),
            ("Karjat", 18.9107, 73.3282),
        ],
    },
    "Pune": {
        "count": 18,
        "rera_prefix": "P5210000",
        "price_factor": 0.92,
        "urban_localities": [
            ("Baner", 18.5590, 73.7868),
            ("Kharadi", 18.5515, 73.9348),
            ("Hinjewadi", 18.5913, 73.7389),
            ("Koregaon Park", 18.5362, 73.8940),
            ("Viman Nagar", 18.5679, 73.9143),
            ("Wakad", 18.5987, 73.7604),
            ("Magarpatta", 18.5158, 73.9272),
        ],
        "outskirt_localities": [
            ("Mulshi", 18.5011, 73.5135),
            ("Wagholi", 18.5808, 73.9787),
            ("Talegaon", 18.7376, 73.6754),
        ],
    },
    "Delhi NCR": {
        "count": 18,
        "rera_prefix": "RC/REP/HARERA/GGM/",
        "price_factor": 1.25,
        "urban_localities": [
            ("Golf Course Extension Gurugram", 28.4146, 77.0812),
            ("DLF Phase 5 Gurugram", 28.4418, 77.1016),
            ("Noida Sector 150", 28.4319, 77.4847),
            ("Dwarka Expressway", 28.4981, 77.0156),
            ("Vasant Kunj", 28.5293, 77.1526),
            ("Cyber City Gurugram", 28.4950, 77.0895),
            ("Greater Noida West", 28.5991, 77.4375),
        ],
        "outskirt_localities": [
            ("Sohna Road", 28.2580, 77.0680),
            ("Yamuna Expressway", 28.3600, 77.5420),
            ("Manesar", 28.3515, 76.9424),
        ],
    },
    "Visakhapatnam": {
        "count": 17,
        "rera_prefix": "AP/RERA/VSP/",
        "price_factor": 0.68,
        "urban_localities": [
            ("Madhurawada", 17.8136, 83.3563),
            ("Beach Road RK Beach", 17.7143, 83.3237),
            ("MVP Colony", 17.7413, 83.3324),
            ("Seethammadhara", 17.7460, 83.3118),
            ("Rushikonda", 17.7819, 83.3853),
            ("Gajuwaka", 17.6904, 83.2089),
            ("Siripuram", 17.7219, 83.3175),
        ],
        "outskirt_localities": [
            ("Bheemunipatnam", 17.8902, 83.4522),
            ("Anakapalli", 17.6913, 83.0039),
            ("Kapuluppada", 17.8325, 83.3740),
        ],
    },
    "Vijayawada": {
        "count": 17,
        "rera_prefix": "AP/RERA/VJA/",
        "price_factor": 0.65,
        "urban_localities": [
            ("Benz Circle", 16.4988, 80.6545),
            ("Poranki", 16.4730, 80.7064),
            ("Tadepalli", 16.4694, 80.6085),
            ("Patamata", 16.4926, 80.6642),
            ("Gollapudi", 16.5356, 80.5836),
            ("Auto Nagar", 16.5015, 80.6762),
            ("Moghalrajpuram", 16.5062, 80.6480),
        ],
        "outskirt_localities": [
            ("Gannavaram", 16.5416, 80.8051),
            ("Mangalagiri", 16.4307, 80.5679),
            ("Kankipadu", 16.4414, 80.7689),
        ],
    },
}

DEVELOPERS = [
    "Horizon Urban Living (Sample Demo)",
    "Crestline Estates (Sample Demo)",
    "Verdant Habitats (Sample Demo)",
    "Sovereign Spaces (Sample Demo)",
    "Emerald Landmark Group (Sample Demo)",
    "Aurelia Builders (Sample Demo)",
    "Pinnacle Infra (Sample Demo)",
    "Meridian Homes (Sample Demo)",
]

PROJECT_PREFIXES = [
    "Emerald Heights",
    "Skyline Terraces",
    "Meadowbrook Greens",
    "Azure Courtyard",
    "Crestwood Manor",
    "Summit Business Park",
    "Orchard Valley",
    "Oakridge Pavilion",
    "Harborview Towers",
    "Serene Meadows",
    "Sovereign Square",
    "Lotus Enclave",
]

# Exact 150-slot template mix per city proportionally distributed
TYPE_BLUEPRINTS = [
    # (property_type, listing_purpose, bhk, baths, area_sqft, base_price_inr, possession, furnished, parking, amenities)
    ("Apartment", "buy", "2 BHK", 2, 1180, 6800000, "Ready to Move", "Semi-Furnished", "1 Covered", ["Clubhouse", "Swimming Pool", "24/7 Security", "Covered Parking", "Power Backup"]),
    ("Apartment", "buy", "3 BHK", 3, 1740, 12400000, "Ready to Move", "Semi-Furnished", "2 Covered", ["Clubhouse", "Gymnasium", "Children Play Area", "Indoor Games", "EV Charging"]),
    ("Apartment", "buy", "3 BHK", 3, 1890, 13800000, "New Launch", "Unfurnished", "2 Covered", ["Sky Deck", "Infinity Pool", "Co-working Lounge", "Jogging Track", "Smart Access"]),
    ("Apartment", "buy", "4 BHK", 4, 2650, 21500000, "Under Construction", "Unfurnished", "2 Covered", ["Private Lift Lobby", "Concierge", "Spa", "Banquet Hall", "Tennis Court"]),
    ("Apartment", "buy", "1 BHK", 1, 690, 4400000, "New Launch", "Unfurnished", "1 Covered", ["Clubhouse", "Rooftop Garden", "24/7 Security", "Solar Heating"]),
    ("Villa", "buy", "4 BHK", 4, 3350, 31000000, "Ready to Move", "Semi-Furnished", "2 Covered", ["Private Lawn", "Clubhouse", "Plunge Pool", "Solar Power", "CCTV Surveillance"]),
    ("Villa", "buy", "5 BHK", 5, 4450, 46500000, "Under Construction", "Unfurnished", "3 Covered", ["Home Theatre", "Private Courtyard", "Landscape Park", "Smart Home"]),
    ("Independent House", "buy", "3 BHK", 3, 2100, 14200000, "Ready to Move", "Semi-Furnished", "2 Open/Covered", ["Terrace Garden", "Borewell & Municipal Water", "Vastu Compliant", "Compound Wall"]),
    ("Independent House", "buy", "4 BHK", 4, 2850, 19800000, "Ready to Move", "Furnished", "2 Covered", ["Modular Kitchen", "Inverter Backup", "Balcony Sitout", "Private Porch"]),
    ("Penthouse", "buy", "4 BHK", 4, 3850, 39500000, "Ready to Move", "Fully Furnished", "3 Covered", ["Private Sky Terrace", "Jacuzzi", "Concierge", "Valet Parking", "Club Lounge"]),
    ("Plot", "buy", None, None, 1800, 7400000, "Ready to Move", None, None, ["Gated Layout", "Blacktop 40ft Road", "Underground Power", "Avenue Plantation"]),
    ("Residential Plot", "buy", None, None, 2400, 9800000, "New Launch", None, None, ["DTCP/RERA Layout", "Park Facing", "Overhead Tank", "24/7 Security Gate"]),
    ("Agricultural Land", "buy", None, None, 43560, 8200000, "Ready to Move", None, None, ["Drip Irrigation", "Fenced Boundary", "Borewell", "Tar Road Approach"]),
    ("Commercial Property", "buy", None, 2, 4200, 34500000, "Ready to Move", "Bare Shell", "6 Reserved", ["Grade-A Glass Facade", "100% DG Backup", "High-Speed Elevators", "Fire NOC"]),
    ("Office Space", "buy", None, 2, 2600, 21800000, "New Launch", "Warm Shell", "4 Covered", ["Conference Suites", "Cafeteria Deck", "24/7 Access Control", "Fiber Connectivity"]),
    ("Shop", "buy", None, 1, 820, 11200000, "Ready to Move", "Semi-Fitted", "Common Visitor Parking", ["Main Road Frontage", "Double-Height Glazing", "Power Backup", "High Footfall"]),
    ("Apartment", "rent", "2 BHK", 2, 1180, 36000, "Ready to Move", "Fully Furnished", "1 Covered", ["Modular Kitchen", "AC & Wardrobe", "Gymnasium", "24/7 Security"]),
    ("Apartment", "rent", "3 BHK", 3, 1680, 58000, "Ready to Move", "Semi-Furnished", "2 Covered", ["Clubhouse", "Swimming Pool", "Balcony View", "Power Backup"]),
    ("Independent House", "rent", "3 BHK", 3, 1950, 48000, "Ready to Move", "Semi-Furnished", "1 Covered", ["Private Terrace", "Quiet Residential Street", "Pet Friendly", "Water Storage"]),
    ("Office Space", "rent", None, 2, 2400, 145000, "Ready to Move", "Fully Furnished", "4 Reserved", ["40 Workstations", "2 Cabins", "Pantry", "UPS & DG Backup"]),
    ("Shop", "rent", None, 1, 750, 68000, "Ready to Move", "Ready to Fit", "Visitor Parking", ["Corner Frontage", "Rolling Shutter", "AC Ducting", "Signage Visibility"]),
]


def upgrade_existing_properties(db, agency_id: int) -> int:
    """Replace legacy SVG/missing images on existing agency properties with real local photos."""
    props = (
        db.query(Property)
        .filter(Property.agency_id == agency_id)
        .order_by(Property.id.asc())
        .all()
    )
    upgraded = 0
    for idx, prop in enumerate(props):
        current_imgs = list(prop.images or [])
        has_svg_or_empty = (len(current_imgs) == 0) or any(
            (img.image_url or "").startswith("data:image/svg+xml")
            for img in current_imgs
        )
        if not has_svg_or_empty and len(current_imgs) >= 2:
            continue

        # Remove old SVG/placeholder image rows cleanly before attaching real photos
        for old_img in current_imgs:
            if (old_img.image_url or "").startswith("data:image/svg+xml"):
                db.delete(old_img)
        db.flush()

        gallery = build_gallery_for_property(
            prop.property_type,
            prop.possession_status,
            idx,
        )
        existing_urls = {
            img.image_url
            for img in db.query(PropertyImage)
            .filter(PropertyImage.property_id == prop.id)
            .all()
        }
        start_order = len(existing_urls)
        has_primary = any(
            img.is_primary
            for img in db.query(PropertyImage)
            .filter(PropertyImage.property_id == prop.id)
            .all()
        )
        added_here = False
        for offset, (url, caption) in enumerate(gallery):
            if url in existing_urls:
                continue
            db.add(
                PropertyImage(
                    property_id=prop.id,
                    agency_id=agency_id,
                    image_url=url,
                    caption=f"Representative {caption.lower()} ({prop.project_name})",
                    is_primary=(not has_primary and offset == 0),
                    is_demo=bool(prop.is_demo),
                    mime_type="image/jpeg",
                    sort_order=start_order + offset,
                )
            )
            added_here = True
        if added_here:
            upgraded += 1
    db.commit()
    return upgraded


def seed_150_properties(db, agency_id: int, target_new_count: int = 150) -> int:
    existing_titles = {
        r[0].strip().lower()
        for r in db.query(Property.property_title)
        .filter(Property.agency_id == agency_id)
        .all()
    }

    added = 0
    global_idx = 0

    for city_name, city_cfg in CITIES_DATA.items():
        city_quota = city_cfg["count"]
        price_factor = city_cfg["price_factor"]
        urban_locs = city_cfg["urban_localities"]
        outskirt_locs = city_cfg["outskirt_localities"]

        for slot in range(city_quota):
            if added >= target_new_count:
                break

            bp = TYPE_BLUEPRINTS[(global_idx + slot) % len(TYPE_BLUEPRINTS)]
            (
                prop_type,
                purpose,
                bhk,
                baths,
                base_area,
                base_price,
                possession,
                furnishing,
                parking,
                amenities,
            ) = bp

            # Choose appropriate locality (plots & farmland prefer outskirts, others urban hubs)
            if prop_type in ("Agricultural Land", "Plot", "Residential Plot"):
                loc_name, base_lat, base_lng = outskirt_locs[
                    (global_idx + slot) % len(outskirt_locs)
                ]
            else:
                loc_name, base_lat, base_lng = urban_locs[
                    (global_idx + slot) % len(urban_locs)
                ]

            # Add deterministic slight numeric variation so every area, price, & floor is realistic and distinct
            area_delta = ((global_idx * 37 + slot * 53) % 240) - 80
            if prop_type == "Agricultural Land":
                area_sqft = float(max(21780, base_area + ((global_idx % 5) * 10890)))
            else:
                area_sqft = float(max(450, base_area + area_delta))

            carpet_sqft = (
                area_sqft
                if prop_type in ("Plot", "Residential Plot", "Agricultural Land")
                else round(area_sqft * (0.72 + ((global_idx % 7) * 0.015)), 1)
            )

            price_jitter = 0.88 + ((global_idx * 13 + slot * 7) % 31) * 0.01
            raw_price = base_price * price_factor * price_jitter
            if purpose == "rent":
                final_price = float(round(raw_price / 1000.0) * 1000)
            else:
                final_price = float(round(raw_price / 100000.0) * 100000)

            proj_base = PROJECT_PREFIXES[(global_idx + len(city_name)) % len(PROJECT_PREFIXES)]
            sector_num = ((global_idx * 3 + slot) % 18) + 1
            if prop_type in ("Plot", "Residential Plot", "Agricultural Land"):
                project_name = f"{proj_base} Enclave {sector_num}"
            elif prop_type in ("Commercial Property", "Office Space", "Shop"):
                project_name = f"{proj_base} Square {sector_num}"
            else:
                project_name = f"{proj_base} Residency {sector_num}"

            purpose_text = "for Rent" if purpose == "rent" else ""
            unit_label = f"{bhk} " if bhk else ""
            if prop_type == "Agricultural Land":
                acres = round(area_sqft / 43560.0, 2)
                title = f"{acres} Acre Fertile Agricultural Land in {loc_name}, {city_name} #{global_idx + 101} (Sample Demo)"
            elif prop_type in ("Plot", "Residential Plot"):
                title = f"{int(area_sqft)} Sq.Ft Clear-Title {prop_type} in {loc_name}, {city_name} #{global_idx + 101} (Sample Demo)"
            elif purpose == "rent":
                title = f"{unit_label}{prop_type} for Rent in {loc_name}, {city_name} #{global_idx + 101} (Sample Demo)".strip()
            else:
                title = f"{unit_label}{prop_type} at {project_name}, {loc_name} (Sample Demo)".strip()

            # Guarantee zero duplicates
            while title.lower() in existing_titles:
                global_idx += 1
                title = f"{title} ({global_idx})"
            existing_titles.add(title.lower())

            dev_name = DEVELOPERS[global_idx % len(DEVELOPERS)]
            total_floors = (
                None
                if prop_type in ("Plot", "Residential Plot", "Agricultural Land")
                else (1 if prop_type == "Shop" else (2 if prop_type in ("Villa", "Independent House") else 12 + (global_idx % 20)))
            )
            floor_num = (
                None
                if total_floors is None
                else (0 if prop_type in ("Shop", "Villa", "Independent House") else 2 + (global_idx % (total_floors - 1)))
            )

            prop_status = (
                "Under Construction"
                if possession in ("Under Construction", "New Launch")
                else "Available"
            )
            poss_date = (
                "Immediate"
                if possession == "Ready to Move"
                else f"{['Mar', 'Jun', 'Sep', 'Dec'][global_idx % 4]} {2027 + (global_idx % 2)}"
            )
            rera_num = (
                None
                if purpose == "rent" or prop_type == "Agricultural Land"
                else f"{city_cfg['rera_prefix']}DEMO{101 + global_idx}"
            )
            is_featured = (global_idx % 6 == 0)

            lat = round(base_lat + (((global_idx % 9) - 4) * 0.004), 5)
            lng = round(base_lng + ((((global_idx * 3) % 9) - 4) * 0.004), 5)

            desc = (
                f"Sample/Demo {purpose.upper()} listing: {unit_label}{prop_type} spanning "
                f"{int(area_sqft):,} sq.ft in {loc_name}, {city_name}. Features "
                f"{', '.join(amenities[:3]).lower()} with representative photography."
            )

            prop = Property(
                agency_id=agency_id,
                property_title=title,
                project_name=project_name,
                developer_name=dev_name,
                property_type=prop_type,
                listing_purpose=purpose,
                property_category=infer_property_category(prop_type),
                bhk=bhk,
                bathrooms=baths,
                built_up_area=area_sqft,
                carpet_area=carpet_sqft,
                price=final_price,
                price_per_sqft=round(final_price / area_sqft, 2),
                city=city_name,
                locality=loc_name,
                full_address=f"Plot/Sector {sector_num}, {loc_name}, {city_name}",
                latitude=lat,
                longitude=lng,
                description=desc,
                amenities=json.dumps(amenities),
                furnishing_status=furnishing,
                parking=parking,
                floor_number=floor_num,
                total_floors=total_floors,
                possession_status=possession,
                possession_date=poss_date,
                rera_number=rera_num,
                property_status=prop_status,
                approval_status="approved",
                is_published=True,
                submission_source="admin",
                featured=is_featured,
                is_demo=True,
            )
            db.add(prop)
            db.flush()

            gallery = build_gallery_for_property(prop_type, possession, global_idx)
            for s_ord, (img_url, caption) in enumerate(gallery):
                db.add(
                    PropertyImage(
                        property_id=prop.id,
                        agency_id=agency_id,
                        image_url=img_url,
                        caption=f"Representative {caption.lower()} (Sample Demo)",
                        is_primary=(s_ord == 0),
                        is_demo=True,
                        mime_type="image/jpeg",
                        sort_order=s_ord,
                    )
                )

            added += 1
            global_idx += 1

    db.commit()
    return added


def main() -> None:
    db = SessionLocal()
    try:
        agency = get_primary_agency(db)
        before_count = (
            db.query(Property).filter(Property.agency_id == agency.id).count()
        )
        upgraded = upgrade_existing_properties(db, agency.id)
        added = seed_150_properties(db, agency.id, target_new_count=150)
        after_count = (
            db.query(Property).filter(Property.agency_id == agency.id).count()
        )

        # Verify every property image file exists locally and zero SVG placeholders remain
        all_props = db.query(Property).filter(Property.agency_id == agency.id).all()
        svg_count = 0
        no_img_count = 0
        missing_file_count = 0
        by_city: Dict[str, int] = {}
        by_type: Dict[str, int] = {}
        by_purpose: Dict[str, int] = {}
        for p in all_props:
            by_city[p.city] = by_city.get(p.city, 0) + 1
            by_type[p.property_type] = by_type.get(p.property_type, 0) + 1
            by_purpose[p.listing_purpose] = by_purpose.get(p.listing_purpose, 0) + 1
            if not p.images:
                no_img_count += 1
            for im in p.images:
                u = im.image_url or ""
                if u.startswith("data:image/svg+xml"):
                    svg_count += 1
                elif u.startswith("/api/public/stock-photos/"):
                    rel = u.replace("/api/public/stock-photos/", "")
                    if not (STOCK_DIR / rel).is_file():
                        missing_file_count += 1

        print(f"Agency: {agency.agency_name} (id={agency.id})")
        print(f"Before count: {before_count}")
        print(f"Upgraded existing properties with stock photos: {upgraded}")
        print(f"Added new SAMPLE/DEMO properties: {added}")
        print(f"Final count (agency_id={agency.id}): {after_count}")
        print(f"Properties missing images: {no_img_count}")
        print(f"Remaining SVG placeholders: {svg_count}")
        print(f"Missing stock photo files on disk: {missing_file_count}")
        print("By City:", json.dumps(by_city, indent=2))
        print("By Type:", json.dumps(by_type, indent=2))
        print("By Purpose:", json.dumps(by_purpose, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
