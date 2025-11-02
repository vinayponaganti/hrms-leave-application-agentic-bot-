import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from typing import List, Dict, Any, Optional
import os
from dotenv import load_dotenv
import time
import logging

# Load environment variables
load_dotenv()

# MongoDB connection setup
mongo_connection_string = os.getenv("MONGO_URl") 
# ensure your .env key matches this
DB_NAME = os.getenv("DB_NAME")

# Initialize MongoDB client
client = AsyncIOMotorClient(
    mongo_connection_string,
    connectTimeoutMS=60000,
    serverSelectionTimeoutMS=60000,
    maxPoolSize=50
)

# Database and collection references
db = client[DB_NAME]
collection = db["entities_data"]


async def fetch_active_candidates(entity_id: str) -> List[Dict[str, Any]]:
    """
    Fetch all active candidate documents for a given entity_id.
    Handles both string and ObjectId types.
    """
    try:
        # Try both forms of entity_id
        filters = [
            {"entity_id": entity_id, "status": "ACTIVE"},
            {"entity_id": ObjectId(entity_id), "status": "ACTIVE"},
        ]

        candidates_data = []
        found_any = False

        for query in filters:
            cursor = collection.find(query)
            async for doc in cursor:
                found_any = True
                template_data = doc.get("templates_fields_data", {})
                if template_data:
                    candidates_data.append({
                        "_id": str(doc.get("_id")),
                        "template_data": template_data
                    })

            if found_any:
                break  # stop once we find valid docs

        if not candidates_data:
            print(f"⚠️ No documents found for entity_id={entity_id}")

        return candidates_data

    except Exception as e:
        print(f"❌ Error fetching candidates: {e}")
        return []
from typing import List, Dict, Any




### accepting list of entity'id
async def fetch_active_candidates11(entity_ids: List[str]) -> List[Dict[str, Any]]:
    """
    Fetch all active candidate documents for a list of entity_ids.
    Handles both string and ObjectId types.
    """
    try:
        if not entity_ids:
            print("⚠️ No entity_ids provided")
            return []

        # Prepare ObjectId list (only valid ones)
        object_ids = []
        for eid in entity_ids:
            try:
                object_ids.append(ObjectId(eid))
            except Exception:
                continue  # skip invalid ones safely

        # ✅ Ensure both are lists (even if one might be empty)
        filters = {
            "$or": [
                {"entity_id": {"$in": entity_ids}, "status": "ACTIVE"},
                {"entity_id": {"$in": object_ids}, "status": "ACTIVE"},
            ]
        }

        candidates_data = []
        cursor = collection.find(filters)

        async for doc in cursor:
            template_data = doc.get("templates_fields_data", {})
            if template_data:
                candidates_data.append({
                    "_id": str(doc.get("_id")),
                    "template_data": template_data
                })

        if not candidates_data:
            print(f"⚠️ No active candidates found for entity_ids={entity_ids}")

        return candidates_data

    except Exception as e:
        print(f"❌ Error fetching candidates: {e}")
        return []


def clean_batch_candidates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Removes unwanted fields from each candidate record while preserving all useful ones.
    Works dynamically — keeps any new fields that appear later.
    """

    # List of unwanted fields commonly found in MongoDB documents
    unwanted_fields = {
       "employee_id_info","department","reporting_to",
       "location","_id","userTimeZone","employee_id_prefix","_id","designation"
    }
    
     # Field renaming map (old_key → new_label)
    rename_map = {
        "sanctioned_leaves_duplicate_2": "Sanctioned Casual Leaves",
        "sanctioned_leaves": "Sanctioned Sick Leaves",
        "sanctioned_leaves_duplicate_1": "Sanctioned Earned Leaves",
        "remaining_leave": "Remaining Sick Leave",
        "remaining_leave_duplicate_1": "Remaining Earned Leave",
        "remaining_leave_duplicate_2": "Remaining Casual Leave",
        "department/name":"Department",
        "designation/name":"Designation",
        "reporting_to/name":"Reportigng Manager",
    }

    cleaned_candidates = []

    for candidate in candidates:
        template_data = candidate.get("template_data", {})
        cleaned = {}

        # Loop through template_data and remove unwanted fields
        for key, value in template_data.items():
            field_name = key.split("#", 1)[1] if "#" in key else key

            if field_name not in unwanted_fields:
                renamed_field = rename_map.get(field_name, field_name)
                # keep everything else
                cleaned[renamed_field] = value

        # Also keep Mongo _id for reference
        cleaned["_id"] = str(candidate.get("_id"))

        cleaned_candidates.append(cleaned)

    return cleaned_candidates

# 3️⃣ Merge Extension
# ───────────────────────────────
def format_employee_data(employees: List[Dict[str, Any]], leaves: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """
    Returns the final formatted employee data with leave balances merged.
    """
    # Default leave values
    default_leaves = {
        "Sanctioned Casual Leaves": 0,
        "Sanctioned Sick Leaves": 0,
        "Sanctioned Earned Leaves": 0,
        "Remaining Sick Leave": 0,
        "Remaining Earned Leave": 0,
        "Remaining Casual Leave": 0
    }

    leaves_map = {}
    if leaves:
        # Map leaves by employee_name or _id
        leaves_map = {entry.get("employee_name") or entry.get("_id"): entry for entry in leaves}

    formatted = []

    for emp in employees:
        # Safely extract fields
        emp_data = {
            "first_name": emp.get("first_name", ""),
            "last_name": emp.get("last_name", ""),
            "email": emp.get("email", ""),
            "phone_number": emp.get("phone_number", ""),
            "address": emp.get("address", ""),
            "title": emp.get("title", ""),
            "name": emp.get("name", f"{emp.get('first_name', '')} {emp.get('last_name', '')}".strip()),
            "employee_id": emp.get("employee_id", ""),
            "Department": emp.get("Department", ""),
            "Designation": emp.get("Designation", ""),
            "Reportigng Manager": emp.get("Reportigng Manager", ""),
            "location/name": emp.get("location/name", ""),
            "employee_type": emp.get("employee_type", ""),
            "_id": emp.get("_id", "")
        }

        # Merge leave data (or defaults)
        leave_info = leaves_map.get(emp.get("_id"), default_leaves)
        emp_data.update({k: leave_info.get(k, v) for k, v in default_leaves.items()})

        formatted.append(emp_data)

    return formatted


# Example usage
if __name__ == "__main__":
    async def main():
        entityids = ["68efc57bf5137c0012954cf7","68efc57bf5137c0012954d01"]
        # Step 1: Fetch candidates from MongoDB
        logging.info("fetcing emp data")
        t = time.perf_counter()
        t1 = time.perf_counter()
        data = await fetch_active_candidates11(entityids)
        #print("the extracted data iss..",data)
        #data2 = await fetch_active_candidates11(entity_id1)
        t2 = time.perf_counter()
        print(f"✅ Data fetched in {t2 - t1:.2f} seconds")
        
          # Step 2: Clean both
        data = clean_batch_candidates(data)
        #data1= clean_batch_candidates(data2)
        print("the sorted data iss..",type(data))
        import json
        #with open("sorted.json", "w", encoding="utf-8") as f:
            #json.dump(data, f, indent=4, ensure_ascii=False)
        # Step 4: Merge datasets
        merged = format_employee_data(data)
        t3 = time.perf_counter()
        print(f"✅ Data fetched in {t3 - t:.2f} seconds")
              # Step 2: Store the data in a JSON file
        import json
        with open("merged111.json", "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=4, ensure_ascii=False)
        
  
    asyncio.run(main())









 