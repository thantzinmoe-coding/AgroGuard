---
title: AgroGuard Backend
emoji: 🌱
colorFrom: green
colorTo: emerald
sdk: docker
app_port: 7860
pinned: false
---

# AgroGuard Combined Backend (FastAPI + ONNX Runtime)

Optional Hugging Face Spaces Docker metadata template (`sdk: docker`, `app_port: 7860`).

> **Note:** Hugging Face Docker Spaces requires a paid plan. The active production guide in [`docs/DEPLOY_OPTION_1B.md`](../docs/DEPLOY_OPTION_1B.md) uses **Railway** (reading `railway.toml` and `Dockerfile`, where `PORT` defaults to `8080`) paired with **Netlify** or **Cloudflare Pages**. If deploying to a paid Docker Space on Hugging Face, copy this file to `README.md` on the Space repo (`Dockerfile` honors the `PORT=7860` environment variable injected by Hugging Face Spaces).
