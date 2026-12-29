# KaamCall verification

## Judge demo checks · 29 December 2026

The updated entry screen ran locally in both hosted guest and loopback configurations. Chromium opened Meera and Arjun in separate tabs, verified that Arjun could see Meera’s request and checked that a different browser context on the hosted configuration could not. Run `python -m tests.demo_roles` to repeat this check.

| Check | Result |
| --- | --- |
| Offline suites | 19 existing suites passed, plus the new demo browser test. Schedule and assistant recovery checks also passed. |
| Live Sarvam transcripts | 254/254 including 121 draft and confirmation pairs and 55 negotiation turns |
| Account API | 66/66 |
| Speech and language matrix | 87/88 initially. Marathi passed all eight checks on rerun. |
| Public browser audio on the existing deployment | 10/11 initially. Tamil repeated its readback and passed on retry. |
| Short commands after switching languages | 21/22 in each of two runs, including harness retries. Gujarati confirmation failed in the first run and Tamil cancellation failed in the second. |
| Phone and document checks | Local lifecycle and feedback rehearsals passed. PDF, PNG and JPEG extraction returned the expected fields. |

The public Twilio number was configured for POST to the expected HTTPS endpoint. A synthetic signed stream received an audio greeting and a response to spoken onboarding details. An unsigned request returned 403. No carrier call was placed.

In the initial Marathi sample both transcripts misheard a tap repair and the draft described a drain. A new local regression check covers that phrase and requires clarification. The speech round-trip amount test checks the price and detected language only. Some translated service descriptions changed. Review the task and amount before confirming, and repeat unclear short commands in a full sentence.

## Previous check · 28 December 2026

[Conversation and booking responses](dec28.csv) include both initial attempts and reruns. All requests used fictional details.

| Check | Result |
| --- | --- |
| Public browser voice bookings | 11 of 11 in one run, including the task, location, schedule and exact budget |
| Individual language checks | 88 of 88 |
| Cross-language conversations | 254 checks passed across runs, including 121 draft and confirmation language pairs |
| Account questions | 66 of 66 on the second run |
| Local regression suites | 19 of 19 |
| Job cards | PDF, PNG and JPEG returned the expected four fields. A separate public PDF upload left the job list empty. |

The initial account run returned HTTP 503 for one Marathi question about money on hold. The first Malayalam conversation stopped after acceptance due to an upstream error. The complete Malayalam conversation passed on retry. The CSV includes both interrupted attempts. The 254 count uses the full Malayalam rerun in place of its incomplete first run.

The public English and Hindi videos played at 390 and 1440 pixel viewport widths with both caption tracks available. A signed synthetic request received audio on the new destination. No carrier call or SMS was sent. Automated checks cannot establish accuracy for all accents or background noise.

## Separate deployment and multilingual follow-up

