# Installation

Detta är ett proxytillägg för **Home Assistant OS**, inte en HACS-integration.
Sweplayarr fortsätter köra på befintlig LXC. Kön, prenumerationerna, lagringsvalet,
TV4-token och Jellyfin hanteras i samma webbgränssnitt via Home Assistant.
Tillägget ändrar inga monteringar eller filer på mediedisken.

## Installera via GitHub-länk

1. Öppna **Inställningar > Tillägg > Tilläggsbutik** i Home Assistant OS.
2. Välj **Repositories** i menyn uppe till höger och lägg till:
   `https://github.com/jesper1982atea/Sweplayarr-home-assistant`.
3. Installera **Sweplayarr proxy** från det nya repositoryt.
   Home Assistant bygger bilden på enheten; internet behövs för basbilden.
4. Konfigurera enligt nedan, spara och starta tillägget.
5. Välj **Öppna webbgränssnitt** och aktivera **Visa i sidomenyn**.

Repositoryt för tillägget är publikt och behöver ingen GitHub-inloggning.
Det innehåller endast proxyn; själva Sweplayarr-installationen är separat.
Lägg aldrig en GitHub-token i repository-URL:en.

## Uppdatera Sweplayarr först

Backendens `templates/index.html` måste innehålla funktionen `apiUrl`, som låter
API-anrop följa Home Assistants dynamiska Ingress-sökväg. Äldre versioner anropar
Home Assistants `/api/` i stället för Sweplayarr och fungerar därför inte.
Uppdatera Sweplayarr på LXC:n med denna version och starta om tjänsten när kön är
tom. Tillägget distribuerar eller uppdaterar inte LXC:n automatiskt.

## Konfiguration

| Inställning | Innehåll |
| --- | --- |
| `server_ip` | Din befintliga LXC-adress. Endast privat IPv4 inom `10/8`, `172.16/12` eller `192.168/16` accepteras. |
| `server_port` | Sweplayarrs HTTPS-port, normalt `443`. HTTP stöds inte. |
| `username` | Användarnamnet för Sweplayarrs webbgränssnitt, **inte TV4-kontot**. |
| `password` | Lösenordet för Sweplayarrs webbgränssnitt, **inte TV4-kontot**. |
| `certificate_sha256` | SHA-256 för LXC:ns befintliga HTTPS-certifikat, med eller utan kolon. |

Läs fingeravtrycket direkt på betrodd Proxmox/LXC-terminal. Ersätt `123` med
ditt container-ID:

```bash
pct exec 123 -- openssl x509 -in /etc/svt-web/server.crt -noout -fingerprint -sha256
```

Kopiera bara hexvärdet efter `=`. Proxyn kontrollerar exakt detta certifikat
**innan** webblösenord eller API-innehåll skickas. Självsignerade certifikat stöds
genom denna pinning, utan att lita på ett godtyckligt självsignerat certifikat.
När certifikatet byts måste du verifiera och uppdatera fingeravtrycket igen.

Home Assistant-värden måste kunna nå LXC:n och tillhöra det LAN som LXC:ns Nginx
tillåter. Ingress fungerar även när Home Assistant nås på distans, förutsatt att
Home Assistant själv har säker fjärråtkomst. Använd HTTPS när du når Home
Assistant och skickar token eller andra hemligheter.

## Behörigheter och hemligheter

Ingen direkt värdport exponeras; endast Supervisor på `172.30.32.2` accepteras.
Home Assistant sköter Ingress-inloggningen. Tillägget använder en gemensam
Sweplayarr-webbinloggning för backend, sparad i Home Assistants tilläggsinställningar.
Den kan ingå i Home Assistant-säkerhetskopior; skydda dem. Den är inte en
TV4-inloggning. Sweplayarrs befintliga CSRF-kontroller behålls.

Sidomenyn visas för administratörer. Detta är inte en separat behörighetskontroll
för backend: alla användare som Home Assistant ger tillgång till Ingress får
samma Sweplayarr-behörigheter via det gemensamma kontot. Dela inte åtkomst med
användare som inte ska kunna hantera tjänsten.

Home Assistant-kakor, användaruppgifter och klientens Authorization-header skickas
inte vidare till LXC:n. Ingress-URL:er och request-innehåll loggas inte av proxyn.
Den sparar inte TV4-inloggningsuppgifter eller token på disk; token som du sparar
i Sweplayarr fortsätter lagras av Sweplayarr på LXC:n.

## Felsökning och begränsningar

- **Konfigurationsfel vid start:** loggen anger fältnamnet, utan att visa värdet.
  `server_ip` ska vara enbart IP-adress (ingen `https://`), `server_port` ett
  heltal (normalt `443`) och fingeravtrycket enbart hexvärdet efter `=`.
  Fyll i webbinloggningen i Home Assistant; skicka den inte i chatten.
- **Certifikatet matchar inte:** verifiera på LXC:n; acceptera inte ett okänt
  fingeravtryck från nätverket.
- **Webbinloggningen avvisas:** kontrollera Sweplayarr-användarnamn/lösenord.
- **Servern kan inte nås:** kontrollera LAN-adress, port, brandvägg och LXC-tjänst.
- **Sidan laddar men data saknas:** uppdatera backendens Ingress-anpassade mall.
- **Tillägget saknas i butiken:** kontrollera repository-URL:en och välj
  **Sök efter uppdateringar** i tilläggsbutiken. Kontrollera Supervisor-loggen
  om hämtningen misslyckas.

Detta är en proxy för hantering, inte en Home Assistant-sensorintegration eller
videospelare. Jellyfin och SVT-strömningslänkar fortsätter använda sina befintliga
adresser. Proxyn gör inte den blockerade automatiska TV4-inloggningen på LXC:n
tillgänglig och kringgår inte DRM eller verifieringsutmaningar.
