# Live weather and traffic views

Weather and traffic replies now offer a live-provider view alongside the generated summary image. Opening a view explicitly initiates requests to external providers. Images are not automatically sent to an AI model.

## Radar

- RainViewer public Weather Maps API supplies the latest past radar frame, not a forecast or satellite cloud photograph.
- Refresh runs every five minutes while expanded and the document is visible. Closing the view stops requests.
- The displayed Bangkok-time timestamp is frame generation time, not the observation time of every radar in the composite.
- Frames older than 30 minutes are marked stale. Failed requests do not display a replacement synthetic image.
- Coverage mask distinguishes unavailable areas. A transparent radar layer alone is not proof of no rain.
- OpenStreetMap supplies the geographic base. Required provider attributions remain visible.
- This public RainViewer service is intended for personal/educational/small community use and has no availability guarantee. Review provider terms before commercial deployment.

## Traffic

Set `NEXT_PUBLIC_LONGDO_MAP_KEY` in the frontend build environment to a **public browser SDK key** provisioned for this app's origin, then rebuild. Do not copy a private server credential into this variable. Public frontend keys are visible to users and must be restricted at the provider.

The sandboxed view uses Longdo's documented TRAFFIC layer and event/camera overlays. Without a key, it shows an explicit unavailable state and a link to the original traffic map. SDK initialization does not verify that every traffic tile or camera image is current; inspect provider timestamps. Origin restrictions may require running the UI at an allowed HTTP origin rather than an opaque desktop/file origin.

Coordinates come from weather tool evidence where available. Otherwise the view explicitly labels Bangkok as the default area, not the user's actual location. Traffic route/geocoding and guaranteed camera availability are not implemented here.

Sources:
- https://www.rainviewer.com/api/weather-maps-api.html
- https://www.rainviewer.com/api.html
- https://api.longdo.com/map/doc/demo/basic/02-traffic.en.php
