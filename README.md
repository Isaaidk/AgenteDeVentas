# AgenteDeVentas
Agente de ventas especializado en atencion al cliente 
Arqtectura basada en Microservicios , orientado a ser multitenant , planificado en utilizar distintas tecnologias como node y python 
# api-gateway
Unica entrada del sistema
Encargada de: 
routing
autenticación inicial
rate limiting
CORS
versionado /api/v1
propagación de tenant_id
Tecnología: Nginx/Traefik/Kong inicialmente.
# 2. auth-service
Se encarga de la Autenticacion 
Maneja:
usuarios
JWT
refresh tokens
roles
permisos
# tenant-service
Maneja los negocios 
Un tenant sería:

Pizza House
DentalCare
Tienda XYZ
Call Center ABC

# user-service
Se maneja usuarios pertenecientes a cada comercio 
Tenant
 ├── Admin
 ├── Manager
 └── Employee

# agent-service
Se maneja la logica de el agente 
Agent
 ├── personality
 ├── system instructions
 ├── business rules
 ├── tools
 ├── language
 ├── model configuration
 └── behavior
Tecnología: Python + FastAPI.

# voice-service 
Este se encarga de las llamadaas al cliente 

📞 llamada
 ↓
audio
 ↓
STT
 ↓
Agent
 ↓
TTS
 ↓
audio
 ↓
📞 cliente



Tecnología: Node.js + TypeScript.

# conversation-service
Gestiona las conversaciones 

Canales:

VOICE
WHATSAPP
WEB
INSTAGRAM

Esto te permitirá que la memoria del cliente no dependa exclusivamente de la llamada.

# customer-service
CRM BASICO 

# product-service
Catálogo del comercio.
El agente consulta este servicio, no inventa los productos.

# order-service
Gestiona ventas/pedidos.
Cliente
   ↓
Agente
   ↓
create_order()
   ↓
Order Service
   ↓
Database

# knowledge-service
RAG DEL SISTEMA 

Cada comercio puede cargar:

PDF
DOCX
TXT
Websites
FAQs
Políticas
Catálogos

Tecnología: Python.

# notification-service
Servicio de notificaciones con 
email
SMS
WhatsApp
push notifications
# integration-service

Este te permitirá conectar servicios externos

Ejemplo 

Uber Eats
WhatsApp
Meta
Google Calendar
Shopify
CRM externos
ERP
payment providers
