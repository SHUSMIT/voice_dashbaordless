# KaamCall · Sarvam AI

Book a home service or find local work in 11 languages. Agree on a price in rupees and follow the job through to completion.

[Try the browser demo](https://sarvam.3-108-105-224.sslip.io/) · [Watch the 37-second demo](https://sarvam.3-108-105-224.sslip.io/ui/demo.html) · [हिन्दी में देखें](https://sarvam.3-108-105-224.sslip.io/ui/demo.html#hi)

**No phone number, SMS code or microphone required.** Use fictional details. You can type instead of speaking. Sarvam AI processes chat, audio and uploaded job cards.

| Demo account | What to try |
| --- | --- |
| [Meera · Customer](https://sarvam.3-108-105-224.sslip.io/?demo=meera) | Post a repair request, negotiate a price and rate the work. |
| [Arjun · Service provider](https://sarvam.3-108-105-224.sslip.io/?demo=arjun) | Quote a price, complete the job and check earnings. |

Use two tabs in the same browser profile to see both sides of the booking. Each browser gets its own demo workspace. The site stores demo records on the server, and the browser cookie lasts eight hours.

## Try a booking

1. Choose **Meera (customer)** under **Try the demo**. No phone number or code is needed. Use fictional details.
2. Choose a voice language and select **Call assistant**. Allow microphone access, tap **Speak**, then **Send reply**. You can also type or upload a job card.
3. Try saying “कल शाम चार बजे जयपुर में नल ठीक करवाना है। बजट पाँच सौ रुपये है।” Check the task, place, time and amount before confirming.
4. Select **Open Arjun (provider)** to open a second tab in the same browser. Offer ₹650 for the repair. Switch back to Meera to accept, decline or suggest another price.
5. As Arjun, start and finish the work. Check earnings, then return to Meera to rate the job or report unfinished work.

## Calling from a phone

Dial **+1 656-259-9189** to speak to the assistant through Twilio. This is a US number and international calling rates may apply. On your first call, say your name and city and whether you need a service or offer one. For a repair, include the task, schedule and budget. Correct any mistakes before confirming.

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