The [Sarvam application](https://sarvam.3-108-105-224.sslip.io/) has its own HTTPS hostname, inbound number, Verify service, app secret, Linux user, browser storage keys and database. The two services currently share EC2, Caddy and the Twilio parent account. Each database directory is private to its own service user. Neither service user could read the other database. The old site and phone route are active.

| Test | Outcome | Scope |
| --- | --- | --- |
| [Conversation transcripts](cross-language.csv) | 254 passed | 121 ordered combinations of draft language and confirmation language, 55 negotiation turns, one explicit reconfirmation and 77 account checks |
| [Dashboard API](account-api.csv) | 66 passed | Six authenticated ASGI requests per language, checked against known records with no writes or action proposals |
| [Synthesized short commands](switch-audio.csv) | 20 first attempts and 2 repeats | 11 approvals and 11 cancellations after a different previous language. English and Tamil cancellation needed a repeat. The test harness supplied the repeat. |

The 121 combinations reuse one parsed draft per source language, then fork it for 11 confirmation languages. These are transcript tests. The CSV records the original readback and the internal English confirmation. The remaining turns include translated responses. Tests check numeric values and record changes. They do not certify the naturalness or meaning of every translated word.

Each provider quoted ₹750 on a ₹500 job. The customer countered at ₹625 and the provider accepted. One Marathi acceptance needed a second confirmation in Odia. Work on hold left ₹375 from an older completed job. Releasing the hold brought lifetime earnings to ₹1,000 and current month earnings to ₹625. Two ratings of 4 and 5 produced 4.5. For the separate API test, both jobs were in the current month and a different customer had ₹815 on hold.

During development the model sometimes copied ₹500 instead of the spoken ₹750. One synthetic follow-up booked at ₹500. Explicit currency amounts now override a conflicting proposed counteroffer. A conflicting acceptance cannot book at the wrong stated amount. A short yes without a pending proposal triggers review. Translation falls back to the English response when numeric values change.

A signed synthetic inbound request on the new hostname returned a media stream and 4,000 bytes of greeting audio. Both the old destination number and an unsigned request received HTTP 403 there. The public guest API kept competing ₹750 and ₹675 bids private, relayed a ₹625 counter to both providers, rejected a stale acceptance and allowed the customer to cancel. No public test used a real phone call or sent an SMS.

Run the live checks separately with a configured Sarvam key using python -m tests.cross_language, python -m tests.account_api and python -m tests.switch_audio. The first two use disposable databases and the last synthesizes and transcribes audio.

### Hosted audio after separation

The [35 public browser voice attempts](hosted-replays.json) include every run after the split, including development failures. **28 passed, 7 failed.** The most recent attempt for each language passed. These were repeated synthetic samples across successive releases. The 11 languages did not all pass together on the first run.

Two bookings had correct fields but a reply in the wrong script. Short commands now preserve the conversation language. Two Punjabi attempts needed clarification and the original two-turn harness stopped. One Punjabi run saved a bath instead of a fan repair. The harness cancelled that job. A new guard asks again if a fan or door mentioned in either transcript is missing in the draft. Both recognizers can still make the same mistake. Two further runs stopped before approval because the test did not recognize the Punjabi loanword ਫੈਨ. The test now recognizes both ਫੈਨ and ਪੱਖਾ. Both final Punjabi runs passed, including a repeated readback confirmed in English.

The test verifies text, audio delivery, script, job type, city, schedule, price and booking state. It does not independently listen to or assess every synthesized word. All public bookings were guest tests with cleanup. The 19 non-dialing suites passed across runs, including a separate successful smoke test after handling a missing secondary transcription endpoint.

## Earlier baseline

The 99 conversation cases combine **88 isolated checks on EC2** with **11 full browser voice bookings over public HTTPS and WSS**. All inputs are synthetic. The [CSV](responses.csv) contains the prompts, returned text, timings, and booking fields. An additional [11 typed requests](typed.json) check the dashboard separately.

| Language | EC2 cases | Public audio | Saved task | City | When | Budget | Elapsed |
| --- | ---: | --- | --- | --- | --- | ---: | ---: |
| English | 8/8 | Pass | clean my kitchen | Mumbai | Monday 9 a.m. | ₹900 | 8.35 s |
| Hindi | 8/8 | Pass | Get the fan fixed | Jaipur | tomorrow 10 AM | ₹600 | 11.16 s |
| Bengali | 8/8 | Pass | House cleaning | Kolkata | Friday 9 AM | ₹800 | 12.18 s |
| Gujarati | 8/8 | Pass | get the door fixed | Ahmedabad | tomorrow 10 AM | ₹700 | 13.02 s |
| Kannada | 8/8 | Pass | house cleaning | Bangalore | Tomorrow 9 AM | ₹800 | 13.05 s |
| Malayalam | 8/8 | Pass | The fan needs to be repaired | Kochi | tomorrow 10 AM | ₹600 | 14.1 s |
| Marathi | 8/8 | Pass | paint the house | Pune | tomorrow 9 AM | ₹3000 | 11.85 s |
| Odia | 8/8 | Pass | clean the house | Bhubaneswar | Tomorrow 9 AM | ₹800 | 13.17 s |
| Punjabi | 8/8 | Pass | Get the fan fixed | Amritsar | tomorrow 10 AM | ₹600 | 12.56 s |
| Tamil | 8/8 | Pass | Clean the house | Chennai | Tomorrow 9 AM | ₹900 | 12.09 s |
| Telugu | 8/8 | Pass | The door needs to be repaired | Hyderabad | tomorrow 10 AM | ₹700 | 12.32 s |

The elapsed times include login, generation of synthetic caller speech, the greeting, two voice turns, booking inspection, cancellation and sign-out. They do not measure single-turn latency.

## What was checked

Each language had the same eight EC2 scenarios. The tests used live Sarvam services and temporary accounts. The audio draft and dictation used synthesized 8 kHz phone audio. The remaining six checks injected native text at the conversation layer. They exercised translations, replies and state changes without dialing.

| Scenario | Passed | Median duration |
| --- | ---: | ---: |
| audio draft | 11/11 | 4.08 s |
| price correction | 11/11 | 1.36 s |
| confirm | 11/11 | 0.61 s |
| cancel | 11/11 | 0.57 s |
| accept | 11/11 | 1.36 s |
| counter | 11/11 | 1.37 s |
| question | 11/11 | 1.38 s |
| dictation | 11/11 | 0.29 s |

The public runs used fresh guest accounts. Each sent audio for a distinct service request and a confirmation, checked WAV output and reply script, inspected the stored request, and cancelled it. Browser QA also checked separate guest rooms and a ₹850 job through acceptance, completion and earnings on desktop and mobile-sized Chromium pages.

## Findings and limits

The initial EC2 run passed 52 of 88 checks. Failures included lost price corrections, missing service details, short confirmations and API throttling. We changed extraction, kept explicit rupee corrections, handled short native commands and added retries. The checks were then repeated.

A repeated Tamil run misheard ₹900 as ₹9,000. The original test used a substring check on the readback and approved the incorrect synthetic request. The saved-price assertion caught it. The request was cancelled. The test now matches complete amounts. A second transcription checks draft prices when it can identify an amount. If the amounts conflict, the app asks for the budget again. Both models can still make the same mistake. **Verify the spoken amount before confirming.**

The same Tamil amount sometimes produced the wrong number in both transcripts, even with the original standard number word. We changed the Tamil speech renderer to say nine hundreds explicitly. The saved request and spoken readback are checked separately. All three public retests passed with the same input and expected ₹900 amount. The CSV shows the last run for each case, including the Tamil retest.

Short Punjabi replies sometimes switched scripts, and one Kannada task lost its object. The gateway now rechecks short language switches and resolves vague repair descriptions when the item is available. The dashboard also handles truncated JSON and uses localized review messages for drafts.

A signed synthetic Twilio webhook received a stream and a phone-format greeting. An unsigned request was rejected. No carrier call or SMS was sent. These are functional checks on specific samples. They do not establish accuracy for every accent, noisy environment, or future provider response.

## Repeat the checks

Run the following in PowerShell with a private Sarvam key configured. The two language checks use paid APIs. The public check creates and cancels synthetic guest bookings on the selected deployment.

```powershell
python -m tests.noncalling
python -m tests.schedule_cases
python -m tests.assistant_recovery
python -m tests.language_matrix
$env:HOSTED_ORIGIN='https://sarvam.3-108-105-224.sslip.io'
python -m tests.hosted_audio
```
