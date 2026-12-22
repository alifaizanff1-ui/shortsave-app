# Shortsave — Vercel frontend + separate backend

This package is deployment-ready code, **not an already deployed service**. It has two folders:

- `frontend/`: static site for Vercel.
- `backend/`: Python downloader web service, with a Dockerfile. Deploy to a service that runs Docker web services (Render is one example).

## 1. Upload to GitHub

Create a GitHub repository and upload all the files in this ZIP, keeping the `frontend` and `backend` folders. Keep the repository private if you prefer.

## 2. Deploy the backend

For example, in Render create a **Web Service** from the repository:

- Root directory: `backend`
- Runtime: Docker (the supplied Dockerfile is used)
- Environment variable `FRONTEND_ORIGIN`: temporarily set to `https://your-project.vercel.app`; replace it with your actual frontend origin after step 3. Use the exact origin with no path or trailing slash.
- The platform sets `PORT`; the app listens on `0.0.0.0`.

Deploy it and copy its HTTPS URL, for example `https://your-service.onrender.com`. Visiting `/health` should show `Shortsave backend is running.` Availability, pricing, file storage, bandwidth and service sleep behavior depend on your host and plan.

## 3. Configure and deploy frontend on Vercel

1. In `frontend/config.js`, replace the example with your actual backend URL, e.g. `window.SHORTSAVE_API_BASE = 'https://your-service.onrender.com';` Commit and push the change.
2. Import the repository into Vercel. Set **Root Directory** to `frontend`, select **Other** as framework if needed, and deploy it as a static site. No build command is required.
3. Copy the exact Vercel URL, for example `https://your-project.vercel.app`.
4. Set the backend environment variable `FRONTEND_ORIGIN` to that exact origin and redeploy/restart the backend. The frontend and backend both use HTTPS. If you use a custom domain, update `FRONTEND_ORIGIN` to match it.
5. Test a video that you have permission to download. The first request can be slow if the backend host puts idle services to sleep.

Vercel preview deployments have different origins; the backend deliberately allows only the configured production origin. If the backend URL changes, update `frontend/config.js` and redeploy Vercel.

## Important limits and safety

- YouTube can restrict or block requests from hosted servers. Private, age-restricted or unavailable videos can fail. This code does not bypass restrictions, and deployment does not guarantee YouTube downloads will work. Keep `yt-dlp` updated by rebuilding the backend image.
- The app tries combined audio/video MP4 first and falls back to another combined format. The limit is 200 MB; files are stored temporarily on the backend. The browser currently buffers the response in memory, so large videos may be problematic on mobile devices.
- CORS restricts browser access to the configured origin; **it is not authentication** and does not stop direct API requests. Before opening the backend to the public, add host-level authentication, per-client rate limiting, request/egress quotas, monitoring, abuse controls, and suitable terms. In-memory concurrent download limits reset on restart and are per instance, not distributed. Video download can be bandwidth- and storage-intensive. Some hosts enforce additional request or execution time limits.
- Download only content you own or have permission to save, and comply with applicable rules and laws. The app is not affiliated with YouTube.

## Local development

Run `python -m pip install -r backend/requirements.txt`. Start frontend with `python -m http.server 8080 --directory frontend`. In another terminal, set `FRONTEND_ORIGIN=http://localhost:8080` and `PORT=8000`, and run `python backend/app.py`. Temporarily set `SHORTSAVE_API_BASE` in `frontend/config.js` to `http://localhost:8000`, then open `http://localhost:8080`.
