# Spoken travel intent

`src/ai_preferences.py` interprets a destination and four passenger preference flags.
It does not calculate routes, fares, eligibility, stops, accessibility facts or
bookings. Those remain in the existing deterministic modules and verified dataset.

## Optional OpenAI configuration

The existing OpenAI dependency is now pinned to the inspected/tested SDK version
`openai==3.31.0`. Install using `pip install -r requirements.txt`.

Set `OPENAI_API_KEY` in the server process environment to enable AI interpretation.
`OPENAI_MODEL` is optional and defaults to `gpt-4.1-mini`. The app does not read a
key from source code, UI or a file. `.env.example` contains blank/example settings;
copying that file alone does not export environment variables into Streamlit.

The SDK's `client.responses.create` sends only the spoken transcript and a small
public destination-name/alias list. It uses a strict JSON schema with exactly a
nullable destination plus four booleans, no tools, `store=False`, a 3-second network
timeout and no retries. Output types/fields are also validated locally. No GPS,
travel pass, phone number or passenger profile is sent by this interpreter.

References: [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)
and [GPT-4.1 mini](https://developers.openai.com/api/docs/models/gpt-4.1-mini).

## Offline behaviour and review

No key, missing SDK, API failure, timeout, refusal, malformed/incomplete output or
speech over 2,000 characters uses the deterministic parser instead. It recognises
obvious walking, changes, wheelchair and stairs/step-free phrases; common destination
aliases include Merseyway and Stockport station. It is intentionally limited rather
than claiming general natural-language understanding without the AI service.

Positive needs are added to saved preferences. Neither an absent phrase nor an AI
false value silently removes an existing accessibility need. Wheelchair use implies
step-free access. Known destination aliases and obvious positive needs are preserved
if an AI response misses them. The user always confirms the destination and may
change needs using **Review your travel needs** on the confirmation screen.

Example: “I want to go to Stepping Hill Hospital, but I can't walk very far and I
don't want to change buses” yields the hospital destination plus Less walking and
Fewer changes, which selects the Simple sample route. Less walking alone selects
Low-walking. “I struggle with stairs” saves step-free access and asks where to go,
rather than treating the sentence as a destination.

Typed destination entry and popular-place buttons do not invoke the AI parser.
Transcripts, keys and API errors are not logged by this module. With AI enabled,
spoken text is sent to OpenAI; browser recognition may separately use an online
service as before. No live paid API call was made during verification: SDK requests,
successes and errors were tested with a local mock transport.
