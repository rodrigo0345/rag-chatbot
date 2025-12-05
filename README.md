# Helpdesk Chatbot - Setup Guide BETA VERSION

## 📋 Prerequisites

Before you begin, ensure you have the following installed on your system:

### Required Software

| Software | Minimum Version | Recommended Version | Notes |
|----------|----------------|---------------------|-------|
| **Docker** | v20.10.0 | Latest | Required for containerization |

Docker will handle other requisites.

## 🚀 Build All Services with Docker (For full system)

This builds all microservices (frontend, globalagent, orchestrator, specialist):

- **Important Note**: make sure that the EMBEDDING_MODEL variable declared in the makefile matches the EMBEDDING_MODEL from the .env file. 

```bash
# Build all Docker images
bash build.sh
```

This will create the following Docker images:
- `keep:frontend` - Vue.js Frontend
- `keep:globalagent` - Global Agent Service
- `keep:orchestrator` - Orchestrator Service
- `keep:specialistagent` - Specialist Agent Service

**Build time:** ~20-30 minutes

## ▶️ Running the Project

### With Docker Compose

```bash
# Start all services in the background
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

### Running Individual Containers

If you need to run containers manually:

```bash
# Frontend
docker run -p 5173:5173 keep:frontend

# Global Agent
docker run -p 8000:8000 keep:globalagent

# Orchestrator
docker run -p 8001:8001 keep:orchestrator

# Specialist Agent
docker run -p 8002:8002 keep:specialistagent
```

### Docker Commands

```bash
# View running containers
docker ps

# View all containers
docker ps -a

# View images
docker images

# Stop all containers
docker stop $(docker ps -aq)

# Remove all containers
docker rm $(docker ps -aq)

# Remove all images
docker rmi $(docker images -q)

# Clean up everything (use with caution!)
make clean
```

## 📁 Project Structure

```
helpdesk-chatbot/
├── Code/
│   ├── frontend/
│   │   └── frontendservice/     # Vue.js Frontend
│   ├── globalAgent/             # Global Agent Service
│   ├── OrchestratorService/     # Orchestrator
│   ├── specialistAgent/         # Specialist Agents
│   └── WebscrapingService/      # Source info scraping
├── build.sh                     # Elaborate build script
├── Makefile                     # Make commands
└── docker-compose.yml           # Docker Compose config
```

## 🤖 Specialized Agent

In order to add new specialized agents you need to:

- Modify the **Code/specialistAgent/src/config/agentConfig.json** file
- Modify the **docker-compose.yml** file, taking into consideration the **koha-specialist-agent** and **redmine-specialist-agent** services' structure
    - This may lead to adding new variables to the .env file

## 💾 Update RAG

To update the knowledge base on the pinecone database, the Code/Chunking/chunk_data.py file should be executed using the following command:

- python -m chunk_data.py --chunk_size (default=500) --chunk_overlap (default=0) --data_path ./path/to/pdf_data --rag_db database_name --clean_db true/false --max_workers num_threads
