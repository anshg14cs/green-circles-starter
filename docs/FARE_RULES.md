# Fare/pass rules snapshot — 16 October 2026

`src/fares.py` evaluates rules without AI or runtime network access. Prices are
integer pence. `FareResult` distinguishes a verified rule/amount, free travel,
discounts, missing add-ons and unknown prices. These are not provider quotes or
proof that an individual meets registration/eligibility criteria.

## Verified sources

- [TfGM older person's pass](https://tfgm.com/tickets-and-passes/discounted-and-free-travel/travel-pass-for-older-people):
  GM bus travel is free at any time; the optional annual £10 product covers off-peak
  GM tram/train travel. It is never assumed to be present.
- [GMCA March 2026 change](https://www.greatermanchester-ca.gov.uk/what-we-do/ageing/our-latest-ageing-news/ageing-news-2026/):
  unrestricted GM bus travel for older/disabled concessionary passholders from 1 March.
- [TfGM disabled passes](https://tfgm.com/tickets-and-passes/discounted-and-free-travel/disabled-people/travel-pass-for-disabled-people):
  standard disabled GM bus travel is unrestricted; tram/train concessions are off-peak.
  The Plus product has all-day GM bus/tram/train entitlement. Disabled Plus and Travel
  Plus identifiers share these benefits; the UI shows one combined Plus choice per
  service, not duplicate cards for the same entitlement.
- [TfGM Ring & Ride fares](https://tfgm.com/public-transport/ring-and-ride-minibuses):
  published passenger fares: Plus £1.10, older/standard disabled £1.60, vouchers £2.10.
  These are not generic fares for every community minibus. The existing fictional
  minibus is explicitly tagged as a demonstration of these rules, not a real provider.
- [TfGM Ring & Ride FAQ](https://tfgm.com/public-transport/ring-and-ride-minibuses/faqs):
  different weekday fares before 09:30; no exact early price is stored or invented.
- [Senior Railcard — National Rail](https://www.nationalrail.co.uk/tickets-railcards-and-offers/ticket-types/promotions/senior-railcard/):
  a discounted rail ticket, never free travel. No base ticket price is available, so
  the prototype does not quote an amount or apply railcard discounts to other modes.
- [England/Wales bank holidays — GOV.UK](https://www.gov.uk/bank-holidays):
  local snapshot for 2026 and 2027, including substitute dates.

## Evaluation and limits

Route metadata explicitly identifies the fare service and whether its scope is
Greater Manchester. Unknown/out-of-area routes receive an unverified result rather
than a free-travel promise. Modes come from all journey legs, not just the first.
A bus+tram journey cannot inherit free bus-only entitlement for its tram leg.

Aware timestamps convert to Europe/London; naive timestamps mean local journey
time. Tram/train off-peak eligibility is evaluated at departure: at/after 09:30
Monday–Friday or all day on weekends and England/Wales public holidays. Unknown
holiday years do not silently count as ordinary weekdays in early-morning checks.
The snapshot does not model historic pre-March-2026 trial rules. Ring & Ride is not
quoted for public holidays or years outside the stored calendar. This is not a
full service-hours, seat-availability or real-time ticket-validity checker.

Bus rules apply to the GM prototype scope. They do not extend the all-day benefit
across England. Senior Railcard validity outside GM, individual eligibility,
pass expiry verification and ticket-specific restrictions require provider data.
The add-on control is the user's declaration that a valid yearly add-on is held.

The booking stores only route/date/time, selected pass, add-on flag, fare result,
saved accessibility preferences and `ready_not_sent` status. No name or contact
information is collected; no account, payment or provider booking is implemented.
