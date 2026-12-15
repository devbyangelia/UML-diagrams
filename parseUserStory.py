# Extract Actor, Goal, and Reason from a user story using OpenAI GPT model

# from openai import OpenAI
import json
import os
import requests

chatgptUrl = "https://api.openai.com/v1/responses"


def getResponseText(response_json: json):
    for output in response_json["output"]:
        if output.get("type") == "message":
            for item in output["content"]:
                if item.get("type") == "output_text":
                    return item.get("text")


def lambda_handler(event, context):

    prompt = event["user_story"]
    """AWS Lambda entrypoint"""

    # --- Read API key from environment variable ---
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return {
            "statusCode": 500,
            "body": "Missing OPENAI_API_KEY environment variable",
        }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",  # replace ABC with your actual API key
    }
    data = {
        "model": "gpt-5",
        "input": prompt,
        "text": {"format": {"type": "text"}},
        "instructions": (
            "Extract the Actor, Goal, and Reason from the given user story. "
            "Return the result strictly in JSON format like this: "
            '{"Actor": "...", "Goal": "...", "Reason": "..."}'
        ),
    }
    response = requests.post(chatgptUrl, headers=headers, json=data)
    output_text = getResponseText(response.json())

    # --- Parse JSON safely ---
    try:
        result = json.loads(output_text)
    except json.JSONDecodeError:
        result = {"Actor": "N/A", "Goal": "N/A", "Reason": "N/A", "_raw": output_text}

    # --- Return the result ---
    return {
        "statusCode": 200,
        "body":json.loads(getResponseText(response.json()))
    }
