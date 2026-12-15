from openai import OpenAI
import requests
import urllib.parse
# define the URL where the xml will be send to conver into UML
url = "https://plantumlgen.pythonanywhere.com/generate_uml"

#Put the API-Key here, we might want to encrypt this in our final product for safety
client = OpenAI(api_key="API_KEY")


#Calling ChatGPT to get the output UML format.
#User Story is sameple from AI, we will build our own test case.

#V1 the instruction for AI would need to improve later
response_gpt = client.responses.create(
    model="gpt-5-nano",
    input="As a customer, I want to complete an online purchase so that I can receive the products I order. Acceptance Criteria: 1. Customer adds items to the shopping cart. 2. Customer proceeds to checkout. 3. System asks for shipping address. 4. Customer enters a valid address. 5. System asks for payment method. 6. Customer selects credit card or PayPal. 7. If credit card is selected, the system asks for card details and validates them. 8. If PayPal is selected, the system redirects to PayPal for payment. 9. If payment is successful, system confirms the order. 10. If payment fails, system shows an error and allows retry. 11. Customer receives order confirmation email.",
    instructions= "You are a PlantUML expert. When given a user story, you must return a basic PlantUML activity diagram in raw syntax. Use only the information in the user story and do not add anything that is not mentioned. Keep it simple with start/stop, action steps (:action;), and if/else for decisions. Do not add explanations or extra text."
)


#encode the XML to parse into the GET request
encoded_text = urllib.parse.quote(response_gpt.output_text)  # Encode the UML text
params = {"uml_text": encoded_text}


#Making the request to make the UML
response = requests.get(url, params=params)


#Safe the image into the same folder
if response.status_code == 200:
    with open("diagram.png", "wb") as f:
        f.write(response.content)
