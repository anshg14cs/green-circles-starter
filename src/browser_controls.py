"""Browser-native location and voice controls; no API keys or extra packages."""

from pathlib import Path

from streamlit.components.v2 import component

_BROWSER_JS = Path(__file__).with_name("browser_controls.js").read_text()

browser_control = component(
    "stockport_browser_control",
    html='<div class="control"></div><p role="status" aria-live="polite"></p>',
    css="""
    :host { font-family: Arial, sans-serif; color: #102e52; }
    button { font: bold 24px Arial, sans-serif; min-height: 68px; width: 100%;
             border: 2px solid #174b80; border-radius: 16px; padding: 16px;
             background: white; color: #123c68; cursor: pointer; margin: 5px 0; }
    button:focus-visible { outline: 4px solid #ac5800; outline-offset: 3px; }
    button:disabled { cursor: default; opacity: .65; }
    .microphone { display: block; width: 210px; height: 190px; margin: 10px auto;
                  background: #1456a0; color: white; font-size: 28px; border-radius: 32px; }
    .microphone svg { display: block; width: 64px; height: 72px; margin: 0 auto 12px; }
    .voice-toggle { display: flex; flex-direction: column; align-items: center;
                    justify-content: center; gap: 12px; box-sizing: border-box;
                    width: 240px; max-width: 100%; height: 240px; margin: 10px auto;
                    border-radius: 32px; color: white; font-size: 28px; text-align: center; }
    .voice-toggle svg { width: 64px; height: 72px; flex-shrink: 0; }
    .voice-off { background: #b4232c; border-color: #b4232c; }
    .voice-on { background: #1456a0; border-color: #1456a0; }
    p { font-size: 21px; line-height: 1.5; margin: 10px 0; }
    """,
    js=_BROWSER_JS,
)
