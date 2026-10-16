# Stockport Go demo

Run `.venv/bin/streamlit run app.py`. Use localhost on the demo computer,
 or serve over HTTPS when opening the app on another device. No new application
 dependencies or API keys are needed.

## Demo sequence

1. Open the app and allow browser location access. Near a supported station, wait for its name and **Location found**.
   Otherwise confirm the suggested station or choose another.
2. Tap **Tap to speak**, allow microphone access, and say “Stepping Hill Hospital”.
3. Check the large destination text and select **Yes, continue**.
4. Review **Directions**, then select **Start this journey**.
5. Tap the red **Voice guidance OFF** button to enable speech, then select **Next**.
   Each new step is read while enabled. Tap the blue **Voice guidance ON** button
   to stop speech and turn guidance off.
6. Continue to the last instruction. Use **Previous** or **Back to directions** to go back.

Travel needs remain available under **Your travel needs (optional)** before confirmation.
If speech fails, choose a popular place or expand **Prefer to type your destination?**.
If location fails, try location again or choose one of the large station buttons that appear. No street address is needed.
If permission was denied, change the browser's site permission before retrying.
Home is only a labelled demo shortcut, with no saved home address.

## Prototype booking demo

The ordinary bus still uses **Start this journey**, with no booking form.
To try a reservation-style service, choose **Try bookable minibus demo** at the
bottom of Directions, then **Book this journey**. The minibus reuses the fixed
example journey; it is not a real transport service.

Review the journey card, then select a travel pass. The page shows a simple fare
result automatically; no name, phone number or other personal details are collected.
The demo departure is tomorrow at 10:00 in Europe/London. Accessibility choices
remain attached to the request without being re-entered.

Choose an older person's pass to see **Your fare: £1.60**, or a Plus pass for
**Your fare: £1.10**. These are example Ring & Ride fares, not a live quote for a
real minibus. Unknown fares are explicitly marked for checking. See
[fare-rule sources and limits](FARE_RULES.md).

**Confirm booking** shows **Booking request ready** and explains that nothing has
been sent or reserved. **Start journey** enters the existing guidance. Back retains
the selected pass. The `BookingRequest` stays in `st.session_state.booking_request`
with status `ready_not_sent`; no provider API, payment or account is involved.

## Browser implementation and limits

`src/browser_controls.py` registers a native Streamlit v2 component; its JavaScript
lives in `src/browser_controls.js`. There is no iframe or extra runtime dependency.

- `navigator.geolocation.getCurrentPosition` requests permission and returns actual
  browser latitude, longitude and accuracy into session state. No default coordinates,
  mapping service or reverse geocoding are used. Device accuracy varies. A local
  NaPTAN subset matches coordinates to supported stations; see [origin matching](ORIGIN.md).
- `SpeechRecognition` / `webkitSpeechRecognition` recognises a short destination
  in English (UK). Browser support varies; Chrome is a suitable first demo target.
  Recognition may send audio to the browser vendor's online service and need internet.
- `speechSynthesis` reads the current instruction when the single voice toggle is
  enabled, and automatically reads each new step while enabled. The browser component
  retains the toggle setting across steps; leaving the journey stops speech.
  Voices and audio availability depend on the browser/device. Written instructions
  always remain available.

HTTPS (or localhost) and browser/operating-system permissions are needed for device
features. Restrictions in embedded hosting can block permissions. Unsupported input
and output features display recovery messages rather than crashing.

All route times, stops, accessibility and instructions remain fixed demonstration
information. They are not calculated from device coordinates or travel preferences.
Next/Previous are manual: there is no live stop detection, route optimisation,
vehicle tracking, real service number, fare, booking or disruption feed.

## Verification performed

- `.venv/bin/python -m pytest -q`: 52 tests passed, including fare scenarios A–F, boundary times, holidays,
  mixed modes, pass filtering, booking without personal details, station matching,
  accuracy/threshold handling, denied location and navigation.
- Compile checks passed; Streamlit launched on localhost port 8502.
- Headless Chrome: allowed location with browser-test coordinates; confirmed voice
  destination via an injected recognition result; timeline, all guidance steps,
  backward navigation and written fallbacks passed.
- Voice-toggle checks passed: one control, red OFF/blue ON, current-step speech,
  automatic reading on Next/Previous while ON, cancellation on OFF/navigation,
  no automatic reading while OFF, and OFF on reentering the journey. Speech calls
  were instrumented; audible speaker output was not verified.
- Chrome's real denied geolocation permission exposed the starting-place fallback.
- Simulated unsupported speech, microphone denial and denied location/retry passed.

Browser tests used emulated coordinates and speech events; these test values are
never part of the application. Hardware GPS, actual microphone transcription and
speaker playback still need the manual sequence above on the demo device.
