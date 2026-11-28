import json
import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

# ==========================================
# CONFIGURATION & CONSTANTS
# ==========================================

BASE_URL = "https://cheaperzone.in/"
API_URL = "https://gql.cheaperzoneretail.in/v1/graphql"
DEFAULT_IMAGE_BASE_URL = "https://api.cheaperzoneretail.in/"
DEFAULT_WAREHOUSE_ID = "fd3abea8-d801-4841-bc1e-6c507a61938d"
DEFAULT_CUSTOMER_ID = "00000000-0000-0000-0000-000000000000"

HEADERS = {
    "accept": "*/*",
    "content-type": "application/json",
    "origin": "https://cheaperzone.in",
    "referer": "https://cheaperzone.in/",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "x-cheaperzone-client": "website",
}


# ==========================================
# CATEGORY DISCOVERY
# ==========================================

IGNORED_CATEGORY_NAMES = {
    "view more",
    "view all",
    "see all",
    "shop now",
    "explore",
    "read more",
    "more",
    "click here",
    "all",
}

KNOWN_CATEGORY_MAP = {
    "dba444b5-90e2-4596-bac9-549b7da3b6d3": "HOME & KITCHEN PRODUCTS",
    "4e7bec22-e880-412c-ae37-c04257c35202": "CAR ACCESSORIES",
    "833d2023-bcfa-4428-8887-a293a70f55dc": "BEAUTY PRODUCTS",
    "ea022e9c-9f3a-4183-89e5-c953fee5825f": "MASSAGE PRODUCTS",
    "25d9616d-af6e-4530-a650-29bafb87d8b2": "FASHION PRODUCTS",
    "24d580fc-9a49-4a75-b66b-bda5bfde7f83": "BATHROOM ACCESSORIES",
    "8f81e5d1-5127-4c98-ba2b-e95fc79e134b": "HOME DECOR",
}


def fetch_categories(include_empty=False, retries=3, delay=1.0, **kwargs):
    """
    Extracts canonical category metadata directly from portal Next.js server state:
    <script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"data":{"categories": [...]}}}}
    Falls back to HTML anchor parsing if Next.js state is not present.
    """
    last_error = None
    for attempt in range(retries):
        try:
            response = requests.get(
                BASE_URL,
                headers={
                    "User-Agent": HEADERS["user-agent"],
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                },
                timeout=30,
            )
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            # --- Primary: Direct Next.js State Extraction ---
            next_data_script = soup.find("script", id="__NEXT_DATA__")
            if next_data_script and next_data_script.string:
                try:
                    payload = json.loads(next_data_script.string)
                    raw_categories = (
                        payload.get("props", {})
                        .get("pageProps", {})
                        .get("data", {})
                        .get("categories", [])
                    )
                    if raw_categories:
                        categories = []
                        for cat in raw_categories:
                            cid = cat.get("id")
                            cname = (cat.get("name") or "").strip()
                            product_agg = cat.get("productCount", {}).get("aggregate", {})
                            item_count = (
                                product_agg.get("count", 0)
                                if isinstance(product_agg, dict)
                                else 0
                            )

                            if not cname or cname.lower() in IGNORED_CATEGORY_NAMES:
                                cname = KNOWN_CATEGORY_MAP.get(cid, cname)

                            if not include_empty and item_count == 0:
                                continue

                            categories.append({
                                "id": cid,
                                "name": cname,
                                "raw_name": cname,
                                "item_count": item_count,
                                "image": cat.get("image", ""),
                            })

                        if categories:
                            return sorted(categories, key=lambda x: x["name"].lower())
                except Exception:
                    pass

            # --- Fallback: DOM HTML Extraction ---
            categories = {}
            pattern = re.compile(r"/category/([0-9a-fA-F-]{36})/?")

            for link in soup.select("a[href]"):
                href = urljoin(BASE_URL, link.get("href", ""))
                parsed = urlparse(href)

                if parsed.netloc != urlparse(BASE_URL).netloc:
                    continue

                match = pattern.search(parsed.path)
                if not match:
                    continue

                category_id = match.group(1)
                raw_text = link.get_text(" ", strip=True)

                # Clean item count from name if present, e.g. "BABY PRODUCT ( 32 Items)"
                count_match = re.search(r"\(\s*(\d+)\s*Items?\s*\)", raw_text, re.IGNORECASE)
                item_count = int(count_match.group(1)) if count_match else None
                clean_name = re.sub(r"\(\s*\d+\s*Items?\s*\)", "", raw_text, flags=re.IGNORECASE).strip()

                # If name is generic (like 'View More') or empty, check known category mapping
                if not clean_name or clean_name.lower() in IGNORED_CATEGORY_NAMES:
                    if category_id in KNOWN_CATEGORY_MAP:
                        clean_name = KNOWN_CATEGORY_MAP[category_id]
                    else:
                        continue

                # Skip empty categories if requested
                if not include_empty and item_count == 0:
                    continue

                # Preserve better category data; never overwrite with generic text or text without counts
                if category_id not in categories or (
                    item_count is not None and categories[category_id].get("item_count") is None
                ):
                    categories[category_id] = {
                        "id": category_id,
                        "name": clean_name,
                        "raw_name": raw_text,
                        "item_count": item_count,
                    }

            # Final pass: resolve any remaining generic names
            for cid, cdata in list(categories.items()):
                if cdata["name"].lower() in IGNORED_CATEGORY_NAMES or not cdata["name"]:
                    if cid in KNOWN_CATEGORY_MAP:
                        cdata["name"] = KNOWN_CATEGORY_MAP[cid]
                    else:
                        del categories[cid]

            if categories:
                return sorted(categories.values(), key=lambda x: x["name"].lower())

        except Exception as e:
            last_error = e
            if attempt < retries - 1:
                time.sleep(delay * (attempt + 1))

    if last_error:
        raise RuntimeError(f"Failed to fetch categories after {retries} attempts: {last_error}")
    return []


