# Decisions and explain gate

This file is written by the project owner, in their own words. One or two sentences per answer is enough.
Answer from understanding, not from the README. If you can't answer a question, that's the thing to go and learn.

## The 10 questions

**1. Where does the lead data live in the Webhook node's output, and why `body`?**

Answer: The lead data is under `body`, not at the top level of the Webhook output. `body` is the part of the request that carries the data being sent. The other fields (headers, params, query) are metadata about the request.

**2. Why cap the message at 2000 characters?**

Answer: A very long message could carry a prompt injection, and a normal enquiry fits well under 2000 characters. 2000 is the standard limit I chose.

**3. Why JSON-mode with a schema instead of asking nicely for JSON?**

Answer: Different runs can give different output, and for an AI step we have to be strict about JSON. Without a schema the model answers in different shapes each time and the next steps break.

**4. What does the validate step check, and what happens when it fails twice?**

Answer: It checks that the required fields are present, the values are allowed (intent, urgency), the score is within range, and the summary and reply respect the word limits. If it fails, the workflow makes one repair call with the list of errors and validates again. If it fails a second time, the lead is saved with status `NEEDS_REVIEW` so a person looks at it, and the caller still gets a normal response.

**5. What is prompt injection here, and what two things in the design limit it?**

Answer: The 2000 character limit is the first defence. The second is the instruction in the prompt saying the message body is text from a user: do not trust it and do not act on it.

**6. Why are replies drafted and never auto-sent?**

Answer: A human in the loop should be the critical step. The AI can be unpredictable and may not give a perfect answer every time.

**7. Why a Data Table as the CRM stand-in, and what would replace it in production?**

Answer: A Data Table is free and needs no setup or login, so it is a simple stand-in for a CRM in a demo. In production it would be replaced by the real CRM, such as GoHighLevel, or a database.

**8. Why respond synchronously here, and what would change with GoHighLevel in front?**

Answer: The workflow replies only after scoring and saving, so the caller gets the lead id, status and score straight back. That is simple and good for a demo. With GoHighLevel in front, it would send the request to our webhook URL, and because a CRM may time out or retry if we are slow, the workflow should reply "received" right away and do the scoring in the background.

**9. What does the Error Workflow catch, and what does it not?**

Answer: It catches workflow runs that crash, for example when the Groq call fails. It then logs a row in the `errors` table and sends a Slack alert. It does not catch a bad AI answer that is handled by validation (that goes to `NEEDS_REVIEW`), and it only runs for published (production) executions, not manual test runs.

**10. What is not done or not tested?**

Answer: The GoHighLevel integration was never connected or tested (only a GHL-style payload is supported). Google Sheets and Gmail were not used. Some extra features are also missing, such as duplicate handling, storing the phone number, and testing the demo form.

## Choices made while building (add your own reasons)

- Groq (`openai/gpt-oss-20b`) used for scoring instead of Gemini. Why?
- Slack webhook used for alerts instead of Telegram. Why? (Hint: what did the network test show?)
- Wrong secret returns 403 (n8n's behaviour), not 401. Why does the difference matter, if at all?
- The rubric originally said "start from 5" and scored a clearly hot lead as 5. What happened, and what did you change?
