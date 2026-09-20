import express from 'express';

// Estructura preparada para WebSocket (ws). Sin lógica de voz todavía.
const app = express();
const PORT = Number(process.env.PORT ?? 8000);

app.get('/health', (_req, res) => {
  res.json({ status: 'ok', service: 'voice-service' });
});

app.listen(PORT, () => {
  console.log(`voice-service listening on ${PORT}`);
});
