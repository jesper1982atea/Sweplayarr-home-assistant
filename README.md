# Sweplayarr Home Assistant

An installable Home Assistant OS Ingress proxy for an existing Sweplayarr server.
This repository contains only the proxy add-on, not the Sweplayarr application,
media files, or account credentials.

## Install

1. Open **Settings > Add-ons > Add-on store** in Home Assistant OS.
2. Select **Repositories** from the top-right menu and add:
   `https://github.com/jesper1982atea/Sweplayarr-home-assistant`.
3. Install **Sweplayarr proxy**, configure your existing server's private IP,
   HTTPS port, web-interface login and verified certificate SHA-256, then start it.
4. Select **Open Web UI** and enable **Show in sidebar**.

Home Assistant builds the add-on locally for amd64 or aarch64. No external port
is exposed. Downloads and Jellyfin remain on your existing server.

The Sweplayarr backend must already support relative API URLs for Ingress; this
add-on does not install or upgrade that backend.

See [configuration and installation documentation](sweplayarr_proxy/DOCS.md).
