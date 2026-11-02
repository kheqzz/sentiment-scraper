# Taste

- Web UI scraping should always run Chromium in headless mode (no headed-browser toggle), since a browser window cannot be embedded in or popped up from the web page; headless runs should also not load or show the anti-captcha extension. Confidence: 0.98
- Web UI should accept uploaded files (e.g., extension zips) instead of requiring server-side filesystem paths for resources like the anti-captcha extension, and uploaded resources should be session-only (deleted/not valid after the request or page refresh). Confidence: 0.8
- Web UI scrape results should persist in a downloadable list of previous result files instead of disappearing on re-scrape, so users can download all generated files. Confidence: 0.85
