.PHONY: all frontend globalagent orchestrator specialist clean

all: frontend globalagent orchestrator specialist

frontend:
	docker build --no-cache -t keep:frontend -f ./Code/frontend/frontendservice/Dockerfile .

globalagent:
	docker build -t keep:globalagent -f ./Code/globalAgent/Dockerfile .

orchestrator:
	docker build -t keep:orchestrator -f ./Code/OrchestratorService/Dockerfile .

specialist:
	# Make sure that the model specified here is the same as the one specified in the .env file
	docker build --build-arg EMBEDDING_MODEL="intfloat/multilingual-e5-large" -t keep:specialistagent -f ./Code/specialistAgent/Dockerfile .
clean:
	@echo "Removing built images..."
	-docker rmi keep:frontend keep:globalagent keep:orchestrator keep:specialistagent || true
