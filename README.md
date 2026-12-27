# KaamCall

**Sarvam Year-End Hackathon · Open Initiative**

A customer can describe a repair in Hindi, negotiate in Tamil and review the final price in rupees. A provider can hear the offer, quote a price, accept work and check earnings. Both sides see the same booking. A customer can report incomplete work and release the hold after the repair.

## [Try the hosted demo](https://sarvam.3-108-105-224.sslip.io/)

See the [multilingual checks and response logs](verification/README.md) for negotiation, account and speech results.

Choose Meera to post a job. Open the same URL in another tab of the same browser to answer as Arjun or Kavya. Each browser has its own demo workspace. Voice and chat use live Sarvam APIs. Use fictional information. No phone sign-in is required for demo roles.

See [EC2 deployment notes](deploy/README.md) for the production route layout and rollback steps.

## Run locally

Use Python 3.11–3.13. From PowerShell in the project directory, run the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `SARVAM_API_KEY` in `.env` to your [Sarvam key](https://dashboard.sarvam.ai/). Keep it on the server. Speech, chat, document extraction and translation use billable API requests.

```powershell
.\.venv\Scripts\python.exe local.py
```

Open [KaamCall on localhost](http://127.0.0.1:8017). The local launcher binds to loopback, uses fictional profiles, stores data in `local-demo.db` and disables all Twilio credentials and phone callbacks. No AWS, public tunnel, phone number or SMS is needed. Only run the guest demo locally. Use a fresh tab for each account.

## Try a booking

1. Choose **Meera**. Select a voice language, click **Call assistant** and allow microphone access. After the greeting, click **Speak**, talk, then click **Send reply**. Wait until playback finishes before your next turn.
2. Try “मुझे कल शाम चार बजे बेंगलुरु में नल ठीक करवाना है। बजट पाँच सौ रुपये है।” Check the amount, place and time. Confirm only if the details are correct.
3. In a second tab, choose **Arjun**. Accept the request or make a counteroffer. Meera can review and accept a quote. Kavya can also bid independently.
4. Start and finish the job as Arjun. Check earnings, then return to Meera to rate the work or report an issue.
5. In **AI assistant**, try **Dictate** for an editable message or **Read job card** to extract a task, location, schedule and budget from a small PDF, PNG or JPEG. Upload only material you have permission to send to Sarvam. Review the draft before submitting. Use **All services** for manual entry.

The interface is in English. Speech supports Hindi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu and English. The selected language controls the greeting. Speech recognition detects later turns. Short confirmations and code-switching can be ambiguous. Verify the readback. The phone workflow translates speech into English for the booking logic and translates replies back.

## Where Sarvam runs

| Integration | Job |
| --- | --- |
| [Sarvam 105B on Token Factory](https://docs.sarvam.ai/api/token-factory/chat-completions) | Streaming dispatch tools, request extraction, negotiation, account questions, feedback and structured dashboard proposals |
| [Prism](https://docs.sarvam.ai/api/token-factory/decisions-api) | Checks explicit voice acceptance before booking an offer. A score below 0.85 requires clarification. |
| [Saaras v4](https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras) | Transcribes browser and phone turns with language detection |
| [Bulbul v3](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/overview) | Generates browser WAV and 8 kHz μ-law phone playback |
| [Sarvam Translate](https://docs.sarvam.ai/api-reference/text/translate-text) | Translates regional replies and spoken prompts |
| [Dictate](https://docs.sarvam.ai/api/api-guides-tutorials/dictate/overview) | Turns short voice notes into editable assistant messages |
| [Document AI](https://docs.sarvam.ai/api-reference/doc-ai/job/extract) | Reads the work order into four fields using a schema and async job polling |

Models propose actions. Python validates account access, price, offer revision and state transitions. SQLite persists jobs, bids, chat history and account preferences. Prism is a decisions API. It cannot store transactions. The app runs in a single process and keeps active sessions and call queues in memory. Restarting signs users out. Schedule conflicts cover identical labels and explicit same-day time ranges. Arbitrary relative dates across languages may need manual review.

## Verification

[Read the AWS verification report and inspect the 99 conversation results.](verification/README.md)

```powershell
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m tests.noncalling
python -m tests.schedule_cases
```

The offline runner uses temporary databases, isolated users and fake phone and AI endpoints. For optional billable Sarvam checks, run the following from a fresh shell. They use synthetic data and do not dial.

```powershell
python -m tests.sarvam_live
python -m tests.voice_lifecycle
$env:KAAMCALL_TEST_FIXTURES='1'
python -m tests.dashboard --sarvam
Remove-Item Env:KAAMCALL_TEST_FIXTURES
```

The live checks cover speech round trips in eleven languages, Prism, dictation, a browser booking and simulated phone frames. These checks do not measure accuracy across all accents, real handsets or noisy environments.

## Optional telephone integration

The local demo does not change any phone routes. For a separate installation, `python live_server.py` serves the dashboard on loopback port 8017 and the phone gateway on 8377. Keep `MODE=sim` for the account dashboard. Set `VOICE_GATEWAY_URL` and `DASHBOARD_ORIGIN` to the respective HTTPS origins. The gateway accepts signed Twilio POSTs at `/incoming` and bidirectional audio at `/media`. Use a TLS reverse proxy that supports WebSockets.

Twilio supplies the existing number, transports phone audio and verifies phone ownership for SMS sign-in. Set the account SID, auth token, phone number and Verify service SID in the private environment. Indian recipient numbers use +91. Automated account callbacks require both `PHONE_CALLBACKS=true` and the recipient’s opt-in. Keep this off for testing. The separate operator screen at `/dispatch` supports typed simulations and a paid live mode. Do not expose it publicly without access controls. Live dispatch needs a secure public callback address, a private passcode, and consenting recipients. Never enable public guest fixtures.
