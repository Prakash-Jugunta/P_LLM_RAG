import os
from google import genai
from dotenv import load_dotenv

class LLMGenerator:
    def __init__(self):
        load_dotenv()
        self.client=genai.Client(
            api_key=os.getenv("GEMINI_API_KEY")
        )
    def build_prompt(self, context, question):
        prompt=f"You are a helpful AI assistant. Answer the question using only the provided context. Context: {context} Question: {question}"
        return prompt
    def generate(self,context,question):
        prompt=self.build_prompt(context,question)
        response=self.client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )
        return response.text