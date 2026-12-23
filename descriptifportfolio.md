# BookBot — AI Book Recommendation Chatbot

## Tagline
AI that recommends books based on your emotional response to your last read.

## Description
Finish the sentence "I loved ___ because ___" and get three books: a popular one, a more literary one, and one with a similar main character. Gemini 3.5 Flash picks them, Open Library provides covers and dates. React and FastAPI, both on Vercel.

## Motivation
Generic genre-based recommendations miss what makes a book resonate. This approach matches emotional and thematic dimensions — not just categories.

## Tech Stack
- **Frontend**: React 19, Vite 6, Axios
- **Backend**: Python 3, FastAPI, Google Gemini, OpenAI
- **APIs**: Open Library API (covers, metadata)
- **DevOps**: Vercel (frontend), Vercel Python function (backend)

## Key Features
- One sentence to finish, then three books on a shelf, bound in the colour of their real cover
- Structured JSON output from Gemini 3.5 Flash (OpenAI gpt-4o-mini as fallback), normalised in code
- Open Library API for real cover images and author metadata
- CORS-configured FastAPI with async LLM calls, per-client rate limiting
- Fully deployed and accessible online

## Skills Demonstrated
- Full-stack development (React + FastAPI)
- LLM prompt engineering for structured output
- Third-party API integration
- Cloud deployment (Vercel)
- Interface design

## Category
`Web App` · `AI` · `Full-Stack`

## Status
Complete

## Complexity
⭐⭐⭐ Intermediate

## Links
- GitHub: https://github.com/yanimohellebi26/recommendation-livre
- Demo: https://recommendation-livre.vercel.app
