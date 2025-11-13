import requests
import json

def loadInitialPrompt(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
    
    
def loadGroupConfig(path, agentNumber):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data.get(agentNumber)
    

def sendWebhook(endpoint, content):
    try:
        # Sending POST request to the endpoint with content
        response = requests.put(endpoint, json=content)

        # Check if the request was successful
        if response.status_code == 200:
            print("Webhook sent successfully!")
        else:
            print(f"Failed to send webhook. Status code: {response.status_code}")
            print(f"Response: {response.text}")

    except Exception as e:
        print(f"An error occurred while sending the webhook: {str(e)}")


def formatPrompt(contextPrompt, userPrompt, context, userHistory):
    # Start building the prompt
    prompt = (
        f"{contextPrompt}\n\n"
        "Question:\n"
        f"{userPrompt}\n\n"
    )

    if userHistory is not None:
        prompt += "User History:\n"
        for message in userHistory:
            prompt += f"==== Message ====\n"
            prompt += f"{message['role'].capitalize()}: {message['text']}\n\n"
        prompt += "\n"
    
    if context:
        prompt += f"Articles context:\n{context}"

    return prompt

def formatQuestionPrompt(aggregatorPrompt, userPrompt, questions: list[str]):
    prompt = (
        f"{aggregatorPrompt}\n\n"
        "Questions:\n"
        f"{userPrompt}\\n"
    )

    if questions is not None:
        for question in questions:
            prompt += f"{question}:\n"
        prompt += "\n"

    return prompt

    
    
    
    