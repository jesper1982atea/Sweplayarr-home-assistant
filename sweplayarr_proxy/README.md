# Sweplayarr proxy

Visa och hantera en befintlig Sweplayarr-installation i Home Assistants sidomeny.
Tillägget använder Ingress och ansluter till LXC:n över HTTPS med ett verifierat
certifikat. Inga nedladdningar, mediemappar eller Jellyfin-inställningar flyttas
till Home Assistant. Inga portar behöver öppnas.

Kräver Home Assistant OS och den Ingress-anpassade versionen av Sweplayarr.
Lägg till `https://github.com/jesper1982atea/Sweplayarr-home-assistant` under
Repositories i tilläggsbutiken och installera Sweplayarr proxy.
Se [dokumentationen](DOCS.md) för anslutningsinställningar.
