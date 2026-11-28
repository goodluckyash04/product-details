# ⚡ Wholesale Product Explorer & Scraper

A high-performance, modern dashboard and intelligence tool for extracting, analyzing, and exporting products and media assets from wholesale catalog endpoints.

---

## ✨ Features & Enhancements

- 🌐 **Dynamic Category Scraping**: Directly extracts structured category metadata, names, counts, and images from Next.js server state (`<script id="__NEXT_DATA__">`), completely eliminating fragile DOM parsing.
- 🚀 **GraphQL Ingestion Engine**:
  - Direct integration with Hasura GraphQL endpoints.
  - Configurable batch fetching with strict limits (`max_products`) and zero overfetching.
  - Multi-warehouse targeting (Surat and custom warehouses).
- 🖼️ **Native Media Support**:
  - Automatic resolution of product imagery hosted via image CDN.
  - **Dynamic Multi-Resolution Path Resolution**: Automatically translates backend thumbnail group paths (e.g., `images/uploads/w-200-400-600-900/<hash>.jpg`) to active single-resolution CDN endpoints (e.g. `images/uploads/w-600/<hash>.jpg`), eliminating HTTP 404 image errors.
  - Modern interactive media carousel slider supporting both high-res photos and video playback with smooth swiping, dot indicators, and overlay arrows.
  - High-speed, multi-threaded image downloader with concurrent worker threads and ZIP packaging.
- 📊 **Wholesale Financial Intelligence**:
  - Instant MRP discount percentage and savings calculation.
  - Carton wholesale order value computation (`carton_qty × selling_price`).
  - Inventory holding valuation and stock health classification (In Stock, Low Stock, Out of Stock, Backordered).
- 🎨 **Modern Streamlit UI**:
  - **Product Catalog Tab**: Gallery card grid and interactive table with inline image thumbnails.
  - **Smooth Pagination**: Browse large catalogs (1,000+ items) without browser memory leaks or DOM freezing.
  - **Interactive Search & Multi-Filters**: Filter by text, category, stock availability, discount tiers, and price ranges.
  - **Dedicated Full-Page Product Inspector**: Dedicated full-page view (`?product_id=...`) with interactive media carousel, video player, and complete wholesale & tax specifications, plus a one-click return to catalog.
  - **Analytics Tab**: Visual breakdown of top discount deals, largest inventory holdings, and category distribution.
- 📥 **Multi-Format Export**:
  - Clean Excel (`.xlsx`) with cached generator (no UI lag on keystrokes).
  - CSV (`.csv`) with UTF-8 BOM encoding for seamless Microsoft Excel compatibility.
  - Structured JSON (`.json`).
  - Image archive (`.zip`) with customizable naming (UUID or sanitized product name).

---

## 🛠️ Project Structure

```
cheaper/
├── app.py              # Streamlit web application & modern dashboard
├── scraper.py          # Category scraper, GraphQL client, normalization & logic
├── requirements.txt    # Python dependencies
├── data/
│   └── products.json   # Local persistent product cache
├── images/             # Local directory for media exports
└── README.md           # Documentation
```

---

## 🚀 Getting Started

### 1. Prerequisites & Virtual Environment

Ensure you have Python 3.10+ installed.

```bash
# Activate existing virtual environment
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Launch the Application

```bash
streamlit run app.py
```

Open your browser at `http://localhost:8501`.

---

## ⚙️ Configuration & Defaults

| Parameter | Default Value | Description |
|-----------|---------------|-------------|
| `BASE_URL` | `https://cheaperzone.in/` | Website root for category discovery |
| `API_URL` | `https://gql.cheaperzoneretail.in/v1/graphql` | GraphQL API endpoint |
| `DEFAULT_IMAGE_BASE_URL` | `https://api.cheaperzoneretail.in/` | Media CDN prefix for product images |
| `DEFAULT_WAREHOUSE_ID` | `fd3abea8-d801-4841-bc1e-6c507a61938d` | Primary fulfillment warehouse (Surat) |
| `DEFAULT_CUSTOMER_ID` | `00000000-0000-0000-0000-000000000000` | Anonymous guest customer identifier |

---

## 📝 Change Log

- **Fixed missing `beautifulsoup4` dependency** in `requirements.txt`.
- **Fixed broken image rendering**: Set default image CDN domain, enabling images to display seamlessly in both Gallery and Table views.
- **Fixed `max_products` overfetching bug**: Added strict slicing and dynamic batch limit calculation so requested limits are strictly observed.
- **Fixed hardcoded warehouse ID bug**: Replaced hardcoded default in `normalize_product` with dynamic warehouse ID.
- **Fixed Excel download performance lag**: Wrapped Excel generation with Streamlit caching to prevent expensive re-computations on every keystroke/rerun.
- **Added Multithreaded Image Downloader**: Concurrent downloads using `ThreadPoolExecutor`, speeding up media exports by over 10x.
- **Added Full Pagination & Sorting**: Prevents browser lag on large product collections and adds multi-criteria sorting.
- **Added Dedicated Full-Page Product Inspector & Carousel Slider**: Replaced modal popup with a dedicated product page and full interactive media carousel slider supporting both high-res photos and video playback.

