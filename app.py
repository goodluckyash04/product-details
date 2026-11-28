import concurrent.futures
import io
import json
import os
import re
import zipfile
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

from scraper import (
    BASE_URL,
    DEFAULT_IMAGE_BASE_URL,
    DEFAULT_WAREHOUSE_ID,
    KNOWN_CATEGORY_MAP,
    fetch_all_products,
    fetch_categories,
    fetch_product_attachments,
    fetch_product_detail_page,
    resolve_image_path,
)

# ==============================================================================
# PAGE CONFIGURATION & STYLING
# ==============================================================================

st.set_page_config(
    page_title="Product Catalog Explorer & Scraper",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Ensure local persistence directories exist
os.makedirs("data", exist_ok=True)
os.makedirs("images", exist_ok=True)

# Custom CSS for modern enterprise look and feel
st.markdown(
    """
    <style>
    /* Global Modern Typography & Font Scale Refinements */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Inter", Helvetica, Arial, sans-serif;
    }

    /* Headings hierarchy - clean, modern, proportional */
    h1, [data-testid="stHeader"] h1 {
        font-size: 1.65rem !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em !important;
        margin-bottom: 0.25rem !important;
    }
    h2 {
        font-size: 1.35rem !important;
        font-weight: 650 !important;
        letter-spacing: -0.015em !important;
        margin-bottom: 0.25rem !important;
    }
    h3 {
        font-size: 1.15rem !important;
        font-weight: 600 !important;
        letter-spacing: -0.01em !important;
        margin-bottom: 0.2rem !important;
    }
    h4 {
        font-size: 1.0rem !important;
        font-weight: 600 !important;
    }
    h5 {
        font-size: 0.9rem !important;
        font-weight: 600 !important;
    }

    /* Streamlit Metric Card Typography Scale */
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.04), rgba(255, 255, 255, 0.01));
        border: 1px solid rgba(128, 128, 128, 0.2);
        padding: 12px 16px;
        border-radius: 10px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    div[data-testid="stMetric"]:hover {
        border-color: #3b82f6;
        transform: translateY(-2px);
    }
    div[data-testid="stMetric"] label[data-testid="stMetricLabel"] {
        font-size: 0.78rem !important;
        font-weight: 500 !important;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: rgba(255, 255, 255, 0.65) !important;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        font-size: 1.35rem !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em !important;
        line-height: 1.2 !important;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricDelta"] {
        font-size: 0.78rem !important;
        font-weight: 500 !important;
    }

    /* Tabs Font Scale */
    button[data-baseweb="tab"] {
        font-size: 0.9rem !important;
        font-weight: 500 !important;
        padding: 8px 16px !important;
    }

    /* Product Card Styling & Uniform Grid */
    div[data-testid="stColumn"] > div > div > div[data-testid="stVerticalBlockBorderWrapper"] {
        height: 100% !important;
        min-height: 410px !important;
        display: flex !important;
        flex-direction: column !important;
        transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }
    div[data-testid="stColumn"] > div > div > div[data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: #38bdf8 !important;
        transform: translateY(-2px);
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
    }
    div[data-testid="stColumn"] > div > div > div[data-testid="stVerticalBlockBorderWrapper"] > div {
        height: 100% !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
    }
    .card-img-wrapper {
        width: 100%;
        height: 170px;
        display: flex;
        align-items: center;
        justify-content: center;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(128, 128, 128, 0.15);
        border-radius: 8px;
        overflow: hidden;
        margin-bottom: 6px;
    }
    .card-img-wrapper img {
        width: 100%;
        height: 100%;
        object-fit: contain;
        transition: transform 0.25s ease;
    }
    .card-img-wrapper:hover img {
        transform: scale(1.05);
    }
    .badge {
        display: inline-block;
        padding: 2px 7px;
        font-size: 10px;
        font-weight: 600;
        border-radius: 5px;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }
    .badge-discount {
        background: #ef4444;
        color: #ffffff;
    }
    .badge-in-stock {
        background: #10b981;
        color: #ffffff;
    }
    .badge-low-stock {
        background: #f59e0b;
        color: #ffffff;
    }
    .badge-out-stock {
        background: #6b7280;
        color: #ffffff;
    }
    .badge-category {
        background: rgba(59, 130, 246, 0.15);
        color: #3b82f6;
        border: 1px solid rgba(59, 130, 246, 0.3);
    }
    .price-row {
        display: flex;
        align-items: baseline;
        gap: 6px;
        min-height: 24px;
        margin: 3px 0;
    }
    .selling-price {
        font-size: 1.08rem;
        font-weight: 700;
        color: #10b981;
    }
    .mrp-price {
        font-size: 0.8rem;
        color: #888888;
        text-decoration: line-through;
    }
    .product-title {
        font-size: 0.82rem;
        font-weight: 600;
        line-height: 1.35;
        min-height: 2.7em;
        max-height: 2.7em;
        overflow: hidden;
        text-overflow: ellipsis;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        margin: 3px 0 2px 0;
    }
    .card-badges-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        min-height: 22px;
        margin: 2px 0 4px 0;
    }
    .card-category-tag {
        font-size: 0.72rem;
        opacity: 0.7;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        margin-bottom: 3px;
    }
    .card-carton-info {
        font-size: 0.72rem;
        opacity: 0.75;
        min-height: 18px;
        margin-bottom: 4px;
    }
    .card-action-box {
        margin-top: auto;
        padding-top: 4px;
        display: flex;
        gap: 6px;
    }
    .card-clickable-container {
        cursor: pointer;
        border-radius: 8px;
        transition: transform 0.15s ease, background 0.15s ease;
    }
    .card-clickable-container:hover {
        background: rgba(255, 255, 255, 0.02);
    }
    .card-ext-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.15);
        color: #94a3b8 !important;
        text-decoration: none !important;
        border-radius: 6px;
        padding: 5px 9px;
        font-size: 0.8rem;
        transition: all 0.2s ease;
    }
    .card-ext-btn:hover {
        background: rgba(56, 189, 248, 0.15);
        border-color: #38bdf8;
        color: #38bdf8 !important;
    }

    /* Compact and modern buttons */
    .stButton button {
        font-size: 0.84rem !important;
        font-weight: 500 !important;
        border-radius: 6px !important;
        padding: 4px 12px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# SESSION STATE INITIALIZATION & AUTO-LOAD
# ==============================================================================

if "products" not in st.session_state:
    st.session_state.products = []
    # Auto-load existing products if data/products.json exists
    if os.path.exists("data/products.json"):
        try:
            with open("data/products.json", "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, list) and len(saved) > 0:
                    st.session_state.products = saved
        except Exception:
            pass

if "api_count" not in st.session_state:
    st.session_state.api_count = len(st.session_state.products)

if "image_base_url" not in st.session_state:
    st.session_state.image_base_url = DEFAULT_IMAGE_BASE_URL

if "page" not in st.session_state:
    st.session_state.page = 1

if "view_modal_id" not in st.session_state:
    st.session_state.view_modal_id = None


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================


def money(value):
    """Format numeric value as Indian Rupee string."""
    try:
        val = float(value)
        return f"₹{val:,.2f}"
    except (ValueError, TypeError):
        return "N/A"


def get_image_url(path, base_url=DEFAULT_IMAGE_BASE_URL, preferred_width=600):
    """
    Safely builds complete image URL from path and base URL.
    Automatically normalizes multi-width thumbnail directory patterns:
    e.g. images/uploads/w-200-400-600-900/<hash>.jpg -> images/uploads/w-600/<hash>.jpg
    """
    if not path:
        return ""

    resolved_path = resolve_image_path(path, preferred_width=preferred_width)

    if resolved_path.startswith(("http://", "https://")):
        return resolved_path

    if not base_url:
        return ""

    return urljoin(base_url.rstrip("/") + "/", resolved_path.lstrip("/"))


@st.cache_data(show_spinner=False)
def export_excel(records):
    """Converts records list to an Excel Bytes buffer, cached for performance."""
    df_exp = pd.DataFrame(records)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df_exp.to_excel(writer, index=False, sheet_name="Products")
    return output.getvalue()


@st.cache_data(ttl=600, show_spinner="Loading live product categories...")
def get_clean_categories():
    """Cached category retrieval with clean names and fallback validation."""
    try:
        raw_cats = fetch_categories(include_empty=False)
    except TypeError:
        raw_cats = fetch_categories()

    valid_cats = []
    for c in raw_cats:
        c_name = (c.get("name") or "").strip()
        if c_name.lower() in {"view more", "see all", "view all", "more", ""}:
            c_name = KNOWN_CATEGORY_MAP.get(c["id"], "")
        if c_name:
            c["name"] = c_name
            valid_cats.append(c)
    return valid_cats


def render_product_detail_page(product):
    """Full-page dedicated view for product inspection, media gallery, and specifications."""
    # Top Action & Navigation Bar
    nav_c1, nav_c2 = st.columns([1, 1])
    with nav_c1:
        if st.button("⬅️ Back to Product Catalog", type="primary", use_container_width=False):
            if "product_id" in st.query_params:
                del st.query_params["product_id"]
            st.session_state.selected_product_id = None
            st.rerun()

    live_prod_url = f"{BASE_URL.rstrip('/')}/product/{product.get('id')}"

    with nav_c2:
        st.markdown(
            f"""
            <div style='text-align: right; display: flex; align-items: center; justify-content: flex-end; gap: 12px; padding-top: 4px;'>
                <a href='{live_prod_url}' target='_blank' rel='noopener noreferrer' style='
                    background: rgba(37, 99, 235, 0.15);
                    border: 1px solid rgba(59, 130, 246, 0.4);
                    color: #38bdf8;
                    text-decoration: none;
                    padding: 5px 12px;
                    border-radius: 6px;
                    font-size: 0.82rem;
                    font-weight: 500;
                    display: inline-flex;
                    align-items: center;
                    gap: 6px;
                '>🔗 Open Live Product Page ↗</a>
                <span style='color: #888; font-size: 0.82rem;'>ID: <code>{str(product.get('id'))[:8]}...</code></span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(f"## {product.get('name', 'Unnamed Product')}")

    # Fetch live images & full detail props on-demand
    raw_images = product.get("images") or []
    raw_videos = product.get("videos") or []

    # If detail info or attachments are incomplete, fetch live page props & attachments
    if (len(raw_images) <= 1 or "live_detail_fetched" not in product) and product.get("id"):
        with st.spinner("Fetching full product details & high-res media..."):
            live_images, live_videos = fetch_product_attachments(product["id"])
            if live_images:
                raw_images = live_images
                product["images"] = live_images
            if live_videos:
                raw_videos = live_videos
                product["videos"] = live_videos

            # Fetch extra live detail props (dimensions, weight, description)
            detail_props = fetch_product_detail_page(product["id"])
            if detail_props:
                product["live_detail_fetched"] = True
                if detail_props.get("description"):
                    product["description"] = detail_props.get("description")
                if detail_props.get("shortDescription"):
                    product["short_description"] = detail_props.get("shortDescription")
                if detail_props.get("dimWidth"):
                    product["dim_width"] = detail_props.get("dimWidth")
                if detail_props.get("dimHeight"):
                    product["dim_height"] = detail_props.get("dimHeight")
                if detail_props.get("dimDepth"):
                    product["dim_depth"] = detail_props.get("dimDepth")
                if detail_props.get("weight"):
                    product["weight"] = detail_props.get("weight")
                    product["weight_unit"] = detail_props.get("weightUnit") or "g"

    if not raw_images and product.get("image"):
        raw_images = [product["image"]]

    # Build clean image URLs
    all_img_urls = [get_image_url(p, st.session_state.image_base_url) for p in raw_images if p]
    img_urls = list(dict.fromkeys([u for u in all_img_urls if u]))
    video_urls = [get_image_url(v, st.session_state.image_base_url) for v in raw_videos if v]

    st.divider()

    # 2-Column Product Showcase
    col_media, col_details = st.columns([1.1, 1.2], gap="large")

    with col_media:
        # Build unified slider items: all photos + videos
        slides = []
        for u in img_urls:
            slides.append({"type": "image", "url": u})
        for v in video_urls:
            slides.append({"type": "video", "url": v})

        if slides:
            # Modern Interactive Media Carousel (Smooth sliding, overlay arrows, swipe touch, dot navigation)
            slides_json = json.dumps(slides)
            carousel_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
            <meta charset="utf-8">
            <style>
                * {{ box-sizing: border-box; margin: 0; padding: 0; }}
                body {{
                    background: transparent;
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                    overflow: hidden;
                    user-select: none;
                }}
                .carousel-container {{
                    position: relative;
                    width: 100%;
                    max-width: 580px;
                    margin: 0 auto;
                    background: #0e1117;
                    border-radius: 14px;
                    overflow: hidden;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
                }}
                .slides-wrapper {{
                    display: flex;
                    transition: transform 0.35s cubic-bezier(0.25, 1, 0.5, 1);
                    width: 100%;
                    height: 400px;
                }}
                .slide {{
                    min-width: 100%;
                    height: 400px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    position: relative;
                    background: #151922;
                }}
                .slide img {{
                    max-width: 100%;
                    max-height: 100%;
                    object-fit: contain;
                    display: block;
                }}
                .slide video {{
                    max-width: 100%;
                    max-height: 100%;
                    object-fit: contain;
                    outline: none;
                    background: #000;
                }}
                .arrow-btn {{
                    position: absolute;
                    top: 50%;
                    transform: translateY(-50%);
                    width: 42px;
                    height: 42px;
                    border-radius: 50%;
                    background: rgba(15, 23, 42, 0.75);
                    border: 1px solid rgba(255, 255, 255, 0.25);
                    color: #fff;
                    font-size: 20px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    cursor: pointer;
                    transition: all 0.2s ease;
                    z-index: 10;
                    backdrop-filter: blur(6px);
                }}
                .arrow-btn:hover {{
                    background: rgba(37, 99, 235, 0.9);
                    border-color: rgba(255, 255, 255, 0.6);
                    transform: translateY(-50%) scale(1.08);
                }}
                .arrow-left {{ left: 12px; }}
                .arrow-right {{ right: 12px; }}

                .badge-counter {{
                    position: absolute;
                    top: 12px;
                    left: 12px;
                    background: rgba(0, 0, 0, 0.7);
                    color: #fff;
                    font-size: 12px;
                    font-weight: 600;
                    padding: 4px 10px;
                    border-radius: 20px;
                    backdrop-filter: blur(4px);
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    z-index: 10;
                }}
                .open-link {{
                    position: absolute;
                    top: 12px;
                    right: 12px;
                    background: rgba(0, 0, 0, 0.7);
                    color: #38bdf8;
                    font-size: 11px;
                    font-weight: 500;
                    padding: 4px 10px;
                    border-radius: 20px;
                    text-decoration: none;
                    backdrop-filter: blur(4px);
                    border: 1px solid rgba(56, 189, 248, 0.3);
                    z-index: 10;
                    transition: background 0.2s ease;
                }}
                .open-link:hover {{
                    background: rgba(56, 189, 248, 0.2);
                    color: #fff;
                }}

                .dots-container {{
                    position: absolute;
                    bottom: 12px;
                    left: 0;
                    right: 0;
                    display: flex;
                    justify-content: center;
                    gap: 7px;
                    z-index: 10;
                    padding: 4px;
                }}
                .dot {{
                    width: 9px;
                    height: 9px;
                    border-radius: 50%;
                    background: rgba(255, 255, 255, 0.35);
                    cursor: pointer;
                    transition: all 0.25s ease;
                }}
                .dot.active {{
                    background: #38bdf8;
                    width: 24px;
                    border-radius: 10px;
                }}
            </style>
            </head>
            <body>
            <div class="carousel-container" id="carousel">
                <div class="badge-counter" id="slideBadge">1 / {len(slides)}</div>
                <a class="open-link" id="extLink" href="#" target="_blank" rel="noopener noreferrer">↗ High-Res</a>

                <div class="slides-wrapper" id="slidesWrapper"></div>

                <div class="arrow-btn arrow-left" id="btnPrev">&#10094;</div>
                <div class="arrow-btn arrow-right" id="btnNext">&#10095;</div>

                <div class="dots-container" id="dotsContainer"></div>
            </div>

            <script>
                const slides = {slides_json};
                let currentIndex = 0;
                const wrapper = document.getElementById('slidesWrapper');
                const dotsContainer = document.getElementById('dotsContainer');
                const badge = document.getElementById('slideBadge');
                const extLink = document.getElementById('extLink');

                // Render slides
                slides.forEach((item, idx) => {{
                    const slideEl = document.createElement('div');
                    slideEl.className = 'slide';
                    if (item.type === 'video') {{
                        const video = document.createElement('video');
                        video.src = item.url;
                        video.controls = true;
                        video.playsInline = true;
                        video.preload = 'metadata';
                        slideEl.appendChild(video);
                    }} else {{
                        const img = document.createElement('img');
                        img.src = item.url;
                        img.alt = 'Slide ' + (idx + 1);
                        slideEl.appendChild(img);
                    }}
                    wrapper.appendChild(slideEl);

                    // Render dot
                    const dot = document.createElement('div');
                    dot.className = 'dot' + (idx === 0 ? ' active' : '');
                    dot.addEventListener('click', () => goToSlide(idx));
                    dotsContainer.appendChild(dot);
                }});

                if (slides.length <= 1) {{
                    document.getElementById('btnPrev').style.display = 'none';
                    document.getElementById('btnNext').style.display = 'none';
                    dotsContainer.style.display = 'none';
                }}

                function updateSlideView() {{
                    wrapper.style.transform = `translateX(-${{currentIndex * 100}}%)`;
                    const currentItem = slides[currentIndex];
                    const label = currentItem.type === 'video' ? '🎬 Video' : 'Photo';
                    badge.textContent = `${{currentIndex + 1}} / ${{slides.length}} • ${{label}}`;
                    extLink.href = currentItem.url;
                    extLink.textContent = currentItem.type === 'video' ? '↗ Open Video' : '↗ High-Res';

                    // Pause any playing videos when moving away
                    const videos = wrapper.querySelectorAll('video');
                    videos.forEach((vid, i) => {{
                        if (i !== currentIndex) {{
                            vid.pause();
                        }}
                    }});

                    // Update dots
                    const dots = dotsContainer.querySelectorAll('.dot');
                    dots.forEach((dot, idx) => {{
                        dot.classList.toggle('active', idx === currentIndex);
                    }});
                }}

                function goToSlide(idx) {{
                    currentIndex = idx;
                    updateSlideView();
                }}

                function nextSlide() {{
                    currentIndex = (currentIndex + 1) % slides.length;
                    updateSlideView();
                }}

                function prevSlide() {{
                    currentIndex = (currentIndex - 1 + slides.length) % slides.length;
                    updateSlideView();
                }}

                document.getElementById('btnNext').addEventListener('click', nextSlide);
                document.getElementById('btnPrev').addEventListener('click', prevSlide);

                // Touch swipe gesture support for mobile/tablets
                let startX = 0;
                let endX = 0;
                const container = document.getElementById('carousel');
                container.addEventListener('touchstart', (e) => {{
                    startX = e.touches[0].clientX;
                }}, {{ passive: true }});
                container.addEventListener('touchend', (e) => {{
                    endX = e.changedTouches[0].clientX;
                    if (startX - endX > 40) {{
                        nextSlide();
                    }} else if (endX - startX > 40) {{
                        prevSlide();
                    }}
                }}, {{ passive: true }});

                // Keyboard arrow navigation
                window.addEventListener('keydown', (e) => {{
                    if (e.key === 'ArrowRight') nextSlide();
                    if (e.key === 'ArrowLeft') prevSlide();
                }});

                updateSlideView();
            </script>
            </body>
            </html>
            """
            components.html(carousel_html, height=420)
        else:
            st.info("No product imagery or video available.")

    with col_details:
        st.markdown("### 📋 Commercial & Wholesale Details")

        cat_badge = f'<span class="badge badge-category">{product.get("category_name", "General")}</span>'
        st.markdown(cat_badge, unsafe_allow_html=True)
        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

        # Pricing Metrics
        sp = product.get("selling_price")
        mrp = product.get("mrp")
        disc_pct = product.get("discount_pct", 0)

        p_c1, p_c2, p_c3 = st.columns(3)
        p_c1.metric("Selling Price", money(sp))
        p_c2.metric("MRP", money(mrp) if mrp else "N/A")
        if disc_pct > 0:
            p_c3.metric(
                "Discount",
                f"{disc_pct}% OFF",
                delta=f"-{money(product.get('discount_amount', 0))}",
            )
        else:
            p_c3.metric("Discount", "None")

        st.divider()

        # Wholesale & Stock
        w_c1, w_c2, w_c3 = st.columns(3)
        stock_val = product.get("stock", 0)
        stock_status = "In Stock" if stock_val > 10 else ("Low Stock" if stock_val > 0 else "Out of Stock")
        w_c1.metric("Warehouse Stock", f"{stock_val:,} units", delta=stock_status)
        w_c2.metric("Carton Quantity", f"{product.get('carton_qty') or 1} pcs")
        w_c3.metric("Carton Total Price", money(product.get("carton_price")))

        st.divider()

        # Technical Metadata Table
        st.markdown("##### ⚙️ Technical Specifications")
        meta_items = [
            {"Field": "Product UUID", "Value": str(product.get("id"))},
            {"Field": "HSN Code", "Value": str(product.get("hsn") or "N/A")},
            {"Field": "GST Rate", "Value": f"{product.get('gst') or 0}%"},
            {"Field": "Category Name", "Value": str(product.get("category_name") or "General")},
            {"Field": "Category ID", "Value": str(product.get("category_id") or "N/A")},
            {"Field": "Warehouse ID", "Value": str(product.get("warehouse_id") or "N/A")},
            {"Field": "Wishlist Adds", "Value": str(product.get("wishlist_count", 0))},
            {
                "Field": "Visible Outside Surat",
                "Value": "Yes" if product.get("visible_outside_surat", True) else "No",
            },
        ]

        # Add physical dimensions and weight if available from detail page
        if product.get("dim_width") or product.get("dim_height") or product.get("dim_depth"):
            dims = f"{product.get('dim_width') or '-'} x {product.get('dim_height') or '-'} x {product.get('dim_depth') or '-'} cm"
            meta_items.append({"Field": "Dimensions (W x H x D)", "Value": dims})
        if product.get("weight"):
            meta_items.append({"Field": "Weight", "Value": f"{product.get('weight')} {product.get('weight_unit', 'g')}"})

        meta_df = pd.DataFrame(meta_items)
        st.dataframe(meta_df, hide_index=True, use_container_width=True)

        st.divider()

        # Product Description Section
        desc_text = product.get("description") or product.get("short_description")
        if desc_text:
            st.markdown("##### 📝 Product Description")
            st.markdown(
                f"<div style='background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(128, 128, 128, 0.15); "
                f"border-radius: 8px; padding: 14px 18px; font-size: 0.88rem; line-height: 1.6; color: #cbd5e1;'>"
                f"{desc_text}</div>",
                unsafe_allow_html=True,
            )
            st.divider()
        else:
            st.markdown("##### 📝 Product Description")
            st.caption("No extended text description provided for this catalog item on the live product page.")
            st.divider()

        # Action Buttons
        exp_col1, exp_col2, exp_col3 = st.columns(3)
        with exp_col1:
            st.download_button(
                "📥 Download JSON",
                data=json.dumps(product, indent=2, ensure_ascii=False),
                file_name=f"product_{product.get('id')}.json",
                mime="application/json",
                use_container_width=True,
            )
        with exp_col2:
            st.link_button("🌐 Open Live Product ↗", live_prod_url, use_container_width=True)
        with exp_col3:
            if st.button("⬅️ Return to Catalog", key="return_btn_bottom", use_container_width=True):
                if "product_id" in st.query_params:
                    del st.query_params["product_id"]
                st.session_state.selected_product_id = None
                st.rerun()


# ==============================================================================
# SIDEBAR CONTROLS
# ==============================================================================

with st.sidebar:
    st.markdown("### ⚡ Wholesale Portal")
    st.caption("Catalog Intelligence & Product Explorer")
    st.divider()

    # --- 1. Target Collection Section (Clean & Focused) ---
    st.markdown("##### 🎯 Target Collection")
    try:
        categories = get_clean_categories()
        category_options = {"All Categories (Global)": None}
        for cat in categories:
            cat_name = (cat.get("name") or "").strip()
            if cat_name.lower() in {"view more", "see all", "view all", "more", ""}:
                cat_name = KNOWN_CATEGORY_MAP.get(cat.get("id"), "")
            if not cat_name:
                continue

            label = cat_name
            if cat.get("item_count") is not None:
                label = f"{cat_name} ({cat['item_count']} items)"
            if label in category_options:
                label = f"{label} [{cat['id'][:8]}]"
            category_options[label] = cat["id"]

        selected_category_label = st.selectbox(
            "Category",
            list(category_options.keys()),
            help="Select target category to scrape or browse",
        )
        category_id = category_options[selected_category_label]

    except Exception as e:
        categories = []
        category_id = None
        st.error(f"Category discovery failed: {e}")

    c_lim, c_rf = st.columns([2, 1])
    with c_lim:
        max_products = st.number_input(
            "Limit (0 = all)",
            min_value=0,
            value=0,
            step=50,
            help="Max products to fetch (0 for full category)",
        )
    with c_rf:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        if st.button("🔄 Refresh", help="Reload fresh categories", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    fetch_btn = st.button("🚀 Fetch Products", type="primary", use_container_width=True)

    st.divider()

    # --- 2. Advanced Scraper Settings (Collapsible) ---
    with st.expander("⚙️ Scraper Options", expanded=False):
        warehouse_id = st.text_input(
            "Warehouse ID",
            value=DEFAULT_WAREHOUSE_ID,
            help="Target fulfillment warehouse UUID",
        )
        image_base_url = st.text_input(
            "Image Base URL",
            value=st.session_state.image_base_url,
            help="CDN or domain prefix for relative image paths",
        )
        st.session_state.image_base_url = image_base_url

        p1, p2 = st.columns(2)
        min_price = p1.number_input("Min Price (₹)", min_value=0.0, value=0.0, step=10.0)
        max_price = p2.number_input(
            "Max Price (₹)", min_value=0.0, value=1000000.0, step=100.0
        )

        batch_size = st.selectbox("Batch Size", [25, 50, 100], index=2)

    # --- 3. Dataset Management (Collapsible) ---
    with st.expander("💾 Local Data & Files", expanded=False):
        c_load, c_clear = st.columns(2)
        with c_load:
            if st.button("📂 Load Saved", use_container_width=True):
                if os.path.exists("data/products.json"):
                    try:
                        with open("data/products.json", "r", encoding="utf-8") as f:
                            st.session_state.products = json.load(f)
                        st.toast("Products loaded from data/products.json", icon="✅")
                        st.rerun()
                    except Exception as err:
                        st.error(f"Failed to read file: {err}")
                else:
                    st.warning("No saved data found.")

        with c_clear:
            if st.button("🗑️ Clear Cache", use_container_width=True):
                st.session_state.products = []
                st.session_state.api_count = 0
                st.rerun()

        uploaded_file = st.file_uploader(
            "Import JSON or CSV",
            type=["json", "csv"],
            help="Load an external product export into memory",
        )
        if uploaded_file is not None:
            try:
                if uploaded_file.name.endswith(".json"):
                    imported_data = json.load(uploaded_file)
                else:
                    imported_df = pd.read_csv(uploaded_file)
                    imported_data = imported_df.to_dict("records")

                if isinstance(imported_data, list):
                    st.session_state.products = imported_data
                    st.toast(f"Imported {len(imported_data)} products!", icon="🎉")
                    st.rerun()
                else:
                    st.error("Invalid format: expected a JSON list.")
            except Exception as e:
                st.error(f"Import failed: {e}")


# ==============================================================================
# SCRAPER EXECUTION HANDLER
# ==============================================================================

if fetch_btn:
    if not warehouse_id.strip():
        st.sidebar.error("Warehouse ID is required.")
    elif max_price < min_price:
        st.sidebar.error("Max Price must be greater than Min Price.")
    else:
        progress_bar = st.progress(0, text="Initializing GraphQL connection...")
        status_text = st.empty()

        def update_progress(ratio, fetched, total):
            pct = int(min(max(ratio, 0.0), 1.0) * 100)
            tot_str = f" of {total}" if total else ""
            progress_bar.progress(
                min(max(ratio, 0.0), 1.0),
                text=f"Fetched {fetched}{tot_str} products ({pct}%)...",
            )

        try:
            with st.spinner("Streaming products from catalog API..."):
                fetched_items, total_count = fetch_all_products(
                    min_price=min_price,
                    max_price=max_price,
                    batch_size=batch_size,
                    warehouse_id=warehouse_id.strip(),
                    category_id=category_id,
                    max_products=(max_products if max_products > 0 else None),
                    progress_callback=update_progress,
                )

            st.session_state.products = fetched_items
            st.session_state.api_count = total_count

            # Persist to disk
            with open("data/products.json", "w", encoding="utf-8") as f:
                json.dump(fetched_items, f, indent=2, ensure_ascii=False)

            progress_bar.progress(1.0, text=f"Complete! Fetched {len(fetched_items)} products.")
            st.toast(f"Successfully collected {len(fetched_items)} products!", icon="🎉")
            st.rerun()

        except Exception as err:
            progress_bar.empty()
            st.error(f"Scraping failed: {err}")


# ==============================================================================
# MAIN DASHBOARD AREA & PAGE ROUTING
# ==============================================================================

# Check if a dedicated product detail page is requested
active_prod_id = st.query_params.get("product_id") or st.session_state.get("selected_product_id")

if active_prod_id:
    matched_product = None
    for p in st.session_state.products:
        if str(p.get("id")) == str(active_prod_id):
            matched_product = p
            break

    if not matched_product and os.path.exists("data/products.json"):
        try:
            with open("data/products.json", "r", encoding="utf-8") as f:
                saved_list = json.load(f)
                for p in saved_list:
                    if str(p.get("id")) == str(active_prod_id):
                        matched_product = p
                        break
        except Exception:
            pass

    if matched_product:
        render_product_detail_page(matched_product)
        st.stop()
    else:
        st.warning("Product not found. Returning to catalog...")
        if "product_id" in st.query_params:
            del st.query_params["product_id"]
        st.session_state.selected_product_id = None
        st.rerun()

st.title("⚡ Wholesale Product Explorer")
st.caption("Wholesale Catalog Intelligence • GraphQL Engine • Fast Media Downloader")

products_data = st.session_state.products

if not products_data:
    # Empty State Display
    st.info("No products currently in memory. Fetch new products from the sidebar or load an existing file.")

    st.markdown(
        """
        ### 🌟 Powerful Features Available:
        - **Dynamic Category Scraping**: Scrapes categories in real-time directly from live catalog state.
        - **GraphQL Pagination**: High-efficiency bulk extraction with configurable batches and price filters.
        - **Financial Intelligence**: Automatic calculation of MRP discounts, margins, and carton wholesale values.
        - **Media Asset Downloader**: Multi-threaded, lightning-fast product image ZIP export.
        - **Multi-Format Export**: One-click download in clean Excel (.xlsx), CSV, and JSON.
        - **High-Performance Pagination**: Smooth browsing across thousands of products without browser lag.
        """
    )

else:
    # Prepare DataFrame
    df = pd.DataFrame(products_data)

    # Ensure required columns exist
    if "image_url" not in df.columns:
        df["image_url"] = df["image"].apply(
            lambda x: get_image_url(x, st.session_state.image_base_url)
        )
    else:
        df["image_url"] = df["image"].apply(
            lambda x: get_image_url(x, st.session_state.image_base_url)
        )

    # Calculate inventory values
    df["stock_numeric"] = pd.to_numeric(df["stock"], errors="coerce").fillna(0)
    df["price_numeric"] = pd.to_numeric(df["selling_price"], errors="coerce").fillna(0.0)
    df["inventory_value"] = df["stock_numeric"].clip(lower=0) * df["price_numeric"]

    # --------------------------------------------------------------------------
    # HIGH-LEVEL METRIC RIBBON
    # --------------------------------------------------------------------------
    total_products = len(df)
    in_stock_mask = df["stock_numeric"] > 0
    in_stock_count = int(in_stock_mask.sum())
    out_of_stock_count = int((df["stock_numeric"] <= 0).sum())
    total_val = df["inventory_value"].sum()
    avg_price = df["price_numeric"].mean() if total_products > 0 else 0.0

    avg_discount = 0.0
    if "discount_pct" in df.columns:
        valid_disc = df["discount_pct"].dropna()
        avg_discount = valid_disc[valid_disc > 0].mean() if len(valid_disc[valid_disc > 0]) > 0 else 0.0

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Catalog", f"{total_products:,} items")
    m2.metric("In-Stock Items", f"{in_stock_count:,}", f"{(in_stock_count/max(total_products,1))*100:.0f}% avail")
    m3.metric("Stock Valuation", money(total_val))
    m4.metric("Avg Selling Price", money(avg_price))
    m5.metric("Avg MRP Discount", f"{avg_discount:.1f}%" if avg_discount else "N/A")

    st.divider()

    # --------------------------------------------------------------------------
    # TABBED INTERFACE
    # --------------------------------------------------------------------------
    tab_catalog, tab_analytics, tab_exports = st.tabs(
        ["🛍️ Product Catalog", "📊 Inventory & Price Analytics", "📥 Export & Media Center"]
    )

    # ==========================================================================
    # TAB 1: PRODUCT CATALOG (SEARCH, FILTERS, GALLERY & TABLE)
    # ==========================================================================
    with tab_catalog:
        # Search & Filters Bar
        st.markdown("##### 🔎 Filter & Search")
        sf_col1, sf_col2, sf_col3, sf_col4 = st.columns([2.5, 1.5, 1.5, 1.5])

        with sf_col1:
            search_query = st.text_input(
                "Search Products",
                placeholder="Search by product name, HSN, or ID...",
                label_visibility="collapsed",
            )

        with sf_col2:
            unique_categories = sorted(df["category_name"].dropna().unique().tolist())
            selected_cat_filter = st.selectbox(
                "Filter by Category",
                ["All Categories"] + unique_categories,
                label_visibility="collapsed",
            )

        with sf_col3:
            stock_filter = st.selectbox(
                "Stock Availability",
                ["All Stock", "In Stock Only (>0)", "Low Stock (1-10)", "Out of Stock (≤0)"],
                label_visibility="collapsed",
            )

        with sf_col4:
            discount_filter = st.selectbox(
                "Discount Range",
                ["All Discounts", "Super Deals (>50%)", "Moderate Deals (20-50%)", "Any Discount (>0%)"],
                label_visibility="collapsed",
            )

        # Advanced secondary filters
        with st.expander("More Filters & Display Options", expanded=False):
            af1, af2, af3 = st.columns(3)
            with af1:
                image_filter = st.radio(
                    "Image Availability",
                    ["All Products", "With Image Only", "Without Image Only"],
                    horizontal=True,
                )
            with af2:
                min_p = float(df["price_numeric"].min()) if not df.empty else 0.0
                max_p = float(df["price_numeric"].max()) if not df.empty else 1000.0
                if min_p < max_p:
                    price_range = st.slider(
                        "Price Range (₹)",
                        min_value=min_p,
                        max_value=max_p,
                        value=(min_p, max_p),
                        step=1.0,
                    )
                else:
                    price_range = (min_p, max_p)
            with af3:
                sort_option = st.selectbox(
                    "Sort Results By",
                    [
                        "Default Order",
                        "Price: Low to High",
                        "Price: High to Low",
                        "Discount %: High to Low",
                        "Stock: High to Low",
                        "Stock: Low to High",
                        "Name: A to Z",
                        "Carton Qty: High to Low",
                    ],
                )

        # --- Filter Logic ---
        filtered_df = df.copy()

        # Text search
        if search_query:
            q = search_query.strip()
            mask = (
                filtered_df["name"].astype(str).str.contains(q, case=False, na=False)
                | filtered_df["id"].astype(str).str.contains(q, case=False, na=False)
                | filtered_df["hsn"].astype(str).str.contains(q, case=False, na=False)
                | filtered_df["category_name"].astype(str).str.contains(q, case=False, na=False)
            )
            filtered_df = filtered_df[mask]

        # Category filter
        if selected_cat_filter != "All Categories":
            filtered_df = filtered_df[filtered_df["category_name"] == selected_cat_filter]

        # Stock filter
        if stock_filter == "In Stock Only (>0)":
            filtered_df = filtered_df[filtered_df["stock_numeric"] > 0]
        elif stock_filter == "Low Stock (1-10)":
            filtered_df = filtered_df[
                (filtered_df["stock_numeric"] > 0) & (filtered_df["stock_numeric"] <= 10)
            ]
        elif stock_filter == "Out of Stock (≤0)":
            filtered_df = filtered_df[filtered_df["stock_numeric"] <= 0]

        # Discount filter
        if "discount_pct" in filtered_df.columns:
            if discount_filter == "Super Deals (>50%)":
                filtered_df = filtered_df[filtered_df["discount_pct"] >= 50.0]
            elif discount_filter == "Moderate Deals (20-50%)":
                filtered_df = filtered_df[
                    (filtered_df["discount_pct"] >= 20.0) & (filtered_df["discount_pct"] < 50.0)
                ]
            elif discount_filter == "Any Discount (>0%)":
                filtered_df = filtered_df[filtered_df["discount_pct"] > 0.0]

        # Image filter
        if image_filter == "With Image Only":
            filtered_df = filtered_df[filtered_df["image_url"].fillna("").ne("")]
        elif image_filter == "Without Image Only":
            filtered_df = filtered_df[filtered_df["image_url"].fillna("").eq("")]

        # Price range filter
        if "price_range" in locals():
            filtered_df = filtered_df[
                (filtered_df["price_numeric"] >= price_range[0])
                & (filtered_df["price_numeric"] <= price_range[1])
            ]

        # --- Sorting Logic ---
        if sort_option == "Price: Low to High":
            filtered_df = filtered_df.sort_values("price_numeric", ascending=True)
        elif sort_option == "Price: High to Low":
            filtered_df = filtered_df.sort_values("price_numeric", ascending=False)
        elif sort_option == "Discount %: High to Low" and "discount_pct" in filtered_df.columns:
            filtered_df = filtered_df.sort_values("discount_pct", ascending=False)
        elif sort_option == "Stock: High to Low":
            filtered_df = filtered_df.sort_values("stock_numeric", ascending=False)
        elif sort_option == "Stock: Low to High":
            filtered_df = filtered_df.sort_values("stock_numeric", ascending=True)
        elif sort_option == "Name: A to Z":
            filtered_df = filtered_df.sort_values("name", ascending=True)
        elif sort_option == "Carton Qty: High to Low" and "carton_qty" in filtered_df.columns:
            filtered_df = filtered_df.sort_values("carton_qty", ascending=False)

        # --- View Mode Bar ---
        col_res, col_mode, col_page_size = st.columns([2, 1.2, 1])
        col_res.markdown(f"**Showing {len(filtered_df):,} of {len(df):,} products**")

        with col_mode:
            display_mode = st.radio(
                "Display Mode",
                ["🖼️ Gallery", "📋 Interactive Table"],
                horizontal=True,
                label_visibility="collapsed",
            )

        with col_page_size:
            per_page = st.selectbox(
                "Per page",
                [12, 24, 48, 96],
                index=1,
                label_visibility="collapsed",
                help="Number of items to show per page",
            )

        if filtered_df.empty:
            st.warning("No products match the selected criteria. Try adjusting the search query or filters.")
        else:
            # --- Pagination Calculation ---
            total_items = len(filtered_df)
            total_pages = max(1, (total_items + per_page - 1) // per_page)

            # Ensure current page is valid
            if st.session_state.page > total_pages:
                st.session_state.page = total_pages
            if st.session_state.page < 1:
                st.session_state.page = 1

            start_idx = (st.session_state.page - 1) * per_page
            end_idx = min(start_idx + per_page, total_items)
            page_slice = filtered_df.iloc[start_idx:end_idx]

            # ------------------------------------------------------------------
            # VIEW: GALLERY MODE
            # ------------------------------------------------------------------
            if "Gallery" in display_mode:
                grid_cols = st.columns(4)

                for idx, (_, prod) in enumerate(page_slice.iterrows()):
                    col = grid_cols[idx % 4]
                    with col:
                        # Card Container
                        with st.container(border=True):
                            img_src = prod.get("image_url") or ""
                            if img_src:
                                st.markdown(
                                    f'<div class="card-img-wrapper"><img src="{img_src}" alt="{prod["name"]}" loading="lazy" /></div>',
                                    unsafe_allow_html=True,
                                )
                            else:
                                st.markdown(
                                    '<div class="card-img-wrapper" style="opacity: 0.5; font-size: 0.85rem;">No Image Available</div>',
                                    unsafe_allow_html=True,
                                )

                            # Badges
                            stock_val = prod.get("stock", 0)
                            disc = prod.get("discount_pct", 0)

                            if stock_val > 10:
                                stock_badge = f'<span class="badge badge-in-stock">Stock: {stock_val}</span>'
                            elif stock_val > 0:
                                stock_badge = f'<span class="badge badge-low-stock">Low: {stock_val}</span>'
                            else:
                                stock_badge = '<span class="badge badge-out-stock">Out of Stock</span>'

                            disc_badge = (
                                f'<span class="badge badge-discount">-{disc}% OFF</span>'
                                if (disc and disc > 0)
                                else ""
                            )

                            sp_val = prod.get("selling_price")
                            mrp_val = prod.get("mrp")
                            mrp_html = (
                                f'<span class="mrp-price">{money(mrp_val)}</span>'
                                if (mrp_val and mrp_val > (sp_val or 0))
                                else ""
                            )
                            c_qty = prod.get("carton_qty") or 1
                            c_val = prod.get("carton_price")

                            prod_ext_url = f"{BASE_URL.rstrip('/')}/product/{prod['id']}"

                            st.markdown(
                                f"""
                                <div class="card-badges-row">
                                    <span>{stock_badge}</span>
                                    <span>{disc_badge}</span>
                                </div>
                                <div class="product-title" title="{prod['name']}">{prod['name']}</div>
                                <div class="card-category-tag">📁 {prod.get('category_name', 'General')}</div>
                                <div class="price-row">
                                    <span class="selling-price">{money(sp_val)}</span>
                                    {mrp_html}
                                </div>
                                <div class="card-carton-info">
                                    Carton: {c_qty} pcs ({money(c_val) if c_val else 'N/A'})
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )

                            # Card Action Controls: Primary Clickable Card Action + External Product Page Link
                            c_act1, c_act2 = st.columns([3, 1])
                            with c_act1:
                                if st.button("🔍 View Details", key=f"inspect_{prod['id']}", use_container_width=True, type="secondary"):
                                    st.query_params["product_id"] = str(prod["id"])
                                    st.session_state.selected_product_id = str(prod["id"])
                                    st.rerun()
                            with c_act2:
                                st.markdown(
                                    f'<a href="{prod_ext_url}" target="_blank" rel="noopener noreferrer" class="card-ext-btn" title="Open live product page">🔗</a>',
                                    unsafe_allow_html=True,
                                )

            # ------------------------------------------------------------------
            # VIEW: TABLE MODE
            # ------------------------------------------------------------------
            else:
                table_cols = [
                    "image_url",
                    "name",
                    "category_name",
                    "selling_price",
                    "mrp",
                    "discount_pct",
                    "stock",
                    "carton_qty",
                    "carton_price",
                    "gst",
                    "hsn",
                    "id",
                ]
                display_table_cols = [c for c in table_cols if c in filtered_df.columns]

                st.dataframe(
                    page_slice[display_table_cols],
                    column_config={
                        "image_url": st.column_config.ImageColumn("Image", width="small"),
                        "name": st.column_config.TextColumn("Product Name", width="medium"),
                        "category_name": st.column_config.TextColumn("Category"),
                        "selling_price": st.column_config.NumberColumn("Selling Price", format="₹%.2f"),
                        "mrp": st.column_config.NumberColumn("MRP", format="₹%.2f"),
                        "discount_pct": st.column_config.NumberColumn("Discount", format="%.1f%%"),
                        "stock": st.column_config.NumberColumn("Stock"),
                        "carton_qty": st.column_config.NumberColumn("Carton Qty"),
                        "carton_price": st.column_config.NumberColumn("Carton Value", format="₹%.2f"),
                        "gst": st.column_config.NumberColumn("GST %", format="%d%%"),
                        "hsn": st.column_config.TextColumn("HSN Code"),
                        "id": st.column_config.TextColumn("Product UUID"),
                    },
                    use_container_width=True,
                    hide_index=True,
                )

                t_insp_col, _ = st.columns([2, 3])
                with t_insp_col:
                    table_prods = page_slice.to_dict("records")
                    options_map = {"Select a product to inspect on a full page...": None}
                    for p in table_prods:
                        options_map[f"{p.get('name', 'Product')} ({str(p.get('id'))[:8]})"] = str(p.get("id"))

                    selected_table_item = st.selectbox(
                        "Open Full Product Page",
                        options=list(options_map.keys()),
                        index=0,
                        help="Choose a product to inspect all details and media",
                    )
                    if selected_table_item != "Select a product to inspect on a full page...":
                        chosen_id = options_map[selected_table_item]
                        if chosen_id:
                            st.query_params["product_id"] = chosen_id
                            st.session_state.selected_product_id = chosen_id
                            st.rerun()

            # --- Pagination Navigation Controls ---
            st.divider()
            nav_prev, nav_info, nav_next, nav_jump = st.columns([1, 2, 1, 1.5])

            with nav_prev:
                if st.button("⬅️ Previous", disabled=(st.session_state.page <= 1), use_container_width=True):
                    st.session_state.page -= 1
                    st.rerun()

            with nav_info:
                st.markdown(
                    f"<p style='text-align: center; margin-top: 6px;'><b>Page {st.session_state.page} of {total_pages}</b> &nbsp;({start_idx+1}-{end_idx} of {total_items:,} items)</p>",
                    unsafe_allow_html=True,
                )

            with nav_next:
                if st.button("Next ➡️", disabled=(st.session_state.page >= total_pages), use_container_width=True):
                    st.session_state.page += 1
                    st.rerun()

            with nav_jump:
                target_page = st.number_input(
                    "Go to Page",
                    min_value=1,
                    max_value=total_pages,
                    value=st.session_state.page,
                    label_visibility="collapsed",
                )
                if target_page != st.session_state.page:
                    st.session_state.page = target_page
                    st.rerun()

    # ==========================================================================
    # TAB 2: INVENTORY & PRICE ANALYTICS
    # ==========================================================================
    with tab_analytics:
        st.subheader("📊 Catalog & Inventory Intelligence")

        a_col1, a_col2 = st.columns(2)

        with a_col1:
            st.markdown("##### 📁 Products per Category")
            cat_counts = df["category_name"].value_counts().reset_index()
            cat_counts.columns = ["Category", "Product Count"]
            st.dataframe(cat_counts, use_container_width=True, hide_index=True)

        with a_col2:
            st.markdown("##### 📦 Stock Health Distribution")
            stock_summary = pd.DataFrame(
                [
                    {"Status": "In Stock (>10)", "Count": int((df["stock_numeric"] > 10).sum())},
                    {
                        "Status": "Low Stock (1-10)",
                        "Count": int(((df["stock_numeric"] > 0) & (df["stock_numeric"] <= 10)).sum()),
                    },
                    {"Status": "Out of Stock (0)", "Count": int((df["stock_numeric"] == 0).sum())},
                    {"Status": "Backordered (<0)", "Count": int((df["stock_numeric"] < 0).sum())},
                ]
            )
            st.dataframe(stock_summary, use_container_width=True, hide_index=True)

        st.divider()

        top_deal_col, top_stock_col = st.columns(2)

        with top_deal_col:
            st.markdown("##### 🔥 Top 10 Best Deals (% Off MRP)")
            if "discount_pct" in df.columns:
                top_deals = df.nlargest(10, "discount_pct")[
                    ["name", "category_name", "selling_price", "mrp", "discount_pct"]
                ]
                st.dataframe(
                    top_deals,
                    column_config={
                        "name": "Product",
                        "category_name": "Category",
                        "selling_price": st.column_config.NumberColumn("Selling Price", format="₹%.2f"),
                        "mrp": st.column_config.NumberColumn("MRP", format="₹%.2f"),
                        "discount_pct": st.column_config.NumberColumn("Discount", format="%.1f%%"),
                    },
                    use_container_width=True,
                    hide_index=True,
                )

        with top_stock_col:
            st.markdown("##### 🏢 Top 10 Highest Stock Inventory")
            top_stock = df.nlargest(10, "stock_numeric")[
                ["name", "category_name", "stock", "selling_price", "inventory_value"]
            ]
            st.dataframe(
                top_stock,
                column_config={
                    "name": "Product",
                    "category_name": "Category",
                    "stock": "Stock Units",
                    "selling_price": st.column_config.NumberColumn("Price", format="₹%.2f"),
                    "inventory_value": st.column_config.NumberColumn("Valuation", format="₹%.2f"),
                },
                use_container_width=True,
                hide_index=True,
            )

    # ==========================================================================
    # TAB 3: EXPORT & MEDIA CENTER
    # ==========================================================================
    with tab_exports:
        st.subheader("📥 Data Export & Media Downloader")

        # --- Data File Exports ---
        st.markdown("##### 📄 Export Product Data")
        st.caption("Download current filtered dataset or entire collection in standard enterprise formats.")

        export_target = st.radio(
            "Export Scope",
            ["Filtered Results Only", "All Loaded Products"],
            horizontal=True,
        )

        chosen_df = filtered_df if export_target == "Filtered Results Only" else df

        exp_c1, exp_c2, exp_c3 = st.columns(3)

        with exp_c1:
            csv_data = chosen_df.drop(columns=["stock_numeric", "price_numeric", "inventory_value"], errors="ignore")
            st.download_button(
                "📥 Download CSV (.csv)",
                data=csv_data.to_csv(index=False).encode("utf-8-sig"),
                file_name="products_export.csv",
                mime="text/csv",
                use_container_width=True,
            )

        with exp_c2:
            excel_bytes = export_excel(
                chosen_df.drop(columns=["stock_numeric", "price_numeric", "inventory_value"], errors="ignore").to_dict(
                    "records"
                )
            )
            st.download_button(
                "📊 Download Excel (.xlsx)",
                data=excel_bytes,
                file_name="products_export.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        with exp_c3:
            json_str = json.dumps(
                chosen_df.drop(columns=["stock_numeric", "price_numeric", "inventory_value"], errors="ignore").to_dict(
                    "records"
                ),
                indent=2,
                ensure_ascii=False,
            )
            st.download_button(
                "🌐 Download JSON (.json)",
                data=json_str,
                file_name="products_export.json",
                mime="application/json",
                use_container_width=True,
            )

        st.divider()

        # --- Multi-threaded Image Downloader ---
        st.markdown("##### 🖼️ High-Speed Product Images Downloader")
        st.caption(
            "Downloads high-resolution images concurrently using worker threads and packages them into a clean ZIP archive."
        )

        img_col1, img_col2 = st.columns(2)
        with img_col1:
            image_naming = st.selectbox(
                "Image File Naming Scheme",
                ["Product UUID (e.g. e8e8793c.jpg)", "Sanitized Product Name (e.g. mini-aluminium-stand.jpg)"],
            )
        with img_col2:
            max_workers = st.slider("Concurrent Download Threads", min_value=2, max_value=20, value=8)

        if st.button("📦 Prepare Images ZIP Archive", type="primary", use_container_width=True):
            items_to_download = chosen_df[chosen_df["image_url"].fillna("").ne("")].copy()

            if items_to_download.empty:
                st.warning("No products with valid image URLs found in the selected scope.")
            else:
                download_progress = st.progress(0, text="Starting concurrent media download...")
                zip_buffer = io.BytesIO()

                def download_single(item):
                    url = item["image_url"]
                    prod_id = str(item["id"])
                    raw_name = str(item.get("name", prod_id))

                    ext = urlparse(url).path.rsplit(".", 1)[-1].lower()
                    if ext not in ["jpg", "jpeg", "png", "webp"]:
                        ext = "jpg"

                    if "Sanitized Product Name" in image_naming:
                        clean_fn = re.sub(r"[^\w\-_]", "_", raw_name.strip())[:60]
                        filename = f"{clean_fn}_{prod_id[:8]}.{ext}"
                    else:
                        filename = f"{prod_id}.{ext}"

                    try:
                        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                        if res.status_code == 200:
                            return (filename, res.content, True)
                    except Exception:
                        pass
                    return (filename, None, False)

                completed = 0
                total_to_dl = len(items_to_download)
                success_count = 0

                records = items_to_download.to_dict("records")
                downloaded_files = []

                with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                    futures = [executor.submit(download_single, r) for r in records]
                    for fut in concurrent.futures.as_completed(futures):
                        fname, data, ok = fut.result()
                        completed += 1
                        if ok and data:
                            downloaded_files.append((fname, data))
                            success_count += 1
                        download_progress.progress(
                            completed / total_to_dl,
                            text=f"Downloaded {completed}/{total_to_dl} images ({success_count} succeeded)...",
                        )

                # Write zip archive
                with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                    for fname, data in downloaded_files:
                        zf.writestr(f"images/{fname}", data)

                st.session_state.image_zip_data = zip_buffer.getvalue()
                st.session_state.zip_success_count = success_count

                download_progress.progress(1.0, text=f"Finished: {success_count} images compressed successfully!")
                st.toast(f"ZIP ready with {success_count} images!", icon="📦")

        if "image_zip_data" in st.session_state and st.session_state.image_zip_data:
            st.download_button(
                f"📥 Download Image ZIP ({st.session_state.get('zip_success_count', 0)} images)",
                data=st.session_state.image_zip_data,
                file_name="product_images.zip",
                mime="application/zip",
                use_container_width=True,
            )
