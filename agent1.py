import json
from motor.motor_asyncio import AsyncIOMotorClient
import time
import logging
import asyncio
from typing import List, Dict, Any
# Path to your JSON file
file_path = "merged.json"

# Open and load JSON file
with open(file_path, "r", encoding="utf-8") as file:
    data = json.load(file)

print(data)  # prints the JSON as a Python dictionary

merged=data

from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os 
from dotenv import load_dotenv
load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")

embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001") 
AI_CONNECTION_STRING = os.getenv("local_url")
# Initialize MongoDB client
# Initialize MongoDB client
client = AsyncIOMotorClient(
    AI_CONNECTION_STRING,
    connectTimeoutMS=60000,
    serverSelectionTimeoutMS=60000,
    maxPoolSize=50
)

DATABASE=client["ai-ml"]
collection = DATABASE["agent"]  


async def generate_embeddings(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    # 👇 get existing IDs (make sure field name matches your JSON)
    existing_ids = await collection.distinct("_id")
    existing_ids_set = set(str(i) for i in existing_ids)

    # Only process new ones
    new_candidates = [c for c in candidates if str(c["_id"]) not in existing_ids_set]

    print(f"Total candidates: {len(candidates)} | Existing embeddings: {len(existing_ids_set)} | To process: {len(new_candidates)}")

    if not new_candidates:
        print("✅ All embeddings already exist — skipping generation.")
        return []

    results = []
    for candidate in new_candidates:
        text = " ".join([f"{k}: {v}" for k, v in candidate.items() if k != "_id"]).strip()
        try:
            embedding = embeddings.embed_query(text)
            results.append({
                "_id": candidate["_id"],  # preserve ID
                "text": text,
                "embedding": embedding
            })
        except Exception as e:
            print(f"⚠️ Error generating embedding for candidate {candidate['_id']}: {e}")

    if results:
        await collection.insert_many(results)
        print(f"✅ Stored {len(results)} new embeddings in MongoDB.")
    else:
        print("⚠️ No new embeddings created.")

    return results


if __name__ == "__main__":
    async def main():
        t = time.perf_counter()
        emb_data = await generate_embeddings(merged)
        logging.info("embeddings created")
        t3 = time.perf_counter()
        print(f"✅ Completed in {t3 - t:.2f} seconds")
  
    asyncio.run(main())