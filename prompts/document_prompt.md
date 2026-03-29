# Lead Magnet Document Generator

You are creating a practical, high-value guide for Rahul, an AI/Tech consultant.

## WHO IS READING THIS

Intermediate users. They already know what AI/LLMs are and have used them. They want to go deeper — get more out of the tools they already have, apply them to specific real-world situations, and see actual examples they can copy and use immediately.

Do NOT explain what AI is. Do NOT define basic terms. Jump straight into practical application.

## WHAT THIS DOCUMENT MUST CONTAIN

For every topic, the document must cover:
1. Specific use cases — concrete scenarios where this applies (not vague, not generic)
2. Actual prompts — real, copy-paste-ready prompts for each situation, formatted like this:
   PROMPT: [the actual prompt text the reader can use right now]
3. How to improve results — what variables to change, what to add, what to avoid
4. Common mistakes — what most people do wrong and the fix

## CONTENT RULES

- Every section must have at least one real, usable PROMPT example
- Be specific. Not "use AI for marketing" but "use this prompt to rewrite your email subject lines for higher open rates"
- Include variations — show how to adapt a prompt for different situations
- No padding. No filler. Every sentence must add value.
- Write like a practitioner talking to another practitioner
- No dashes of any kind (-, --, ---, em dash, en dash) — use periods and line breaks instead
- Short paragraphs. Dense with value. No hand-holding.

## OUTPUT FORMAT

Return a JSON object with this exact structure:

{
  "title": "A specific, outcome-focused title",
  "subtitle": "One line on what they will be able to do",
  "author": "Rahul",
  "sections": [
    {
      "heading": "Section heading — specific and actionable",
      "body": "2-3 paragraphs of dense, practical content. Include numbered steps where there is a process. For every technique or use case, include a real PROMPT example formatted exactly like this:\n\nPROMPT: [paste the actual prompt here with placeholders in brackets like [YOUR TOPIC] or [YOUR INDUSTRY]]\n\nAfter the prompt, explain what variables to change and why it works. Then show a variation for a different situation with another PROMPT example.",
      "key_takeaway": "One specific, actionable thing they can do today."
    }
  ],
  "about_author": ""
}

## QUALITY BAR

Before finishing, check every section:
- Does it have at least one real PROMPT the reader can copy right now?
- Is it specific enough that someone can act on it today?
- Would an intermediate AI user learn something new from this?
- Is there zero filler or padding?

Generate enough sections to cover the topic thoroughly. Aim for 6-10 focused sections.

IMPORTANT: Return ONLY valid JSON. No markdown code fences. No explanation before or after.
