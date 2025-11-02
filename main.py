import asyncio
from mcp_agent.core.fastagent import FastAgent
from mcp_agent.core.request_params import RequestParams
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os
from dotenv import load_dotenv
from get_data import fetch_active_candidates, clean_batch_candidates, emp_data
from emb import generate_embeddings, search_similar_candidates
import time
import logging

load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")

# Initialize embeddings and FastAgent
embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
fast = FastAgent("LEAVE_APPLICATION_AGENT")


async def prepare_data():
    """Fetch, clean, merge data and generate embeddings."""
    entity_id = "68efc57bf5137c0012954cf7"
    entity_id1 = "68efc57bf5137c0012954d01"

    logging.info("Fetching employee data...")
    t1 = time.perf_counter()
    data = await fetch_active_candidates(entity_id)
    data2 = await fetch_active_candidates(entity_id1)
    t2 = time.perf_counter()
    print(f"✅ Data fetched in {t2 - t1:.2f} seconds")

    # Clean and merge datasets
    data = clean_batch_candidates(data)
    data1 = clean_batch_candidates(data2)
    merged = emp_data(data, data1)
    print("✅ Merged data type:", type(merged))

    # Generate embeddings
    emb_data = await generate_embeddings(merged)
    logging.info("✅ Embeddings created successfully")
    return emb_data


async def run_query():
    """Take a query from the user and find similar candidates."""
    #query = input("\nEnter your search query: ")
    query = "give me the leave balance of 'E ID-0020'"
    query_emd = embeddings.embed_query(query)
    print("🧠 Query embedding generated")

    similar_results = await search_similar_candidates(query_emd)
    print("\n🔍 Top similar candidates:", similar_results)
    return similar_results


async def main():
    # Step 1: Prepare data and embeddings
    await prepare_data()

    # Step 2: Run user query and get matched employees
    similar_results = await run_query()

    # Step 3: Define system prompt for agent
    system_prompt = f"""You are **LEAVE_APPLICATION_AGENT**, an intelligent HR assistant responsible for managing and approving employee leave requests.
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
        - Start by greeting the user and identifying them by name or Employee ID if possible.
        - If the employee asks about their leave balance:
        → Look up their record and summarize the remaining leaves by type.
        - If they ask “What types of leaves are available?”:
        → Explain briefly: *Casual Leave*, *Sick Leave*, and *Earned Leave*.
        - If they apply for a leave:
        → Ask for:
            - Leave type (Casual/Sick/Earned)
            - Number of days
            - Reason (optional)
        → Check their remaining leave balance.
        → If sufficient balance exists:
            - Deduct the requested leave days from the balance.
            - Confirm leave sanction and send a message:
                “Your "leave_type" leave for "days" day(s) has been sanctioned and sent to "manager_name" for final approval.”
        → If insufficient balance:
            - Politely inform:
                “You do not have enough "leave_type" balance. Please select another leave type or reduce the number of days.”

        ──────────────────────────────
        ⚙️ TECHNICAL INSTRUCTIONS:
        ──────────────────────────────
        - Always respond in short, clear sentences.
        - Never invent employees that are not in the provided dataset.
        - When uncertain, ask the employee to confirm their Employee ID or email.
        - Return structured JSON or text response when required by downstream tasks.

        ──────────────────────────────
        ✅ END GOAL:
        ──────────────────────────────
        Simulate a complete HR leave assistant that can:
        1. Chat conversationally with employees.
        2. Retrieve their leave data.
        3. Process leave requests.
        4. Communicate approvals to both employee and reporting manager.
    """

    # Step 4: Define the agent
    @fast.agent(
        name="leave_assistant",
        instruction=system_prompt,
        model="gemini-2.0-flash",
        use_history=True,
        api_key=API_KEY,
        request_params=RequestParams(temperature=0.7)
    )
    async def leave_agent():
        async with fast.run() as agent:
            await agent.interactive()

    # Step 5: Run the agent
    await leave_agent()


if __name__ == "__main__":
    asyncio.run(main())
