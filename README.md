# 🔍 Cable Defect Inspection API

A FastAPI REST server that uses **Google Gemini 2.0 Flash** (vision model) to perform automated cable quality inspection. Designed to integrate with **Microsoft Power Automate** for end-to-end workflow automation.

## How It Works

1. You send a **SharePoint sharing link** to the API.
2. The server downloads the image directly from SharePoint.
3. The image is analyzed by Google Gemini for defects.
4. A structured defect report is returned as JSON.

## Features

- 🔗 Accepts SharePoint anonymous sharing links — no Azure AD keys required
- 🤖 Powered by Gemini 2.0 Flash vision model
- 📋 Structured defect reports (cable type, condition, severity, confidence)
- ⚡ Power Automate ready via public tunneling (ngrok)
- 🔒 CORS enabled for cross-origin requests

## Quick Start

### 1. Install Dependencies

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file:

```ini
GEMINI_API_KEY=your_gemini_api_key_here
```

### 3. Run the Server

```bash
uvicorn power_automate_api:app --port 8000 --env-file .env
```

### 4. Expose via Tunnel (for Power Automate)

```bash
ngrok http 8000
```

## API Endpoint

### `POST /detect_cables`

**Request Body:**

```json
{
  "sharepoint_link": "https://company.sharepoint.com/:i:/s/Site/ExxxxHash?e=token",
  "mime_type": "image/jpeg"
}
```

**Response:**

```json
{
  "cable_description": "1. CABLES DETECTED: Yes\n\n2. CABLE INVENTORY: ..."
}
```

> **Note:** The SharePoint link must use **"Anyone with the link"** sharing (anonymous access). Links restricted to specific people or your organization will be blocked.

## Defect Report Format

The Gemini model returns a structured analysis covering:

| Section              | Details                                                       |
| -------------------- | ------------------------------------------------------------- |
| Cables Detected      | Yes / No / Unclear                                            |
| Cable Inventory      | Type, Color, Condition, Defect Detected                       |
| Defect Analysis      | Defect Type, Severity, Confidence Score, Affected Area        |
| Overall Assessment   | Summary of all cables                                         |
| Recommended Action   | Replace / Monitor / No action needed / Resubmit clearer image |

## Power Automate Integration

In your Power Automate flow:

1. Add an **HTTP** action
2. **Method:** `POST`
3. **URI:** `https://<your-ngrok-url>/detect_cables`
4. **Headers:** `Content-Type: application/json`
5. **Body:** Include the SharePoint sharing link as shown above

## Tech Stack

- **Python 3.12+**
- **FastAPI** — REST framework
- **Uvicorn** — ASGI server
- **Google Generative AI** — Gemini 2.0 Flash vision model
- **Requests** — HTTP client for SharePoint downloads
- **ngrok** — Public tunnel for Power Automate access
