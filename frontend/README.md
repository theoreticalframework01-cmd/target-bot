# Target HR Web-Platform frontend

React, TypeScript and Vite frontend for the Target HR dashboard.

## Run locally

```bash
cd target-bot/frontend
npm install
npm run dev
```

Vite prints the local URL in the terminal. The default is
`http://localhost:5173`.

## Available commands

```bash
npm run dev      # Start the local development server
npm run build    # Type-check and create the production build
npm run lint     # Run Oxlint
npm run preview  # Preview the production build
```

## Current scope

This Phase 1 frontend contains the dashboard layout and navigation shell. It
uses explicit empty states because the Django backend API has not been added
yet. It does not contain fake candidate or application records and does not
change the existing Django backend or Telegram bot.
