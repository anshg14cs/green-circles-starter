# Station-first origins

`data/stations.json` is a small, local subset of the official DfT NaPTAN access-node
CSV for Greater Manchester, retrieved on 16 October 2026:
https://naptan.api.dft.gov.uk/v1/access-nodes?dataFormat=csv&atcoAreaCodes=180

The bundled points are Stockport Interchange (1800STIN001), Stockport railway
station/main entrance (1800STKP0), and Manchester Piccadilly/entrance
(1800MNCRPIC0). Display names are canonical app labels; original NaPTAN identifiers
are retained for provenance. These are actual mapped points, not invented demo
coordinates. The small list is not a complete network directory. Each station is
represented by one point, not a surveyed boundary or every entrance/platform.

`src/stations.py` calculates Haversine great-circle distances in metres using a
6,371,000m Earth radius. No AI, paid mapping API or reverse geocoding is used.
`AUTO_ORIGIN_RADIUS_METRES` defaults to **150m** and can be changed in that module.

Automatic matching requires distance to the nearest known point plus the browser's
reported accuracy radius to be at most 150m. Poor/missing accuracy therefore asks
for confirmation even if the reported point is close. This is a conservative
heuristic, not proof that a person is inside a station or at a particular platform.
No map or walking accessibility is inferred from straight-line distance.

Outside that threshold, **Nearest station** / **Start from here?** lets the user
confirm the supported station or choose another. Denied/failed location shows the
existing retry control plus large **Choose your station** buttons, never an address
field. Unknown or invalid coordinates also lead to station selection.

## Browser location and troubleshooting

Location is requested only after tapping **Use my current location**, never on
component mount. Requests use `enableHighAccuracy: true`, `timeout: 20000` and
`maximumAge: 0`. Failed requests leave **Try location again** available; there is
no automatic retry or relaxation of the station-matching threshold.

Before requesting, the component checks the secure context and geolocation support.
Where supported, it queries the geolocation permission: `denied` shows recovery
instructions without invoking geolocation, while `granted` and `prompt` proceed.
An absent or throwing Permissions API falls back to the normal browser request.
Each tap checks permission again, so changing browser settings permits a retry.

Errors distinguish `insecure_context`, `unsupported`, `permission_denied`,
`position_unavailable`, `timeout`, `request_failed` and unknown failures. Python
stores `type`, `reason`, `secureContext`, `permission` and `code` in
`st.session_state.location_diagnostics`. This diagnostic record contains no precise
coordinates; technical exception text is neither displayed nor logged.

To check in Chrome, launch `streamlit run app.py` and open `http://localhost:8501`
(or the displayed local port). No permission prompt should appear until **Use my
current location** is pressed. Allow location in Chrome and in the operating
system. Accurate coordinates near a supported station should choose it; more
distant or imprecise results still require confirmation. Chrome DevTools Sensors
can supply the coordinates in `data/stations.json` to exercise this deterministically.
To check denial, block location in the site's settings and tap the button: the
specific permission message and station buttons should appear. Restore permission
and tap **Try location again** to retry. Remote deployments require HTTPS;
ordinary HTTP over a LAN address is not equivalent to trusted localhost.

Browser coordinates and accuracy remain in session state. A chosen station stores
`origin_station_id`, `origin_source` (`automatic`, `confirmed` or `manual`) and the
canonical station name in `origin`. The existing `TravelRequest.origin` receives
that name and carries it to Directions and booking. Manual selection does not
fabricate coordinates or claim that live location was found.

The success state shows **Your starting point**, the station name and **Location
found** for automatic matches, or **Starting point selected** for confirmed/manual
choices. Origin names do not trigger live routing or change fare rules. Preferences rank
the separate fictional route catalogue.
