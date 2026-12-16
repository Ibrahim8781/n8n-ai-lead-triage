# Decisions and explain gate

This file is written by the project owner, in their own words. One or two sentences per answer is enough.
Answer from understanding, not from the README. If you can't answer a question, that's the thing to go and learn.

## The 10 questions

**1. Where does the lead data live in the Webhook node's output, and why `body`?**

Answer:

**2. Why cap the message at 2000 characters?**

Answer:

**3. Why JSON-mode with a schema instead of asking nicely for JSON?**

Answer:

**4. What does the validate step check, and what happens when it fails twice?**

Answer:

**5. What is prompt injection here, and what two things in the design limit it?**

Answer:

**6. Why are replies drafted and never auto-sent?**

Answer:

**7. Why a Data Table as the CRM stand-in, and what would replace it in production?**

Answer:

**8. Why respond synchronously here, and what would change with GoHighLevel in front?**

Answer:

**9. What does the Error Workflow catch, and what does it not?**

Answer:

**10. What is not done or not tested?**

Answer:

## Choices made while building (add your own reasons)

- Groq (`openai/gpt-oss-20b`) used for scoring instead of Gemini. Why?
- Slack webhook used for alerts instead of Telegram. Why? (Hint: what did the network test show?)
- Wrong secret returns 403 (n8n's behaviour), not 401. Why does the difference matter, if at all?
- The rubric originally said "start from 5" and scored a clearly hot lead as 5. What happened, and what did you change?
