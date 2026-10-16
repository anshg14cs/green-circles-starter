export default function(component) {
    const {parentElement: root, data, setTriggerValue} = component;
    const container = root.querySelector('.control');
    const status = root.querySelector('[role="status"]');
    container.replaceChildren();
    const button = (label, action, className = '') => {
        const element = document.createElement('button');
        element.type = 'button';
        element.textContent = label;
        element.className = className;
        element.onclick = action;
        container.appendChild(element);
        return element;
    };

    const microphoneIcon = (slashed = false) => {
        const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        icon.setAttribute('viewBox', '0 0 24 24');
        icon.setAttribute('fill', 'none');
        icon.setAttribute('stroke', 'currentColor');
        icon.setAttribute('stroke-width', '2');
        icon.setAttribute('stroke-linecap', 'round');
        icon.setAttribute('stroke-linejoin', 'round');
        icon.innerHTML = '<rect x="9" y="2" width="6" height="12" rx="3" />' +
            '<path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8" />';
        icon.setAttribute('aria-hidden', 'true');
        if (slashed) {
            const slash = document.createElementNS('http://www.w3.org/2000/svg', 'path');
            slash.setAttribute('d', 'M3 3l18 18');
            icon.appendChild(slash);
        }
        return icon;
    };

    if (data.kind === 'location') {
        const state = root.locationState ??= {pending: false, failed: false};
        const request = async () => {
            if (state.pending) return;
            state.pending = true;
            root.paintLocation();
            let permission = 'unknown';
            const diagnostics = () => ({secureContext: window.isSecureContext, permission});
            const fail = (reason, message, code = null) => {
                state.pending = false;
                state.failed = true;
                root.paintLocation();
                // Show the explanation once, in the styled Python fallback UI.
                if (root.isConnected) setTriggerValue('event', {
                    type: 'location_error', reason, message, code, ...diagnostics()
                });
            };
            if (!window.isSecureContext) {
                fail('insecure_context', 'Location cannot be used from this web address. Open Stockport Go using a secure connection and try again.');
                return;
            }
            if (!navigator.geolocation) {
                fail('unsupported', 'This browser cannot find your location. Please choose your station below.');
                return;
            }
            // Some browsers do not support this query. Geolocation still works without it.
            try {
                if (navigator.permissions?.query) {
                    permission = (await navigator.permissions.query({name: 'geolocation'})).state;
                }
            } catch (_) { /* Fall back to the browser's normal permission request. */ }
            if (!root.isConnected) { state.pending = false; return; }
            if (permission === 'denied') {
                fail('permission_denied', 'Location is turned off for Stockport Go. Allow location in your browser settings, then tap Try location again.');
                return;
            }
            try {
                navigator.geolocation.getCurrentPosition(
                    ({coords}) => {
                        state.pending = false;
                        root.paintLocation();
                        if (root.isConnected) setTriggerValue('event', {
                            type: 'location', latitude: coords.latitude,
                            longitude: coords.longitude, accuracy: coords.accuracy,
                            ...diagnostics()
                        });
                    },
                    (error) => {
                        const failures = {
                            1: ['permission_denied', 'Location is not allowed. Please allow location in your browser settings and try again.'],
                            2: ['position_unavailable', "We can't find your location right now. Please move somewhere with a better signal and try again."],
                            3: ['timeout', 'Finding your location is taking too long. Please try again.']
                        };
                        const [reason, message] = failures[error.code] ??
                            ['unknown', 'We could not find your location. Please try again, or choose your station below.'];
                        fail(reason, message, error.code);
                    },
                    {enableHighAccuracy: true, timeout: 20000, maximumAge: 0}
                );
            } catch (_) {
                fail('request_failed', 'We could not find your location. Please try again, or choose your station below.');
            }
        };
        const retry = button('Use my current location', request);
        root.paintLocation = () => {
            retry.disabled = state.pending;
            retry.textContent = state.failed || data.retry ? 'Try location again' : 'Use my current location';
            status.textContent = state.pending
                ? 'Finding your current location… Please choose Allow if your browser asks.' : '';
        };
        root.paintLocation();
        // Deliberately no request on mount: permission follows an explicit tap.
        return;
    }

    if (data.kind === 'destination') {
        let recognition;
        let timeout;
        let heard = false;
        const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const mic = button('Tap to speak', () => {
            if (!Recognition) return;
            try {
                recognition = new Recognition();
                recognition.lang = 'en-GB';
                recognition.continuous = false;
                recognition.interimResults = false;
                heard = false;
                mic.disabled = true;
                status.textContent = 'Listening… Tell us where you want to go.';
                recognition.onresult = (event) => {
                    const text = event.results[0][0].transcript.trim();
                    if (text) {
                        heard = true;
                        status.textContent = 'You said: ' + text;
                        setTriggerValue('event', {type: 'destination', text});
                    }
                };
                recognition.onerror = (event) => {
                    heard = true;
                    status.textContent = ['not-allowed', 'service-not-allowed', 'audio-capture'].includes(event.error)
                        ? 'We cannot use your microphone. Check microphone permission, or choose a place or type below.'
                        : 'We could not hear a destination. Tap to try again, choose a place, or type below.';
                };
                recognition.onend = () => {
                    clearTimeout(timeout);
                    mic.disabled = false;
                    if (!heard) status.textContent = 'No destination heard. Tap to try again, choose a place, or type below.';
                };
                recognition.start();
                timeout = setTimeout(() => recognition.stop(), 15000);
            } catch (_) {
                mic.disabled = false;
                status.textContent = 'Speech input could not start. Please try again or type below.';
            }
        }, 'microphone');
        mic.prepend(microphoneIcon());
        if (!Recognition) {
            mic.disabled = true;
            status.textContent = 'Speech input is not supported in this browser. Choose a place or type below.';
        } else {
            status.textContent = 'Tell us where you want to go.';
        }
        return () => {
            clearTimeout(timeout);
            if (recognition) { recognition.onend = null; recognition.abort(); }
        };
    }

    if (data.kind === 'directions') {
        const supported = 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;
        // The stable component instance keeps this setting across journey steps.
        const state = root.voiceGuidance ??= {enabled: false, lastInstruction: null};
        let active = true;
        let currentUtterance = null;
        const paint = () => {
            toggle.className = 'voice-toggle ' + (state.enabled ? 'voice-on' : 'voice-off');
            toggle.setAttribute('aria-pressed', String(state.enabled));
            const label = document.createElement('span');
            label.textContent = state.enabled ? 'Voice guidance on' : 'Voice guidance off';
            toggle.replaceChildren(microphoneIcon(!state.enabled), label);
        };
        const failed = () => {
            if (!active || !state.enabled) return;
            state.enabled = false;
            paint();
            status.textContent = 'We could not read aloud. Please use the written directions or tap to try again.';
        };
        const speak = () => {
            currentUtterance = null;
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(data.current);
            utterance.lang = 'en-GB';
            utterance.rate = 0.85;
            utterance.onerror = () => {
                if (currentUtterance === utterance) failed();
            };
            currentUtterance = utterance;
            state.lastInstruction = data.current;
            try { window.speechSynthesis.speak(utterance); }
            catch (_) { failed(); }
        };
        const toggle = button('', () => {
            state.enabled = !state.enabled;
            paint();
            status.textContent = '';
            if (state.enabled) speak();
            else {
                currentUtterance = null;
                window.speechSynthesis.cancel();
            }
        });
        paint();
        if (!supported) {
            state.enabled = false;
            paint();
            toggle.disabled = true;
            status.textContent = 'Reading aloud is not supported in this browser. Please use the written directions.';
        } else if (state.enabled && state.lastInstruction !== data.current) {
            speak();
        }
        return () => {
            active = false;
            if (supported) window.speechSynthesis.cancel();
        };
    }
}
