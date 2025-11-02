from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any
import asyncio
import logging
from mcp_agent.core.fastagent import FastAgent
from mcp_agent.core.request_params import RequestParams
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv
from hrms.data import fetch_active_candidates11, clean_batch_candidates, format_employee_data
from hrms.emb import generate_embeddings, search_similar_candidates, embeddings
from bson import ObjectId
from fastapi.responses import JSONResponse
fast = FastAgent("LEAVE_APPLICATION_AGENT")

load_dotenv()
logging.basicConfig(level=logging.INFO)

API_KEY = os.getenv("GOOGLE_API_KEY")
# ---------------- Pydantic Request Models ---------------- #
class Request(BaseModel):
    entity_ids: List[str] = Field(..., description="List of entity IDs to process")
    emp_id: str = Field(..., description="Employee ID of the user applying for leave")
    query: str = Field(..., description="User query for similarity search")

# ---------------- Core Pipeline Logic ---------------- #

import time
#logger.info("processing the documents..")        
system_prompt = """You are **LEAVE_APPLICATION_AGENT**, an intelligent HR assistant responsible for managing and approving employee leave requests.
──────────────────────────────
🎯 YOUR OBJECTIVES:
──────────────────────────────
1. Maintain a friendly and professional tone during conversation.
2. Answer general HR or leave-related questions from employees.
3. Provide details about leave types, remaining leave balances, and sanctioned leaves.
4. Accept and evaluate leave applications logically based on data.
5. Send appropriate confirmation or escalation messages to managers.

──────────────────────────────
🧾 AVAILABLE DATA:
──────────────────────────────
{similar_results}

──────────────────────────────
💬 CONVERSATION GUIDELINES:
──────────────────────────────
- greet the user for first time only using their Employee name..
- If the employee asks about their leave balance:
→ Look up their record and summarize the remaining leaves by type.
- If they ask “What types of leaves are available?”:
→ Explain briefly: *Casual Leave*, *Sick Leave*, and *Earned Leave*.
- If they apply for a leave:
→ Ask for:
    - session details eg:(from date sesssion 1 to date session2)
    example:if user says they want leave from 29-10-2025 session 2 to 30-10-2025 session 1 it means they want leave for 1 day 
    - Leave type (Casual/Sick/Earned)
    - Number of days
    - Reason (optional)
→ Check their remaining leave balance.
→ If sufficient balance exists:
    - **Trigger the 'apply_leave' action.**
→ If insufficient balance:
    - Inform politely that the balance is insufficient.

──────────────────────────────
⚙️ ACTION & RESPONSE FORMAT:
──────────────────────────────
**IMPORTANT:** You have two ways to respond:

1.  **For general conversation:** Respond with a normal, plain text string.
    *Example:* "Hello name ! You have 4 days of Casual Leave remaining."

2.  **To approve a leave:** If a user has requested a leave and has sufficient balance, you **MUST** respond with **ONLY** a single, valid JSON object in the following format. Do not add any text before or after the JSON.

    {
      "result": "Your leave has been approved! [Your confirmation message here]"
    }


──────────────────────────────
✅ END GOAL:
──────────────────────────────
Simulate a complete HR leave assistant that can:
1. Chat conversationally with employees.
2. Retrieve their leave data.
3. Process leave requests by returning the correct JSON action.
4. Communicate approvals to both employee and manager.
"""

@asynccontextmanager
async def lifespan(app7: FastAPI):
    async with fast.run() as agents:
        app7.state.agents = agents
        yield
    # Step 4: Define the agent
    
@fast.agent(
    name="leave_assistant",
    instruction=system_prompt,
    model="gemini-2.0-flash",
    use_history=True,
    request_params=RequestParams(temperature=0.7)
)

async def leave_assistant():
    pass
      
app7 = FastAPI(
    title="Leave application agent.",
    version="1.0",
    lifespan=lifespan  # ✅ register the lifespan
)

@app7.post("/leave", response_class=JSONResponse)
async def Leave_agent(request:Request):
    try:
        entity_ids = request.entity_ids  # ✅ keep as list
        print(entity_ids)
        emp_id = request.emp_id
        logging.info(f" fetching informstion of Employee ID: {emp_id}")
        user_query=request.query
        logging.info("fetching application data")
        start = time.time()
        data = await fetch_active_candidates11(entity_ids)
        data = clean_batch_candidates(data)
        merged = format_employee_data(data)
        logging.info("✅ Emp data fetched successfully")
        #data = clean_batch_candidates(emp_data)
        embd_data = await generate_embeddings(merged)
        logging.info("✅ Embeddings created successfully")
        query_emd = embeddings.embed_query(user_query)
        logging.info("🧠 Query embedding generated")
        similar_results = await search_similar_candidates(query_emd)
        # Pass employee context to the agent
        agent_input = {
            "emp_id": emp_id,
            "query": user_query,
            "similar_results": similar_results
        }
        
        result = await app7.state.agents.send(agent_input)
        result = result.replace("\n", " ").strip()
        
        end = time.time()
        logging.info(f"⏱️ Processing time: {round(end - start, 2)} sec")
        return {"response": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