# ==========================================
# GRAPHQL QUERY
# ==========================================

QUERY = """
query MyQuery(
    $categoryId: uuid,
    $customerId: uuid,
    $limit: Int!,
    $offset: Int!,
    $minPrice: float8!,
    $maxPrice: float8!,
    $orderBy: Products_order_by,
    $warehouseId: uuid
) {
    WarehouseStock(
        where: {
            warehouseId: {_eq: $warehouseId},
            Product: {
                ProductCategory: {
                    id: {_eq: $categoryId}
                },
                visibleOutsideSurat: {_eq: true},
                isActive: {_eq: true},
                isDeleted: {_eq: false},
                displayPrice: {
                    _gte: $minPrice,
                    _lte: $maxPrice
                }
            }
        },
        order_by: [
            {Product: $orderBy},
            {totalQty: desc}
        ],
        limit: $limit,
        offset: $offset
    ) {
        totalQty

        Product {
            id
            name
            displayPrice
            cartonQty
            hsn
            gst
            visibleOutsideSurat
            mrp

            attatchments: Attachments(
                where: {isDefault: {_eq: true}}
            ) {
                path
                type
                isDefault
            }

            allAttachments: Attachments {
                path
                type
                isDefault
            }

            productCategory: ProductCategory {
                name
                id
            }

            warehouseStock: WarehouseStock {
                totalQty
                warehouseId
            }

            WishListProduct_aggregate(
                where: {
                    customer_id: {_eq: $customerId}
                }
            ) {
                aggregate {
                    count
                }
            }
        }
    }

    Products_aggregate(
        where: {
            visibleOutsideSurat: {_eq: true},
            isActive: {_eq: true},
            isDeleted: {_eq: false},
            ProductCategory: {
                id: {_eq: $categoryId}
            },
            displayPrice: {
                _gte: $minPrice,
                _lte: $maxPrice
            }
        }
    ) {
        aggregate {
            count
        }
    }
}
"""


# ==========================================
# API REQUEST
# ==========================================


def fetch_batch(
    session, offset, limit, min_price, max_price, warehouse_id, category_id=None
):
    """Executes a single paginated GraphQL query batch."""
    variables = {
        "categoryId": category_id,
        "customerId": DEFAULT_CUSTOMER_ID,
        "limit": limit,
        "offset": offset,
        "minPrice": min_price,
        "maxPrice": max_price,
        "orderBy": None,
        "warehouseId": warehouse_id,
    }

    response = session.post(
        API_URL,
        headers=HEADERS,
        json={"operationName": "MyQuery", "variables": variables, "query": QUERY},
        timeout=60,
    )

    response.raise_for_status()
    result = response.json()

    if result.get("errors"):
        error_msg = "; ".join([e.get("message", "Unknown error") for e in result["errors"]])
        raise RuntimeError(f"GraphQL Error: {error_msg}")

    return result.get("data", {})


