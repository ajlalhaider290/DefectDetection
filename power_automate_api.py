import os
import sys
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

try:
    import google.generativeai as genai
except ImportError:
    print("Error: google-generativeai not installed. Run: pip install google-generativeai", file=sys.stderr)
    sys.exit(1)

app = FastAPI(title="Power Automate Webhook API (Gemini)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- GEMINI SETTINGS ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    print("WARNING: GEMINI_API_KEY environment variable is not set. Cable detection will fail.")

class DetectionRequest(BaseModel):
    sharepoint_link: str
    mime_type: str = "image/jpeg"

class DetectionResponse(BaseModel):
    cable_description: str

def _sharepoint_link_to_download_url(link: str) -> str:
    """
    Convert a SharePoint sharing link into a direct download URL.
    Works with anonymous 'Anyone with the link' sharing links.
    
    Supports formats like:
      https://company.sharepoint.com/:i:/s/SiteName/ExxxxHash?e=token
      https://company-my.sharepoint.com/personal/user/_layouts/15/download.aspx?share=...
    """
    # If it's already a direct download link, return as-is
    if "download.aspx" in link:
        return link

    # Convert sharing links: replace :i: (or :x:, :b:, :u: etc.) with download.aspx
    # Pattern: https://host/:X:/s/Site/ItemId?params
    # Convert to: https://host/personal/... or use the download=1 trick
    parsed = urlparse(link)
    
    # Add download=1 query param to force direct download
    query_params = parse_qs(parsed.query)
    query_params["download"] = ["1"]
    new_query = urlencode(query_params, doseq=True)
    
    download_url = urlunparse((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        parsed.params,
        new_query,
        parsed.fragment,
    ))
    return download_url

@app.post("/detect_cables", response_model=DetectionResponse)
async def detect_cables_api(request: DetectionRequest):
    """
    Endpoint for Power Automate to send a SharePoint sharing link.
    The server downloads the image directly (no Azure keys needed for anonymous links)
    and passes it to Gemini for cable defect analysis.
    """
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not set on the server.")

    link = request.sharepoint_link.strip()
    if not link:
        raise HTTPException(status_code=400, detail="sharepoint_link cannot be empty.")

    # Convert sharing link to direct download URL
    download_url = _sharepoint_link_to_download_url(link)

    # Download the image directly from SharePoint
    try:
        resp = requests.get(download_url, timeout=30, allow_redirects=True)
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Failed to download image from SharePoint: {e}")

    if resp.status_code != 200:
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"SharePoint returned HTTP {resp.status_code}. "
                   f"Make sure the link uses 'Anyone with the link' sharing. Response: {resp.text[:500]}"
        )

    # Check that we actually got an image and not an HTML login page
    content_type = resp.headers.get("Content-Type", "")
    if "text/html" in content_type:
        raise HTTPException(
            status_code=403,
            detail="SharePoint returned an HTML page instead of an image. "
                   "This means the link requires authentication. "
                   "Please ensure the sharing link is set to 'Anyone with the link' (anonymous access)."
        )

    image_bytes = resp.content

    model = genai.GenerativeModel("gemini-2.0-flash")

    prompt = (
    "You are analyzing a product image submitted for quality inspection. "
    "Perform a detailed defect analysis and respond in the following structured format:\n\n"

    "1. CABLES DETECTED: State whether any cables are visible in the image (Yes / No / Unclear).\n\n"

    "2. CABLE INVENTORY: For each cable visible, provide:\n"
    "   - Cable Type: (e.g., USB-C, HDMI, Ethernet/RJ45, power cord, Lightning, "
    "DisplayPort, coaxial, audio jack, fiber optic, or Unknown if unidentifiable)\n"
    "   - Color: Describe the primary color(s)\n"
    "   - Condition: (Good / Minor Wear / Damaged / Severely Damaged)\n"
    "   - Defect Detected: (Yes / No)\n\n"

    "3. DEFECT ANALYSIS: For each defect found, specify:\n"
    "   - Defect Type: (Surface Crack / Corrosion / Physical Deformation / "
    "Coating Defect / Connector Damage / Contamination / Wear & Abrasion / No Defect Found)\n"
    "   - Severity: (Low / Medium / High / Critical)\n"
    "   - Confidence Score: (0-100%)\n"
    "   - Affected Area: Describe the location of the defect on the cable\n\n"

    "4. OVERALL ASSESSMENT: Summarize the overall condition of all cables in the image.\n\n"

    "5. RECOMMENDED ACTION: Suggest next steps based on the findings "
    "(e.g., replace immediately, monitor, no action needed, resubmit clearer image).\n\n"

    "Important rules:\n"
    "- If the image is too blurry or unclear to assess, state this explicitly — do not guess.\n"
    "- If no cables are found, state 'No cables detected' and skip sections 2 and 3.\n"
    "- If multiple cables are present, analyze each one separately.\n"
    "- Be factual and precise. Do not speculate beyond what is clearly visible."
)

    image_part = {
        "mime_type": request.mime_type,
        "data": image_bytes,
    }

    try:
        response = model.generate_content([prompt, image_part])
        return DetectionResponse(cable_description=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calling Gemini API: {str(e)}")

# To run this file:
# uvicorn power_automate_api:app --port 8000
