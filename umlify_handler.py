import boto3  #AWS SDK for Python to store the data in Dynamo DB using Python
from botocore.exceptions import ClientError  #Handles AWS Client errors
import base64     #Used to encode binary image data (PNG bytes) into Base64 string format.
import uuid  #Generates unique IDs for each UML job
import requests  #Sends HTTP requests to external APIs.
import zlib  #Compresses text before encoding it into PlantUML format
import re #Regular expressions for getting actors, goal and reason


#  Configuration

REGION = "ap-southeast-2"   #  AWS region, change this to update region.
TABLE_NAME = "UMLify"   # DynamoDB table name
PLANTUML_SERVER = "https://www.plantuml.com/plantuml/png"  #PlantUML API server name to convert PlantUML to an image

# Connect to DynamoDB table using boto3
dynamodb = boto3.resource('dynamodb', region_name=REGION)
table = dynamodb.Table(TABLE_NAME)


#  Encode UML text

def plantuml_encoder(text: str) -> str:
    data = zlib.compress(text.encode('utf-8'))  #  Compress
    data = data[2:-4]  # Remove first 2 bytes (zlib header) and last 4 bytes (checksum)
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"  #Encode using PlantUML's 64-character alphabet
    result = ""
    for i in range(0, len(data), 3):
        if i + 2 == len(data):
            b1, b2 = data[i], data[i + 1]
            result += alphabet[b1 >> 2]
            result += alphabet[((b1 & 0x3) << 4) | (b2 >> 4)]
            result += alphabet[(b2 & 0xF) << 2]
        elif i + 1 == len(data):
            b1 = data[i]
            result += alphabet[b1 >> 2]
            result += alphabet[(b1 & 0x3) << 4]
        else:
            b1, b2, b3 = data[i], data[i + 1], data[i + 2]
            result += alphabet[b1 >> 2]
            result += alphabet[((b1 & 0x3) << 4) | (b2 >> 4)]
            result += alphabet[((b2 & 0xF) << 2) | (b3 >> 6)]
            result += alphabet[b3 & 0x3F]
    return result


#  Extract UML Elements from User Story

def parse_user_story(story: str):
    """
    Parse a user story into (actor, goal, reason).
    Example:
      Input: "As a user, I want to reset my password so that I can regain access."
      Output: ("User", "reset my password", "regain access")
    """
    actor_match = re.search(r"As\s+an?\s+(.+?)(?:,|\s+I\s+want\s+to\b)", story, re.IGNORECASE)
    goal_match = re.search(r"I want to\s+(.*?)(?:\s+so that|\.)", story, re.IGNORECASE)
    reason_match = re.search(r"so that\s+(.*)", story, re.IGNORECASE)

    actor = actor_match.group(1).strip().capitalize() if actor_match else "User"
    goal = goal_match.group(1).strip() if goal_match else "perform an action"
    reason = reason_match.group(1).strip().rstrip('.') if reason_match else "achieve a goal"

    return actor, goal, reason


# Generate PlantUML Activity Diagram
def generate_plantuml_diagram(plantuml_text: str, filename: str = "diagram.png") -> bytes:
    encoded = plantuml_encoder(plantuml_text)

    # Build URL (handles PLANTUML_SERVER with or without trailing "/png")
    base = PLANTUML_SERVER.rstrip("/")
    if base.endswith("/png"):
        url = f"{base}/{encoded}"
    else:
        url = f"{base}/png/{encoded}"

    print("Get activity diagram from:", url)
    response = requests.get(url, timeout=30)
    response.raise_for_status()

    if response.status_code == 200:
        # Save to file
        with open(filename, "wb") as f:
            f.write(response.content)
        print(f" Activity Diagram saved as {filename}")
        return response.content
    else:
        raise Exception(f"Error generating PlantUML image: {response.status_code}")


#  Store in DynamoDB (Now includes Actor, Goal, Reason)
def store_uml_job(user_id, user_story, actor, goal, reason, plantuml_code, image_bytes):
    job_id = str(uuid.uuid4())
    base64_image = base64.b64encode(image_bytes).decode('utf-8')

    item = {
        'JobID': job_id,
        'UserID': user_id,
        'UserStory': user_story,
        'Actor': actor,
        'Goal': goal,
        'Reason': reason,
        'PlantUML': plantuml_code,
        'ImageBase64': base64_image
    }

    try:
        table.put_item(Item=item)
        print(f" Successfully stored conversion of User Story to Activity Diagram with details in DynamoDB: {job_id}")
        return job_id
    except ClientError as e:
        print(f" DynamoDB Error: {e.response['Error']['Message']}")
        return None


#  Main method
def umlify_process(user_id, user_story):

    # 1. Parse the user story
    actor, goal, reason = parse_user_story(user_story)
    print(f"Parsed story:\n - Actor: {actor}\n - Goal: {goal}\n - Reason: {reason}")

    # 2. hard coded PlantUML code, use chat GPT to generate this code.
    plantuml_code = r"""
    @startuml
    title Password Reset via Email – Activity Diagram

    |User|
    start
    :Click "Forgot password?";
    :Enter registered email;
    :Submit request;

    |Web App|
    if (Email exists?) then (yes)
      :Generate reset token;
      :Store token with expiry;
      :Create reset link (with token);

      |Email Service|
      :Send reset email to user;

      |User|
      :Open email;
      :Click reset link;

      |Web App|
      if (Token valid and not expired?) then (yes)
        :Render "Set new password" form;

        |User|
        :Enter new password and confirm;

        |Web App|
        if (Passwords match and meet policy?) then (yes)
          :Hash password (e.g., bcrypt/argon2);
          :Update user record;
          :Invalidate token;
          :Log security event;
          :Show success message with login link;
          stop
        else (no)
          :Show validation errors;
          :Render "Set new password" form;  ' re-display form to try again
        endif

      else (no)
        :Show "Invalid or expired link";
        :Offer to resend reset email;
        stop
      endif

    else (no)
      :Show generic message
       "If the email exists, you will receive a reset link";
      :Log security event;
      stop
    endif
    @enduml
    """
    # Example:
    # png_bytes = generate_plantuml_diagram(plantuml_code, "password_reset.png")

    # 3. Generate UML Activity Diagram
    print("Generating UML Activity Diagram...")
    image_bytes = generate_plantuml_diagram(plantuml_code)

    # 4. Store everything in DynamoDB (now includes actor/goal/reason)
    return store_uml_job(user_id, user_story, actor, goal, reason, plantuml_code, image_bytes)

# ===========================================
#  Run Example
# ===========================================
if __name__ == "__main__":
    user_id = "Ishant_Upadhyay_105559688"
    user_story = "As a user, I want to reset my password so that I can regain access."

    umlify_process(user_id, user_story)
