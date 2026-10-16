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
        const request = () => {
            retry.disabled = true;
            status.textContent = 'Finding your current location… Please choose Allow if your browser asks.';
            const fail = (message) => {
                // The styled Streamlit info box displays this error once.
                status.textContent = '';
                retry.disabled = false;
                setTriggerValue('event', {type: 'location_error', message});
            };
            if (!window.isSecureContext || !navigator.geolocation) {
                fail('Your browser cannot find your location here. Use a secure connection, or enter your starting place below.');
                return;
            }
            navigator.geolocation.getCurrentPosition(
                ({coords}) => {
                    status.textContent = '✓ Current location found';
                    retry.disabled = false;
                    setTriggerValue('event', {type: 'location', latitude: coords.latitude,
                        longitude: coords.longitude, accuracy: coords.accuracy});
                },
                (error) => fail(error.code === 1
                    ? 'Location permission was not allowed. You can allow location in your browser settings and try again, or enter your starting place below.'
                    : 'We could not find your location. Please try again, or enter your starting place below.'),
                {enableHighAccuracy: false, timeout: 12000, maximumAge: 60000}
            );
        };
        const retry = button('Try location again', request);
        if (!root.locationRequested) {
            root.locationRequested = true;
            request();
        }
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
