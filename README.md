# KaamCall

Book a home service or find local work in 11 languages. Agree on a price in rupees and follow the job through to completion.

**Call +1 656-259-9189** · US number. International calling rates may apply.

[Try KaamCall](https://sarvam.3-108-105-224.sslip.io/) · [Watch the 37-second demo](https://sarvam.3-108-105-224.sslip.io/ui/demo.html) · [हिन्दी में देखें](https://sarvam.3-108-105-224.sslip.io/ui/demo.html#hi)

## Try a booking

1. Choose **Meera**. No sign-in is needed for the demo. Use fictional details.
2. Choose a voice language and select **Call assistant**. Allow microphone access, tap **Speak**, then **Send reply**. You can also type or upload a job card.
3. Try saying “कल शाम चार बजे जयपुर में नल ठीक करवाना है। बजट पाँच सौ रुपये है।” Check the task, place, time and amount before confirming.
4. In another tab of the same browser, open the site as **Arjun**. Offer ₹650 for the repair. Switch back to Meera to accept, decline or suggest another price.
5. As Arjun, start and finish the work. Check earnings, then return to Meera to rate the job or report unfinished work.

## Calling from a phone

Dial **+1 656-259-9189**. On your first call, say your name and city and whether you need a service or offer one. For a repair, include the task, schedule and budget. Correct any mistakes before confirming.

The phone line and browser demo use separate accounts. Demo requests stay within your browser’s guest workspace.

## Languages

Hindi · English · Bengali · Gujarati · Kannada · Malayalam · Marathi · Odia · Punjabi · Tamil · Telugu

The interface is in English. You can switch languages during a conversation. If a short reply is unclear, repeat your answer in a full sentence.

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

[Deployment guide](deploy/README.md) · [Test results](verification/README.md)