SINGLE_PRODUCT_QUERY = """
query GetAttachments($id: uuid!) {
    Products(where: {id: {_eq: $id}}) {
        id
        name
        Attachments {
            path
            type
            isDefault
        }
    }
}
"""


def fetch_product_attachments(product_id):
    """
    Fetches all image attachments and videos for a specific product ID on-demand.
    Used by the detail modal when inspecting cached or older saved products.
    """
    if not product_id:
        return [], []
    try:
        session = requests.Session()
        session.headers.update(HEADERS)
        response = session.post(
            API_URL,
            headers=HEADERS,
            json={"query": SINGLE_PRODUCT_QUERY, "variables": {"id": str(product_id)}},
            timeout=10,
        )
        if response.status_code == 200:
            data = response.json().get("data", {})
            prods = data.get("Products", [])
            if prods:
                attachments = prods[0].get("Attachments", [])
                all_images = []
                all_videos = []
                for att in attachments:
                    p = att.get("path") or ""
                    t = (att.get("type") or "").upper()
                    if p.endswith((".mp4", ".mov", ".webm")) or t == "VIDEO":
                        if p not in all_videos:
                            all_videos.append(p)
                    elif p:
                        resolved = resolve_image_path(p, preferred_width=600)
                        if resolved not in all_images:
                            all_images.append(resolved)
                return all_images, all_videos
    except Exception:
        pass
    return [], []


