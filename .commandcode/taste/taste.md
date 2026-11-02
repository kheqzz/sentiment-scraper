# Taste

- Web UI scraping should run Chromium in headless mode for VPS/no-display environments, without loading or showing the anti-captcha extension in that mode. Confidence: 0.9
- Web UI should accept uploaded files (e.g., extension zips) instead of requiring server-side filesystem paths for resources like the anti-captcha extension, and uploaded resources should be session-only (deleted/not valid after the request or page refresh). Confidence: 0.8
