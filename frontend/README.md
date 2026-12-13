# Web application

[Project setup](../README.md#first-installation) · [Recovery guide](../docs/operations.md#ports-and-restarts) · [API guide](../docs/api.md)

The Next.js App Router serves the dashboard, authenticated uploads, history and reports. Start the FastAPI backend in a separate terminal. From this directory, install dependencies once and start development.

```zsh
npm ci
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Visit [the app](http://127.0.0.1:3000). The [client configuration](src/lib/constants.ts) defaults to `http://127.0.0.1:8000`. For a custom API port, set `NEXT_PUBLIC_API_URL` before starting development or building. This value is visible in the browser. Store private configuration on the server.

## Where to make changes

- [Pages and layouts](src/app) handle navigation and route-specific flows.
- [Components](src/components) render the evidence, forms and reports.
- [Context](src/context) and [hooks](src/hooks) share application state.
- [Services](src/services) handle requests. Check the matching [types](src/types) and [server routes](../backend/api) whenever a response changes.

## Verify a change

Stop the development server first. Run the following from `frontend`.

```zsh
npm run lint
npm run build
npm run start -- --hostname 127.0.0.1 --port 3000
```

Sign in with a test account. Analyze a photo and a piece of English prose. Reopen both from history and compare the saved evidence with the downloaded PDF and JSON. Check the text redaction option, the image feedback form and the mobile layout. For API failures use [Swagger](http://127.0.0.1:8000/docs).

See the [earlier frontend checkpoint](../docs/frontend-checkpoint.md) for the initial navigation and upload work.