def fetch_product_detail_page(product_id):
    """
    Fetches the full product detail data from the live Next.js product page:
    https://cheaperzone.in/product/{product_id}
    Extracts the product props, description (if present), dimensions, weight, and specifications.
    """
    if not product_id:
        return {}
    url = f"{BASE_URL.rstrip('/')}/product/{product_id}"
    try:
        resp = requests.get(
            url,
            headers={
                "User-Agent": HEADERS["user-agent"],
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
            timeout=10,
        )
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            script = soup.find("script", id="__NEXT_DATA__")
            if script and script.string:
                data = json.loads(script.string)
                prod = data.get("props", {}).get("pageProps", {}).get("product", {})
                if isinstance(prod, dict) and prod:
                    return prod
    except Exception:
        pass
    return {}


def resolve_image_path(path, preferred_width=600):
    """
    Transforms multi-resolution thumbnail paths into a valid, single-width URL.
    Backend API stores paths indicating available dimensions (e.g. w-200-400-600-900),
    while the CDN serves images under individual resolution directories (e.g. w-600).
    """
    if not path:
        return ""

    match = re.search(r"/w-([0-9]+(?:-[0-9]+)+)/", path)
    if match:
        sizes = [int(s) for s in match.group(1).split("-")]
        if preferred_width in sizes:
            chosen = preferred_width
        elif any(s >= preferred_width for s in sizes):
            chosen = min([s for s in sizes if s >= preferred_width])
        else:
            chosen = max(sizes)
        return path[:match.start()] + f"/w-{chosen}/" + path[match.end():]

    return path


# ==========================================
# PRODUCT NORMALIZATION
# ==========================================


def normalize_product(row, warehouse_id=DEFAULT_WAREHOUSE_ID):
    """
    Transforms raw GraphQL nested response into a clean, flat dictionary.
    Computes financial metrics (discount %, margin, carton price).
    """
    product = row.get("Product")
    if not product:
        return None

    attachments = product.get("attatchments") or []
    all_attachments = product.get("allAttachments") or []

    raw_image = ""
    if attachments and attachments[0].get("path"):
        raw_image = attachments[0].get("path")
    elif all_attachments and all_attachments[0].get("path"):
        raw_image = all_attachments[0].get("path")

    primary_image = resolve_image_path(raw_image, preferred_width=600)

    # Collect and normalize all image and video attachments
    all_images = []
    all_videos = []
    if primary_image:
        all_images.append(primary_image)

    for att in all_attachments:
        p = att.get("path") or ""
        t = (att.get("type") or "").upper()
        if p.endswith((".mp4", ".mov", ".webm")) or t == "VIDEO":
            if p not in all_videos:
                all_videos.append(p)
        elif p:
            resolved_p = resolve_image_path(p, preferred_width=600)
            if resolved_p not in all_images:
                all_images.append(resolved_p)

    category = product.get("productCategory") or {}
    wishlist = product.get("WishListProduct_aggregate") or {}
    wishlist_aggregate = wishlist.get("aggregate") or {}

    selling_price = product.get("displayPrice")
    mrp = product.get("mrp")
    carton_qty = product.get("cartonQty")

    # Financial computations
    discount_pct = 0.0
    discount_amount = 0.0
    if mrp and selling_price and mrp > selling_price:
        discount_amount = round(float(mrp) - float(selling_price), 2)
        discount_pct = round((discount_amount / float(mrp)) * 100, 1)

    carton_price = None
    if selling_price is not None and carton_qty:
        try:
            carton_price = round(float(selling_price) * float(carton_qty), 2)
        except (ValueError, TypeError):
            carton_price = None

    raw_stock = row.get("totalQty")
    try:
        stock = int(raw_stock) if raw_stock is not None else 0
    except (ValueError, TypeError):
        stock = 0

    return {
        "id": product.get("id"),
        "name": (product.get("name") or "").strip(),
        "selling_price": float(selling_price) if selling_price is not None else None,
        "mrp": float(mrp) if mrp is not None else None,
        "discount_pct": discount_pct,
        "discount_amount": discount_amount,
        "gst": product.get("gst"),
        "hsn": str(product.get("hsn") or "").strip(),
        "carton_qty": carton_qty,
        "carton_price": carton_price,
        "stock": stock,
        "category_id": category.get("id"),
        "category_name": (category.get("name") or "").strip() or "General",
        "warehouse_id": warehouse_id,
        "image": primary_image,
        "images": all_images,
        "videos": all_videos,
        "image_type": (attachments[0].get("type") if attachments else "IMAGE"),
        "wishlist_count": wishlist_aggregate.get("count", 0),
        "visible_outside_surat": product.get("visibleOutsideSurat", True),
    }


# ==========================================
# FETCH ALL PRODUCTS
# ==========================================


def fetch_all_products(
    min_price=0.0,
    max_price=1000000.0,
    batch_size=100,
    warehouse_id=DEFAULT_WAREHOUSE_ID,
    category_id=None,
    max_products=None,
    progress_callback=None,
):
    """
    Fetches products with automatic pagination, progress reporting,
    and strict max_products cap.
    """
    session = requests.Session()
    session.headers.update(HEADERS)

    products = {}
    offset = 0
    total_count = None

    while True:
        # Determine batch limit without exceeding max_products requirement
        current_limit = batch_size
        if max_products:
            remaining = max_products - len(products)
            if remaining <= 0:
                break
            current_limit = min(batch_size, remaining)

        data = fetch_batch(
            session=session,
            offset=offset,
            limit=current_limit,
            min_price=min_price,
            max_price=max_price,
            warehouse_id=warehouse_id,
            category_id=category_id,
        )

        rows = data.get("WarehouseStock", [])

        if total_count is None:
            total_count = (
                data.get("Products_aggregate", {}).get("aggregate", {}).get("count", 0)
            )

        if not rows:
            break

        for row in rows:
            product = normalize_product(row, warehouse_id=warehouse_id)
            if product and product.get("id"):
                products[product["id"]] = product
                if max_products and len(products) >= max_products:
                    break

        offset += len(rows)

        if progress_callback:
            target = min(total_count, max_products) if (max_products and total_count) else max(total_count or 1, 1)
            progress_ratio = min(len(products) / max(target, 1), 1.0)
            progress_callback(progress_ratio, len(products), total_count)

        if len(rows) < current_limit:
            break

        if max_products and len(products) >= max_products:
            break

        time.sleep(0.2)

    product_list = list(products.values())
    if max_products:
        product_list = product_list[:max_products]

    return product_list, total_count
