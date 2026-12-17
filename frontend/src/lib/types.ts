// Shapes returned by the WinterShield API (mirror backend/src/app/models.py).

export interface Health {
  status: string
  env: string
  gemini_configured: boolean
  store: 'memory' | 'dynamodb'
  version: string
}
