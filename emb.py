from hrms.data import fetch_active_candidates,clean_batch_candidates,format_employee_data
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os 
from dotenv import load_dotenv
from typing import List, Dict, Any, Optional
import time
import logging
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from langchain_openai import OpenAIEmbeddings
from openai import OpenAI
import numpy as np
# Load environment variables
load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") 
openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
#embeddings = OpenAIEmbeddings(model="text-embedding-3-large", openai_api_key=OPENAI_API_KEY)
embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")  ## by default it stores the 3072 demienssionns

AI_CONNECTION_STRING = os.getenv("ATLAS_CONNECTION_STRING")
# Initialize MongoDB client
# Initialize MongoDB client
client = AsyncIOMotorClient(
    AI_CONNECTION_STRING,
    connectTimeoutMS=60000,
    serverSelectionTimeoutMS=60000,
    maxPoolSize=50
)

DATABASE=client["AI-ML"]
collection = DATABASE["agent"]  



# -------------------- Generate Embeddings --------------------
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

## perform similarity search..
async def search_similar_candidates(query_embedding: List[float], top_k: int = 10) -> List[Dict[str, Any]]:
    """
    Perform similarity search against stored candidate embeddings using cosine similarity.
    Args:
        query_embedding: List of floats (query vector)
        top_k: Number of top similar results to return
    Returns:
        List of top_k candidates with similarity scores
    """
    # Fetch all candidate embeddings from MongoDB
    cursor = collection.find({}, {"candidate_id": 1, "text": 1, "embedding": 1})
    candidates = await cursor.to_list(length=None)

    results = []
    for c in candidates:
        candidate_vector = c.get("embedding", [])
        if candidate_vector:
            # Cosine similarity
            sim = np.dot(query_embedding, candidate_vector) / (
                np.linalg.norm(query_embedding) * np.linalg.norm(candidate_vector)
            )
            results.append({
                "_id": c["_id"],
                "text": c["text"],
                "similarity": sim
            })

    # Sort descending by similarity
    results.sort(key=lambda x: x["similarity"], reverse=True)

    return results[:top_k]


''''
# Example usage
if __name__ == "__main__":
    async def main():
        entity_id = "68efc57bf5137c0012954cf7"  # employeee entity data
        entity_id1="68efc57bf5137c0012954d01"
        # Step 1: Fetch candidates from MongoDB
        logging.info("fetcing emp data")
        t = time.perf_counter()
        t1 = time.perf_counter()
        data = await fetch_active_candidates(entity_id)
        data2 = await fetch_active_candidates(entity_id1)
        t2 = time.perf_counter()
        print(f"✅ Data fetched in {t2 - t1:.2f} seconds")
        
          # Step 2: Clean both
        data = clean_batch_candidates(data)
        data1= clean_batch_candidates(data2)
        
        # Step 4: Merge datasets
        merged = emp_data(data, data1) 
        print("merged data..",type(merged))   
        
        # Generate embedding
        emb_data = await generate_embeddings(merged)
        #print(emb_data)
        logging.info("emd created")
        query = "give me the leave balance of 'E ID-0020'"
        query_emd=embeddings.embed_query(query)
        print("here is your query emd",query_emd)
        
        similar_results= await search_similar_candidates(query_emd)
        print("\n🔍 Top similar candidates:",similar_results)
        for idx, cand in enumerate(similar_results, 1):
            print(f"{idx}. Candidate ID: {cand['_id']}, Similarity: {cand['similarity']:.4f}")   
        t3 = time.perf_counter()
        print(f"✅ Data fetched in {t3 - t:.2f} seconds")
  
    asyncio.run(main())

'''